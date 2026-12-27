"""Desenho compartilhado por editor, prévia, guia e MP4. Sem navegador ou servidor."""
import math
import subprocess as sp
import tempfile
import wave
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath,
                           QPen, QPolygonF, QPdfWriter, QPageSize, QPageLayout)
from PySide6.QtCore import QMarginsF, QSizeF

from projeto import FPS, HZ, SEM_JANELA, ferramenta, ler_wav, pasta_nova

TINTA = "#152E3A"
MENTA = "#C9F1DE"
VERDE = "#09695D"
PAPEL = "#FFFAF0"
CORAL = "#EB4E2E"
OURO = "#FFC759"
BRANCO = "#FFFFFF"


def fonte(tamanho, peso=600):
    f = QFont("Segoe UI")
    f.setPixelSize(tamanho)
    f.setWeight(QFont.Weight(peso))
    return f


def bloco(p, r, cor, raio=0):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(cor))
    p.drawRoundedRect(r, raio, raio)


def texto(p, r, s, tamanho, cor=TINTA, peso=600, alinhar=Qt.AlignLeft):
    p.setFont(fonte(tamanho, peso))
    p.setPen(QColor(cor))
    p.drawText(r, Qt.AlignVCenter | alinhar, s)


def linhas(s, tam, largura):
    m = QFontMetricsF(fonte(tam, 700))
    resultado, atual = [], ""
    for termo in s.split():
        junto = (atual + " " + termo).strip()
        if atual and m.horizontalAdvance(junto) > largura:
            resultado.append(atual)
            atual = ""
        while m.horizontalAdvance(termo) > largura:
            n = max(1, len(termo) // 2)
            while n > 1 and m.horizontalAdvance(termo[:n]) > largura:
                n //= 2
            resultado.append(termo[:n])
            termo = termo[n:]
        atual = (atual + " " + termo).strip()
    return resultado + [atual]


def pintor(img):
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    return p


def folha(w, h, cor):
    img = QImage(w, h, QImage.Format_RGB32)
    if img.isNull():
        raise MemoryError("Não há memória para montar a prévia.")
    img.fill(QColor(cor))
    return img


def marcado(img, passo):
    # A tarja é gravada em pixels opacos antes de qualquer recorte ou redimensionamento.
    r = img.copy()
    w, h = r.width(), r.height()
    p = pintor(r)
    try:
        tamanho = max(3, min(w, h) * .008)
        for modo, pontos in passo["marcas"]:
            if modo == "cobrir":
                continue
            pts = [QPointF(x * w, y * h) for x, y in pontos]
            for cor, espessura in ((BRANCO, tamanho * 1.75), (CORAL, tamanho)):
                p.setPen(QPen(QColor(cor), espessura, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                if modo == "círculo":
                    p.drawEllipse(QRectF(pts[0], pts[-1]).normalized())
                elif modo == "seta":
                    a, b = pts[0], pts[-1]
                    theta = math.atan2(a.y() - b.y(), a.x() - b.x())
                    p.drawLine(a, b)
                    for ang in (theta - .55, theta + .55):
                        p.drawLine(b, b + QPointF(math.cos(ang), math.sin(ang)) * tamanho * 4)
                else:
                    p.drawPolyline(QPolygonF(pts))
        p.setRenderHint(QPainter.Antialiasing, False)
        for modo, pontos in passo["marcas"]:
            if modo == "cobrir":
                a, b = [QPointF(x * w, y * h) for x, y in (pontos[0], pontos[-1])]
                p.fillRect(QRectF(a, b).normalized().toAlignedRect().adjusted(-1, -1, 1, 1),
                           QColor("#10222C"))
    finally:
        p.end()
    return r


def foco(p, r, pos, tamanho):
    if not pos:
        return
    p.save()
    p.setClipRect(r, Qt.IntersectClip)
    p.setBrush(Qt.NoBrush)
    for cor, largura in ((BRANCO, .145), (CORAL, .085)):
        p.setPen(QPen(QColor(cor), tamanho * largura))
        p.drawEllipse(pos, tamanho * 2.55, tamanho * 1.18)
    p.restore()


def foto(p, destino, img, alvo, zoom, raio=18, marcas=()):
    w, h = img.width(), img.height()
    x, y = alvo or (.5, .5)
    escala = min(destino.width() / w, destino.height() / h) * zoom
    # Se houver setas ou anotações, manter a marca inteira junto com o clique.
    for tipo, pontos in marcas:
        if tipo != "cobrir":
            for px, py in pontos:
                limite = min(destino.width() / (w * (2 * abs(px - x) + .09)),
                             destino.height() / (h * (2 * abs(py - y) + .09)))
                escala = min(escala, max(limite, min(destino.width() / w, destino.height() / h)))
    dw, dh = w * escala, h * escala
    def deslocar(d, a, t):
        return (d - a) / 2 if a <= d else min(0, max(d - a, d / 2 - t * a))
    r = QRectF(destino.x() + deslocar(destino.width(), dw, x),
               destino.y() + deslocar(destino.height(), dh, y), dw, dh)
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(destino, raio, raio)
    p.setClipPath(clip)
    p.fillRect(destino, QColor("#E3EAE8"))
    p.drawImage(r, img)
    if alvo:
        foco(p, destino, QPointF(r.x() + x * dw, r.y() + y * dh),
             min(110, max(22, min(dw, dh) * .082)))
    p.restore()


def zoom_alvo(img, caixa):
    ajuste = min(caixa.width() / img.width(), caixa.height() / img.height())
    return min(6.5, max(1.35, 1.95 / ajuste))


def titulo(p, s, y, cor):
    for tam in range(62, 28, -2):
        partes = linhas(s, tam, 962)
        if len(partes) * (tam + 12) <= 156:
            break
    for i, parte in enumerate(partes):
        texto(p, QRectF(60, y + i * (tam + 12), 968, tam + 12), parte, tam, cor, 700)


def guia(projeto, pagina=0):
    passos = projeto.passos[pagina * 6:pagina * 6 + 6]
    inicio = pagina * 6
    frases = [linhas(p["texto"], 43, 860) for p in passos]
    alturas = [500 + len(f) * 56 for f in frases]
    img = folha(1080, 340 + sum(alturas), PAPEL)
    p = pintor(img)
    try:
        texto(p, QRectF(58, 42, 550, 45), "MOSTRA AÍ    /    GUIA", 29, VERDE, 700)
        total = len(projeto.passos)
        texto(p, QRectF(570, 42, 450, 45), f"{total} passo" + ("s" if total != 1 else ""),
              32, VERDE, 600, Qt.AlignRight)
        titulo(p, projeto.titulo, 106, TINTA)
        y = 272
        for i, passo in enumerate(passos):
            bloco(p, QRectF(40, y, 1000, alturas[i] - 22), BRANCO, 34)
            numero = QRectF(68, y + 26, 68, 68)
            bloco(p, numero, VERDE, 34)
            texto(p, numero, str(inicio + i + 1), 36, BRANCO, 700, Qt.AlignHCenter)
            for j, parte in enumerate(frases[i]):
                texto(p, QRectF(158, y + 32 + j * 56, 865, 56), parte, 43, TINTA, 700)
            imagem = marcado(projeto.imagem(passo), passo)
            caixa = QRectF(72, y + alturas[i] - 434, 936, 378)
            escala = min(caixa.width() / imagem.width(), caixa.height() / imagem.height())
            zoom = min(9, max(1.35, 2.52 / escala)) if passo["foco"] else 1
            foto(p, caixa, imagem, passo["foco"], zoom, marcas=passo["marcas"])
            y += alturas[i]
    finally:
        p.end()
    return img


def gravar_guia(projeto, pasta):
    if len(projeto.passos) <= 6:
        arq = pasta / "Guia.png"
        if not guia(projeto).save(str(arq)):
            raise OSError("O guia não pôde ser salvo.")
        return arq
    arq = pasta / "Guia.pdf"
    pdf = QPdfWriter(str(arq))
    pdf.setResolution(144)
    p = QPainter()
    try:
        for i in range(math.ceil(len(projeto.passos) / 6)):
            img = guia(projeto, i)
            folha_pdf = QPageSize(QSizeF(img.width() / 2, img.height() / 2), QPageSize.Point)
            pdf.setPageLayout(QPageLayout(folha_pdf, QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))
            if not (pdf.newPage() if i else p.begin(pdf)):
                raise OSError("Não foi possível montar o PDF.")
            p.drawImage(QRectF(0, 0, pdf.width(), pdf.height()), img)
    finally:
        if p.isActive():
            p.end()
    return arq


def quadros(projeto, passo):
    n = 0
    if passo["voz"]:
        with wave.open(str(projeto.midia(passo["voz"])), "rb") as w:
            n = math.ceil(w.getnframes() / (HZ // FPS))
    return max(n + 9, 3 * FPS, math.ceil(len(passo["texto"]) / 17 * FPS))


def tempos(passo, total):
    termos = passo["texto"].split()
    orig = passo["tempos"]
    if len(termos) == len(orig):
        return [float(m[1]) for m in orig]
    return [i * total / len(termos) for i in range(len(termos))]


def legenda(p, passo, t, total):
    palavras = passo["texto"].split()
    if not palavras:
        return
    inicios = tempos(passo, total)
    atual = max((i for i, a in enumerate(inicios) if t >= a), default=-1)
    # Páginas de duas linhas com espaço fixo. A palavra corrente só muda de cor.
    filas = linhas(passo["texto"], 60, 926)
    if sum(len(l.split()) for l in filas) != len(palavras):
        filas = linhas(passo["texto"], 48, 926)
        pagina = min((len(filas) - 1) // 2, int(t / total * math.ceil(len(filas) / 2)))
        for j, linha in enumerate(filas[pagina * 2:pagina * 2 + 2]):
            texto(p, QRectF(62, 1322 + 80 * j, 950, 80), linha, 48, BRANCO, 700)
        return
    ix = 0
    for j in range(0, len(filas), 2):
        pagina = filas[j:j + 2]
        quantidade = sum(len(l.split()) for l in pagina)
        if atual < ix + quantidade:
            break
        ix += quantidade
    m = QFontMetricsF(fonte(60, 700))
    for j, linha in enumerate(pagina):
        x = 65.
        for palavra in linha.split():
            largura = m.horizontalAdvance(palavra)
            cor = OURO if atual == ix and passo["voz"] else BRANCO
            texto(p, QRectF(x, 1310 + 84 * j, largura + 9, 84), palavra, 60, cor, 700)
            x += largura + m.horizontalAdvance(" ")
            ix += 1


class Cena:
    def __init__(self, projeto, i):
        self.passo = projeto.passos[i]
        self.img = marcado(projeto.imagem(self.passo), self.passo)
        self.frames = quadros(projeto, self.passo)
        self.n = len(projeto.passos)
        self.i = i
        self.base = folha(1080, 1920, TINTA)
        p = pintor(self.base)
        try:
            texto(p, QRectF(62, 189, 650, 55), "MOSTRA AÍ", 33, MENTA, 700)
            texto(p, QRectF(610, 189, 400, 55), f"Passo {i+1} de {self.n}", 37, BRANCO, 600, Qt.AlignRight)
            titulo(p, projeto.titulo, 274, PAPEL)
            bloco(p, QRectF(42, 480, 996, 731), PAPEL, 38)
            bloco(p, QRectF(65, 1552, 950, 10), "#405664", 5)
        finally:
            p.end()

    def quadro(self, frame):
        img = self.base.copy()
        p = pintor(img)
        try:
            t = frame / FPS
            alvo = self.passo["foco"]
            caixa = QRectF(59, 497, 962, 697)
            z = min(1, max(0, (t - .26) / 1.05))
            zoom = 1 + (zoom_alvo(self.img, caixa) - 1) * z * z * (3 - 2 * z) if alvo else 1
            foto(p, caixa, self.img, alvo, zoom, 25, self.passo["marcas"])
            legenda(p, self.passo, t, self.frames / FPS)
            fracao = (self.i + (frame + 1) / self.frames) / self.n
            bloco(p, QRectF(65, 1552, 950 * fracao, 10), OURO, 5)
        finally:
            p.end()
        return img


def montar_voz(projeto, arquivo):
    with wave.open(str(arquivo), "wb") as w:
        w.setparams((1, 2, HZ, 0, "NONE", ""))
        for passo in projeto.passos:
            pcm = ler_wav(projeto.midia(passo["voz"])) if passo["voz"] else b""
            w.writeframesraw(pcm)
            w.writeframesraw(bytes(quadros(projeto, passo) * (HZ // FPS) * 2 - len(pcm)))


def exportar(projeto, raiz, progresso=lambda n: None):
    """Promove a pasta só depois de encerrar os dois arquivos e validar o vídeo."""
    raiz.mkdir(exist_ok=True, parents=True)
    final = pasta_nova(raiz, "Mostra Aí")
    with tempfile.TemporaryDirectory(dir=final, prefix=".montagem-") as tmp:
        pasta = Path(tmp)
        guia_final = gravar_guia(projeto, pasta)
        video = pasta / "Tutorial.mp4"
        voz = pasta / "voz.wav"
        montar_voz(projeto, voz)
        frames = sum(quadros(projeto, p) for p in projeto.passos)
        cmd = [ferramenta("ffmpeg"), "-loglevel", "error", "-n", "-nostdin",
               "-f", "rawvideo", "-pixel_format", "bgra", "-video_size", "1080x1920",
               "-framerate", str(FPS), "-i", "pipe:0", "-i", str(voz), "-map", "0:v", "-map", "1:a",
               "-vf", "format=gbrp,zscale=pin=709:tin=iec61966-2-1:min=gbr:rin=full:"
                      "p=709:t=709:m=709:r=limited:dither=ordered,format=yuv420p,setsar=1",
               "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
               "-c:v", "libx264", "-threads", "6", "-preset", "veryfast", "-crf", "16",
               "-pix_fmt", "yuv420p", "-g", "60", "-c:a", "aac", "-b:a", "160k",
               "-ar", "48000", "-movflags", "+faststart", str(video)]
        k = 0
        with (pasta / "erro.txt").open("w+b") as erros, sp.Popen(
                cmd, stdin=sp.PIPE, stderr=erros, creationflags=SEM_JANELA) as proc:
            try:
                for i, passo in enumerate(projeto.passos):
                    cena = Cena(projeto, i)
                    for j in range(cena.frames):
                        quadro = cena.quadro(j)
                        proc.stdin.write(quadro.constBits())
                        k += 1
                        if k % 5 == 0:
                            progresso(int(96 * k / frames))
                proc.stdin.close()
            except BrokenPipeError:
                pass
            if proc.wait() or k != frames:
                erros.seek(0)
                raise OSError("Erro de vídeo. " + erros.read(380).decode(errors="replace"))
        sp.run([ferramenta("ffmpeg"), "-nostdin", "-v", "error", "-xerror", "-i", str(video),
                "-map", "0:v", "-map", "0:a", "-f", "null", "-"], creationflags=SEM_JANELA, check=True)
        guia_final.rename(final / guia_final.name)
        video.rename(final / video.name)
    progresso(100)
    return final
