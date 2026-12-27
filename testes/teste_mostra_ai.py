"""Testes locais com pixels fictícios. Não usa o teclado, o microfone ou o clipboard."""
import os
import tempfile
import subprocess as sp
import sys
from copy import deepcopy
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mostra-ai"))
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import compor
from gravador import Alvo, Selecao
from interface import ESTILO
from mostra_ai import Editor
from projeto import Projeto, pasta_nova, ferramenta


def rgb(img):
    x = img.convertToFormat(QImage.Format_RGB32)
    return np.frombuffer(x.constBits(), np.uint8).reshape(x.height(), x.width(), 4)[:, :, 2::-1].copy()


def rosa(v):
    return np.count_nonzero((v[..., 0] > 205) & (v[..., 1] < 52) & (v[..., 2] > 205))


def teste(raiz):
    janela = Editor(raiz)
    foto = compor.folha(780, 425, "#EBF1F3")
    p = compor.pintor(foto)
    p.fillRect(130, 85, 112, 48, compor.QColor("#ff00ff"))
    p.end()
    janela.aplicar_foto(foto, "novo")
    projeto = janela.projeto
    janela.frase.setPlainText("Confira os dados antes de continuar.")
    janela.resize(960, 630)
    janela.grab()
    tela = janela.tela
    assert rosa(rgb(compor.guia(projeto))) > 100
    assert rosa(rgb(compor.Cena(projeto, 0).quadro(0))) > 100

    def ponto(x, y):
        r = tela.area()
        return QPoint(round(r.x() + x * r.width() / 780), round(r.y() + y * r.height() / 425))

    def marcar(modo, a, b):
        janela.ferramenta(modo)
        QTest.mousePress(tela, Qt.LeftButton, pos=ponto(*a))
        QTest.mouseMove(tela, ponto(*b))
        QTest.mouseRelease(tela, Qt.LeftButton, pos=ponto(*b))

    marcar("cobrir", (248, 143), (121, 76))
    s = projeto.passos[0]
    coberta = rgb(compor.marcado(foto, s))
    assert np.all(coberta[85:133, 130:242] == [16, 34, 44])
    assert np.all(coberta[85:133, 256:270] == [235, 241, 243])
    assert not rosa(rgb(compor.guia(projeto)))
    tela.desfazer()
    assert rosa(rgb(compor.guia(projeto))) > 100
    marcar("cobrir", (119, 76), (248, 143))
    janela.ferramenta("foco")
    QTest.mouseClick(tela, Qt.LeftButton, pos=ponto(354, 178))
    for i, modo in enumerate(("seta", "círculo", "caneta")):
        marcar(modo, (335, 232 + i * 20), (395, 177))
    assert [m[0] for m in s["marcas"]] == ["cobrir", "seta", "círculo", "caneta"]
    assert janela.salvar()
    assert Projeto.abrir(projeto.indice).passos == [s]
    arqs = compor.exportar(projeto, raiz)
    assert not rosa(rgb(QImage(str(arqs / "Guia.png"))))
    cmd = [ferramenta("ffmpeg"), "-v", "error", "-i", str(arqs / "Tutorial.mp4"),
           "-vf", "scale=270:480", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    pixels = np.frombuffer(sp.check_output(cmd), np.uint8).reshape(-1, 480, 270, 3)
    assert len(pixels) == 90 and not rosa(pixels)
    print("Tarja 5.376 pixels, vizinhos preservados, 0 pixels magenta no PNG e nos 90 quadros do MP4 a 270 × 480")
    # Sem modelo instalado, regravar preserva a frase editada.
    from unittest.mock import patch
    with patch("mostra_ai.tem_modelo", return_value=False):
        janela.aplicar_voz(bytes(48000))
        assert s["texto"] == "Confira os dados antes de continuar." and s["voz"]
        assert not janela.ditar.isEnabled()
    janela.aplicar_foto(foto, "trocar")
    assert len(s["marcas"]) == 1 and not rosa(rgb(compor.guia(projeto)))
    assert s["foco"] is None
    for i in range(2, 8):
        janela.aplicar_foto(compor.folha(430, 690, "#CBE4D9"), "adicionar")
        janela.frase.setPlainText(f"Passo {i}. Abra o arquivo de exemplo.")
    janela.salvar()
    lista = deepcopy(projeto.passos)
    janela.subir.click()
    assert projeto.passos[5] == lista[6]
    janela.descer.click()
    janela.excluir.click()
    assert len(projeto.passos) == 6
    janela.recuperar.click()
    assert projeto.passos == lista
    assert Projeto.abrir(projeto.indice).passos == lista
    pdf = compor.gravar_guia(projeto, raiz)
    assert pdf.read_bytes().startswith(b"%PDF-")
    print("Adicionar, substituir, editar, reordenar, remover, desfazer e reabrir aprovados", pdf)
    clone = Projeto.abrir(projeto.indice)
    projeto.titulo = "Atual"
    projeto.salvar()
    clone.titulo = "Escrita antiga"
    try:
        clone.salvar()
    except RuntimeError:
        pass
    else:
        raise AssertionError("Aceitou edição obsoleta")
    assert Projeto.abrir(projeto.indice).titulo == "Atual"
    assert not list(projeto.pasta.glob("*.novo"))
    segunda = clone.copiar(raiz)
    assert segunda.passos == clone.passos and segunda.pasta != projeto.pasta
    assert all(segunda.midia(s["imagem"]).is_file() for s in clone.passos)
    for tela in QApplication.screens():
        saida = []
        seletor = Selecao(tela, saida.append)
        QTest.mousePress(seletor, Qt.LeftButton, pos=QPoint(60, 90))
        QTest.mouseRelease(seletor, Qt.LeftButton, pos=QPoint(270, 290))
        assert len(saida) == 1
        area = saida[0]
        x, y, _, _ = area.area
        assert not area.ponto(x-1, y, area.area)
        assert not area.ponto(x, y-1, area.area)
        assert not area.ponto(x + area.area[2], y, area.area)
        assert not area.ponto(x, y + area.area[3], area.area)
        print("Seletor", tela.name(), area.area)
        seletor.deleteLater()
    print("Conflito de salvamento e bordas da área aprovados")


if __name__ == "__main__":
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(ESTILO)
    with tempfile.TemporaryDirectory(prefix="editor-") as local:
        teste(pasta_nova(Path(local), "Edição"))
