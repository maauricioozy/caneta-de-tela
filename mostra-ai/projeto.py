"""Um projeto local. Mídia imutável, índice pequeno salvo atomicamente."""
import json
from copy import deepcopy
import os
import shutil
import subprocess as sp
import sys
import wave
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import numpy as np
from PySide6.QtGui import QImage

PASTA = Path(os.environ.get("CANETA_DIR") or Path.home() / ".caneta-de-tela")
BASE = PASTA / "mostra-ai"
MODELO = PASTA / "whisper-small"


def tem_modelo():
    return (MODELO / "pronto").is_file() and all(
        (MODELO / a).is_file() for a in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
    )


PROJETOS = BASE / "Projetos"
SAIDAS = BASE / "Exportações"
HZ = 48000
FPS = 30
SEM_JANELA = sp.CREATE_NO_WINDOW


class Conflito(RuntimeError):
    pass


def pasta_nova(raiz, prefixo):
    pasta = raiz / f"{prefixo} {datetime.now():%Y-%m-%d %Hh%Mm%Ss} {uuid4().hex[:5]}"
    pasta.mkdir(parents=True, exist_ok=False)
    return pasta


def ferramenta(nome):
    if nome != "ffmpeg":
        raise ValueError("Ferramenta desconhecida.")
    from imageio_ffmpeg import get_ffmpeg_exe
    return get_ffmpeg_exe()


def normalizar(arquivo):
    # Não abrir URL, lista de reprodução ou protocolo de rede como áudio.
    arquivo = Path(arquivo).resolve(strict=True)
    if arquivo.suffix.lower() not in (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"):
        raise ValueError("Escolha um arquivo de áudio local.")
    return sp.check_output([ferramenta("ffmpeg"), "-nostdin", "-v", "error",
                            "-protocol_whitelist", "file", "-i", str(arquivo),
                            "-map", "0:a:0", "-ac", "1", "-ar", str(HZ),
                            "-f", "s16le", "pipe:1"], creationflags=SEM_JANELA, timeout=120)


def salvar_wav(arquivo, pcm):
    with wave.open(str(arquivo), "wb") as w:
        w.setparams((1, 2, HZ, 0, "NONE", ""))
        w.writeframes(pcm)


def ler_wav(arquivo):
    with wave.open(str(arquivo), "rb") as w:
        if (w.getnchannels(), w.getframerate(), w.getsampwidth()) != (1, HZ, 2):
            raise ValueError("A voz do projeto foi alterada fora do Mostra Aí.")
        return w.readframes(w.getnframes())


def divisao(pcm, segundos):
    """Busca um respiro entre cliques. Nenhuma amostra da gravação é descartada."""
    n = len(pcm) // 2
    blocos = n // 480
    pontos = [0]
    if blocos:
        x = np.frombuffer(pcm, dtype="<i2", count=blocos * 480).reshape(-1, 480)
        pico = np.max(np.abs(x.astype(np.int32)), axis=1)
        ruido = min(1100, max(130, np.percentile(pico, 16) * 2))
    for a, b in zip(segundos, segundos[1:]):
        meio = (a + b) / 2
        inicio, fim = max(0, round(100 * a)), min(blocos, round(100 * b))
        corte = round(meio * HZ)
        if fim - inicio >= 16:
            quieto = pico[inicio:fim] <= ruido
            bordas = np.flatnonzero(np.diff(np.r_[0, quieto, 0])).reshape(-1, 2)
            candidatos = [(abs((i + j) / 2 + inicio - meio * 100) - min(j - i, 50) * .6,
                           inicio + (i + j) // 2) for i, j in bordas if j - i >= 9]
            if candidatos:
                corte = min(candidatos)[1] * 480
            else:
                margem = (fim - inicio) // 4
                faixa = pico[inicio + margem:fim - margem]
                corte = (inicio + margem + int(faixa.argmin())) * 480
        pontos.append(min(n, max(pontos[-1], corte)))
    return pontos + [n]


def transcrever(arquivos):
    if not arquivos:
        return []
    proc = sp.run([str(Path(sys.executable).with_name("python.exe")), "-I", "-B",
                   str(Path(__file__).with_name("ditado.py")), str(MODELO)],
                  input=json.dumps([str(a) for a in arquivos]).encode(),
                  stdout=sp.PIPE, stderr=sp.PIPE, creationflags=SEM_JANELA, timeout=600)
    if proc.returncode:
        raise RuntimeError("O Whisper local não conseguiu transcrever. A voz foi mantida. "
                           "Use Transcrever de novo ou digite a frase.")
    return json.loads(proc.stdout)


def novo_passo(foto, foco=None):
    return dict(id=uuid4().hex, imagem=foto, foco=foco, marcas=[], voz=None, texto="", tempos=[])


class Projeto:
    def __init__(self, pasta, titulo="Meu tutorial"):
        self.pasta = pasta
        self.indice = pasta / "tutorial.mostra"
        self.titulo = titulo
        self.passos = []
        self.revisao = None

    @classmethod
    def criar(cls, titulo="Meu tutorial", raiz=PROJETOS):
        return cls(pasta_nova(raiz, "Tutorial"), titulo)

    @classmethod
    def abrir(cls, indice):
        arq = Path(indice).resolve(strict=True)
        if arq.name != "tutorial.mostra" or arq.stat().st_size > 16_000_000:
            raise ValueError("Escolha o arquivo tutorial.mostra da pasta do projeto.")
        dados = json.loads(arq.read_bytes())
        if dados.get("versao") != 1:
            raise ValueError("Versão de projeto incompatível.")
        p = cls(arq.parent, dados["titulo"])
        p.passos = dados["passos"]
        p.revisao = dados["revisao"]
        for passo in p.passos:
            for campo, sufixo in (("imagem", ".png"), ("voz", ".wav")):
                if passo[campo] is None and campo == "voz":
                    continue
                arquivo = p.midia(passo[campo])
                if arquivo.suffix != sufixo or not arquivo.is_file():
                    raise ValueError(f"Falta a mídia de um passo. Confira a pasta {p.pasta}.")
        return p

    def midia(self, nome):
        if not nome or Path(nome).name != nome or ":" in nome:
            raise ValueError("Referência inválida no projeto.")
        arquivo = (self.pasta / nome).resolve()
        if arquivo.parent != self.pasta.resolve():
            raise ValueError("Mídia fora do projeto.")
        return arquivo

    def salvar(self):
        # O bloqueio existe só entre a leitura da revisão e a troca do índice.
        import msvcrt
        with (self.pasta / ".escrita").open("a+b") as trava:
            trava.seek(0)
            msvcrt.locking(trava.fileno(), msvcrt.LK_NBLCK, 1)
            if self.indice.exists():
                atual = json.loads(self.indice.read_bytes())["revisao"]
                if atual != self.revisao:
                    raise Conflito("Outra janela salvou este projeto.")
            versao = uuid4().hex
            dados = dict(versao=1, titulo=self.titulo, passos=self.passos, revisao=versao)
            temp = self.indice.with_suffix(".novo")
            with temp.open("w", encoding="utf-8", newline="\n") as arquivo:
                json.dump(dados, arquivo, indent=2, ensure_ascii=False, allow_nan=False)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(temp, self.indice)
            self.revisao = versao

    def copiar(self, raiz):
        copia = Projeto.criar((self.titulo[:53] + " (cópia)"), raiz)
        copia.passos = deepcopy(self.passos)
        for s in copia.passos:
            for nome in (s["imagem"], s["voz"]):
                if nome:
                    shutil.copyfile(self.midia(nome), copia.midia(nome))
        copia.salvar()
        return copia

    def foto(self, img):
        if img.isNull() or min(img.width(), img.height()) < 10:
            raise ValueError("Imagem vazia. Selecione outra captura.")
        nome = uuid4().hex + ".png"
        if not img.save(str(self.midia(nome)), "PNG"):
            raise OSError("Não foi possível guardar a imagem.")
        return nome

    def imagem(self, passo):
        img = QImage(str(self.midia(passo["imagem"])))
        if img.isNull():
            raise ValueError("Imagem do passo ilegível.")
        return img.convertToFormat(QImage.Format_RGB32)

    def voz(self, passo, pcm):
        if not pcm:
            raise ValueError("Não recebi áudio. Confira a entrada e tente de novo.")
        nome = uuid4().hex + ".wav"
        salvar_wav(self.midia(nome), pcm)
        passo.update(voz=nome, tempos=[])

    def organizar(self, cliques, pcm):
        cortes = divisao(pcm, [c["t"] for c in cliques])
        for i, c in enumerate(cliques):
            passo = novo_passo(c["imagem"], c["foco"])
            voz = pcm[2 * cortes[i]:2 * cortes[i + 1]]
            if voz:
                self.voz(passo, voz)
            self.passos.append(passo)
        self.salvar()

    def ditar(self, passos):
        alvos = [p for p in passos if p["voz"]]
        falas = transcrever([self.midia(p["voz"]) for p in alvos])
        for p, fala in zip(alvos, falas, strict=True):
            if fala:
                p.update(tempos=fala, texto=" ".join(w[0] for w in fala))
        self.salvar()
        return sum(bool(f) for f in falas)
