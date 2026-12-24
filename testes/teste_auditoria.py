"""Regressões da Caneta no Qt offscreen, com perfil e clipboard descartáveis."""
import argparse
import ctypes
import math
import os
import statistics
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import (QColor, QEnterEvent, QFontMetricsF, QGuiApplication, QImage, QPainter, QPainterPath,
                           QPalette, QPixmap)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget


def traco(overlay, limite_ms):
    tempos = []
    for _ in range(3):
        overlay.start_draw(QPointF(10, 80), "caneta")
        inicio = time.perf_counter()
        for i in range(1, 901):
            overlay.move_draw(QPointF(10 + i, 80 + 18 * math.sin(i / 10)), Qt.NoModifier)
            overlay.cur.path()
        tempos.append(1000 * (time.perf_counter() - inicio))
        pontos = overlay.cur.pts
        esperado = QPainterPath(pontos[0])
        for atual, proximo in zip(pontos[1:-1], pontos[2:]):
            esperado.quadTo(atual, (atual + proximo) / 2)
        esperado.lineTo(pontos[-1])
        assert esperado == overlay.cur.path()
        overlay.cur = None
    mediana = statistics.median(tempos)
    print(f"Traço de 900 amostras em {mediana:.2f} ms de mediana")
    assert mediana < limite_ms, tempos


def opcoes(c, ctl):
    ctl.toolbar.named["config"].click()
    janela = ctl.settings
    try:
        janela.tabs.setCurrentIndex(1)
        janela.resize(760, 500)
        QApplication.processEvents()
        salvar = janela.btn_save
        assert salvar.mapTo(janela, salvar.rect().bottomRight()).y() < 500
        janela.tabs.setCurrentIndex(0)
        janela.fields["alternar"][0].value = "prtsc"
        assert not janela.check_conflicts()
        janela.fields["alternar"][0].value = "shift+ctrl+2"
        assert not janela.check_conflicts()
    finally:
        janela.close()

    # Exercita o callback de PrtSc com dados locais. Nenhuma thread registra teclas.
    teclado = c.HotkeyThread(ctl.cfg["atalhos"], ctl.bridge)
    for indice, atalho in enumerate(c.split_parts(ctl.cfg["atalhos"]["captura"]), 1):
        mods, vk = c.parse_hotkey(atalho)
        teclado.hooked[indice] = ("captura", atalho, mods, vk)
        tecla = c.KBDLLHOOKSTRUCT()
        tecla.vkCode = vk
        with patch.object(teclado, "_mods_now", return_value=mods), patch.object(c.user32, "PostThreadMessageW") as postar:
            assert teclado._on_key(0, 0x100, ctypes.addressof(tecla)) == 1
            assert teclado._on_key(0, 0x101, ctypes.addressof(tecla)) == 1
            postar.assert_called_once_with(teclado.tid, c.WM_APP + 1, indice, 0)

    # No modo escuro do Windows, a dica e o campo que grava o atalho precisam continuar legíveis.
    clara = ctl.app.palette()
    try:
        for nome, paleta in (("claro", clara), ("escuro", QPalette(QColor("#2B2B2B"), QColor("#1E1E1E")))):
            ctl.app.setPalette(paleta)
            ctl.open_settings()
            janela = ctl.settings
            campo = janela.fields["alternar"][0]
            campo.click()
            QApplication.processEvents()
            dica = next(rotulo for rotulo in janela.findChildren(c.QLabel, "dica") if rotulo.isVisible())
            for peca in (campo, dica):
                assert contraste(peca) >= 4.5, (nome, peca.objectName() or "campo do atalho", contraste(peca))
            janela.close()
    finally:
        ctl.app.setPalette(clara)


def contraste(peca):
    """Contraste entre o ponto mais claro e o mais escuro do miolo da peça, pela conta das normas da web."""
    def luz(cor):
        r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
                   for v in (cor.redF(), cor.greenF(), cor.blueF()))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    foto = peca.grab(peca.rect().adjusted(6, 4, -6, -4)).toImage()
    luzes = [luz(foto.pixelColor(x, y)) for y in range(foto.height()) for x in range(foto.width())]
    return (max(luzes) + 0.05) / (min(luzes) + 0.05)


def canto(c, ctl):
    """A aba não toma o lugar da bolinha nem muda onde a barra reabre."""
    app, bolha = ctl.app, ctl.bubble
    area = app.primaryScreen().availableGeometry()
    ctl.collapse_toolbar()
    solta = area.topLeft() + QPoint(73, 91)
    bolha.move(solta)
    ctl.remember_bubble_pos(solta)
    barra = ctl.toolbar.pos()
    assert bolha.size() == QSize(46, 46) and not bolha.docked
    assert ctl.act_corner.text() == "Minimizar no canto"
    ctl.act_corner.trigger()
    assert bolha.docked and bolha.isVisible() and not ctl.toolbar.isVisible()
    assert bolha.geometry().right() == area.right() and bolha.size() == QSize(12, 40)
    for canto in c.CORNERS:
        for tela in (area, QRect(-1600, -840, 1600, 804), QRect(100, 20, 560, 380)):
            pequena = bolha.tab_rect(tela, canto, bolha.TAB_WIDTH)
            grande = bolha.tab_rect(tela, canto, bolha.SIZE)
            assert tela.contains(grande) and grande.contains(pequena)
            if canto.endswith("direito"):
                assert pequena.right() == tela.right()
            else:
                assert pequena.left() == tela.left()
            assert (pequena.top() < tela.center().y()) == canto.startswith("superior")
        ctl.set_collapsed_choice(canto)
        inicial = bolha.geometry()
        ponto = QPointF(bolha.rect().center())
        app.sendEvent(bolha, QEnterEvent(ponto, ponto, ponto + QPointF(bolha.pos())))
        assert esperar(lambda: bolha.geometry() == bolha.tab_target(True), 1)
        app.sendEvent(bolha, QEvent(QEvent.Leave))
        assert esperar(lambda: bolha.geometry() == inicial, 1)
        assert c.load_config()["aba_canto"] == canto
    ctl.dock_at(area.topLeft() + QPoint(20, 40))
    assert ctl.collapsed_choice() == "superior_esquerdo"
    bolha.reveal(True)
    assert esperar(lambda: bolha.width() == bolha.SIZE, 1)
    ctl.enable_overlay_controls(False)
    assert bolha.geometry() == bolha.tab_target()
    ctl.enable_overlay_controls(True)
    QTest.mouseClick(bolha, Qt.LeftButton)
    assert ctl.toolbar.isVisible() and not bolha.isVisible() and ctl.toolbar.pos() == barra
    ctl.on_hotkey("barra")
    assert bolha.isVisible() and bolha.geometry().left() == area.left()
    ctl.act_corner.trigger()
    assert not bolha.docked and bolha.pos() == solta and bolha.size() == QSize(46, 46)
    ctl.act_corner.trigger()
    assert ctl.collapsed_choice() == "superior_esquerdo"
    ctl.open_settings()
    janela = ctl.settings
    janela.collapsed.setCurrentIndex(janela.collapsed.findData("inferior_esquerdo"))
    janela.btn_cancel.click()
    assert ctl.collapsed_choice() == "superior_esquerdo"
    ctl.open_settings()
    janela = ctl.settings
    janela.collapsed.setCurrentIndex(janela.collapsed.findData("inferior_esquerdo"))
    janela.btn_save.click()
    ctl.hold_timer.stop()
    assert ctl.collapsed_choice() == "inferior_esquerdo" and bolha.geometry() == bolha.tab_target()
    with patch.dict(ctl.cfg, aba_monitor="monitor desconectado"):
        ctl.fit_bubble()
        assert area.contains(bolha.geometry()) and ctl.cfg["aba_monitor"] == "monitor desconectado"
    assert c.load_config()["bolha_pos"] == [solta.x(), solta.y()]
    ctl.act_corner.trigger()
    assert bolha.pos() == solta
    assert c.load_config()["aba_canto"] == "inferior_esquerdo"
    ctl.expand_toolbar()
    print("Quatro cantos, expansão, retorno, monitor ausente, escolha e posições independentes aprovados")


def gravacao(c, ctl, overlay, pasta):
    fundo = QPixmap(420, 340)
    fundo.fill(QColor("#efac51"))
    ctl.grab_screens = lambda: {overlay: fundo}
    ctl.overlay_under_cursor = lambda: overlay
    ctl.cfg.update(tela_inteira_monitores="mouse", tela_inteira_salvar=True)
    ocupado = pasta / "destino-ocupado"
    ocupado.touch()
    for falha in ("pasta", "codificador"):
        ctl.cfg["pasta_capturas"] = str(ocupado if falha == "pasta" else pasta / "imagens")
        for acao in ("captura", "recorte"):
            if acao == "recorte":
                ctl.on_hotkey("recorte")
                ctl.snips[0].sel = QRectF(20, 30, 85, 55)
            codificador = patch.object(QPixmap, "save", return_value=False) if falha == "codificador" else nullcontext()
            with codificador:
                if acao == "recorte":
                    ctl.snips[0].save()
                    resultado = ctl.last_snip
                else:
                    ctl.on_hotkey("captura")
                    resultado = ctl.last_capture
            assert resultado["arquivo"] is None
            aviso = next(w for w in ctl.live_notices() if isinstance(w, c.CaptureToast))
            assert not aviso.path and "Falha ao salvar o PNG" in aviso.lines
            assert QGuiApplication.clipboard().image().pixelColor(10, 10).name() == "#efac51"
    assert not any(p.is_file() for p in (pasta / "imagens").rglob("*"))

    # Com o backup do OneDrive ligado, a Imagens do Windows muda de lugar, e as capturas vão atrás dela.
    nuvem = pasta / "OneDrive" / "Imagens"
    ctl.cfg["pasta_capturas"] = c.DEFAULTS["pasta_capturas"]
    with patch.object(QStandardPaths, "writableLocation", return_value=nuvem.as_posix()), \
            patch.dict(os.environ, USERPROFILE=str(pasta)):
        ctl.on_hotkey("captura")
        assert Path(ctl.last_capture["arquivo"]).parent == nuvem / "Caneta", ctl.last_capture["arquivo"]
        ctl.on_hotkey("recorte")
        ctl.snips[0].sel = QRectF(20, 30, 85, 55)
        ctl.snips[0].save()
        assert Path(ctl.last_snip["arquivo"]).parent == nuvem / "Caneta" / "recortes", ctl.last_snip["arquivo"]
        assert c.captures_dir(str(pasta / "minha")) == pasta / "minha"
        c.save_config(dict(ctl.cfg, pasta_capturas=f"{nuvem.as_posix()}/Caneta"))  # como a 1.0.0 gravava
        assert c.load_config()["pasta_capturas"] == c.DEFAULTS["pasta_capturas"]
        assert c.captures_dir("~/PicturesAntigas") == Path.home() / "PicturesAntigas"
    ctl.cfg["pasta_capturas"] = str(pasta / "imagens")
    print("Falhas de gravação avisadas. Capturas e recortes seguem a pasta Imagens do Windows")


def fluxo(c, ctl, overlay, pasta):
    """Passa pelas janelas e pelo coletor de tela do Qt em um desktop offscreen."""
    class Oficina(QWidget):
        def paintEvent(self, event):
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor("#f7f8fc"))
            painter.fillRect(QRect(0, 0, 640, 60), QColor("#193952"))
            painter.setPen(QColor("white"))
            painter.drawText(27, 39, "Oficina de ideias")
            painter.end()

    def arrastar(janela, a, b):
        QTest.mousePress(janela, Qt.LeftButton, Qt.NoModifier, a)
        for passo in range(1, 13):
            QTest.mouseMove(janela, a + (b - a) * (passo / 12))
        QTest.mouseRelease(janela, Qt.LeftButton, Qt.NoModifier, b)

    def tecla(janela, key, mod=Qt.NoModifier):
        QTest.keyClick(janela, key, mod)

    oficina = Oficina(None, Qt.FramelessWindowHint)
    oficina.setGeometry(QGuiApplication.primaryScreen().geometry())
    oficina.show()
    overlay.setGeometry(oficina.geometry())
    ctl.cfg.update(pasta_capturas=str(pasta / "fluxo"), fonte_texto="Caveat")
    ctl.toolbar.tool_buttons["caneta"].click()
    arrastar(overlay, QPoint(36, 48), QPoint(160, 90))
    # O compositor offscreen só contém a Oficina e as janelas do teste. A afinidade
    # Win32 é simulada, o coletor de produção captura a tela e recompõe a tinta.
    ctl.toolbar.hide()
    ctl.bubble.hide()
    overlay.hide()
    QApplication.processEvents()
    with patch.object(c.user32, "SetWindowDisplayAffinity", return_value=1):
        with patch.object(ctl, "grab_screens", c.Controller.grab_screens.__get__(ctl)):
            ctl.on_hotkey("recorte")
    recorte = ctl.snips[0]
    arrastar(recorte, QPoint(14, 66), QPoint(600, 399))
    tecla(recorte, Qt.Key_U)
    arrastar(recorte, QPoint(70, 134), QPoint(265, 308))
    funil = recorte.selected
    assert funil is not None
    pontos = list(funil.pts)
    arrastar(recorte, QPoint(165, 179), QPoint(186, 189))
    assert list(funil.pts) != pontos
    tecla(recorte, Qt.Key_Z, Qt.ControlModifier)
    assert list(funil.pts) == pontos
    canto = recorte.shape_handles(funil)["br"].toPoint()
    arrastar(recorte, canto, canto + QPoint(32, 18))
    assert recorte.shape_handles(funil)["br"].toPoint() == canto + QPoint(32, 18)
    tecla(recorte, Qt.Key_Z, Qt.ControlModifier)
    assert list(funil.pts) == pontos
    etapas = funil.stages
    recorte.wheelEvent(SimpleNamespace(angleDelta=lambda: QPoint(0, 120)))
    assert funil.stages == etapas + 1
    tecla(recorte, Qt.Key_Z, Qt.ControlModifier)
    assert funil.stages == etapas
    tecla(recorte, Qt.Key_T)
    QTest.mouseClick(recorte, Qt.LeftButton, Qt.NoModifier, QPoint(166, 159))
    QTest.keyClicks(recorte, "Ideias")
    tecla(recorte, Qt.Key_Escape)
    assert any(item.text == "Ideias" and item.family == "Caveat" for item in recorte.items)
    tecla(recorte, Qt.Key_A)
    arrastar(recorte, QPoint(360, 185), QPoint(285, 163))
    antes = len(recorte.items)
    ctl.on_hotkey("desfazer")
    assert len(overlay.items) == 1 and len(recorte.items) == antes - 1
    tecla(recorte, Qt.Key_Y, Qt.ControlModifier)
    dados = [recorte.sel.getRect(), recorte.shot.size().toTuple(), recorte.geometry().getRect()]
    tecla(recorte, Qt.Key_S, Qt.ControlModifier)
    imagem = QGuiApplication.clipboard().image()
    caminho = Path(ctl.last_snip["arquivo"])
    assert imagem.size() == QSize(586, 333), (imagem.size().toTuple(), dados)
    assert imagem.pixelColor(6, 20).name() == "#f7f8fc"
    assert QImage(str(caminho)).convertToFormat(imagem.format()) == imagem
    aviso = next(w for w in ctl.live_notices() if isinstance(w, c.CaptureToast))
    assert not aviso.thumb.isNull()
    with patch.object(c.os, "startfile") as abrir:
        QTest.mouseClick(aviso, Qt.LeftButton)
        abrir.assert_called_once_with(str(caminho))
    oficina.close()
    ctl.clear()
    print("Traço, funil, texto, seta, desfazer, PNG e clique na miniatura aprovados")


def edicao(c, ctl, overlay, pasta):
    """Edita no Qt pelo teclado e pela barra. A imagem de teste tem escala de 150%."""
    ctl.cfg.update(pasta_capturas=str(pasta / "edicao"), fonte_texto="Caveat")
    ctl.set_funnel_stages(3)
    fundo = QPixmap(1440, 810)
    fundo.setDevicePixelRatio(1.5)
    fundo.fill(QColor("#F2F5F8"))
    with patch.dict(ctl.cfg["atalhos"], limpar="ctrl+shift+z"):
        ctl.toolbar.update_tips()
        w = c.SnipWindow(ctl, QRect(0, 0, 960, 540), fundo)
        assert "Ctrl+Shift+Z" in ctl.toolbar.named["limpar"].toolTip()
        for barra in (ctl.toolbar, w.bar):
            dica = barra.named["refazer"].toolTip()
            assert "Ctrl+Y" in dica and "Ctrl+Shift+Z" not in dica
    ctl.toolbar.update_tips()
    ctl.snips = [w]
    w.show()
    w.sel = QRectF(20, 40, 900, 400)
    w.place_bar()
    QApplication.processEvents()
    ctrl = Qt.ControlModifier

    def tecla(k, mod=Qt.NoModifier):
        QTest.keyClick(w, k, mod)

    def clique(x, y, botao=Qt.LeftButton):
        QTest.mouseClick(w, botao, Qt.NoModifier, QPoint(x, y))

    def arrastar(a, b):
        QTest.mousePress(w, Qt.LeftButton, Qt.NoModifier, a)
        QTest.mouseMove(w, b)
        QTest.mouseRelease(w, Qt.LeftButton, Qt.NoModifier, b)

    area = QRectF(w.sel)
    divisor = w.bar.dividers[0]
    QTest.mouseClick(divisor, Qt.LeftButton)
    assert w.sel == area
    tecla(Qt.Key_P)
    QTest.mouseClick(divisor, Qt.LeftButton)
    assert w.sel == area and not w.items
    largura = ctl.width
    tecla(Qt.Key_BracketRight)
    assert ctl.width == largura + 1
    tecla(Qt.Key_BracketLeft)
    assert ctl.width == largura
    tecla(Qt.Key_U)
    arrastar(QPoint(160, 108), QPoint(420, 318))
    funil = w.selected
    tecla(Qt.Key_T)
    for i, texto in enumerate(("A", "B", "C")):
        clique(290, 143 + 70 * i)
        QTest.keyClicks(w, texto)
        tecla(Qt.Key_Escape)
    clique(700, 140)
    QTest.keyClicks(w, "Livre")
    tecla(Qt.Key_Escape)
    originais = list(w.items)
    _, a, b, ultimo, livre = originais

    clique(290, 143)
    QTest.keyClicks(w, "bc")
    tecla(Qt.Key_Escape)
    tecla(Qt.Key_Z, ctrl)
    assert w.items == originais and a.text == "A"
    tecla(Qt.Key_Z, ctrl | Qt.ShiftModifier)
    assert w.items == originais and a.text == "Abc"
    clique(290, 213)
    tecla(Qt.Key_Backspace)
    tecla(Qt.Key_Escape)
    assert b not in w.items
    tecla(Qt.Key_Z, ctrl)
    assert w.items == originais and b.text == "B"
    antes = a.text_state()
    clique(290, 143)
    outra = next(i for i, cor in enumerate(ctl.cfg["cores"]) if QColor(cor) != a.color)
    w.bar.named[f"cor{outra + 1}"].click()
    tecla(Qt.Key_Escape)
    assert a.color == QColor(ctl.cfg["cores"][outra])
    tecla(Qt.Key_Z, ctrl)
    assert a.text_state() == antes
    clique(290, 143)
    w.wheel_text(1)
    tecla(Qt.Key_Escape)
    assert funil.slot_px.get("faixa")
    tecla(Qt.Key_Z, ctrl)
    assert a.text_state() == antes
    arrastar(QPoint(290, 143), QPoint(540, 143))
    tecla(Qt.Key_Escape)
    assert a.anchor is None
    tecla(Qt.Key_Z, ctrl)
    assert a.text_state() == antes

    tecla(Qt.Key_U)
    clique(290, 125)
    assert w.wheel_shape(-1)
    assert funil.stages == 2 and ultimo.hidden_label() and not ultimo.hit(QPointF(290, 265), 4)
    sem_ultima = w.export().toImage()
    w.items.remove(ultimo)
    assert w.export().toImage() == sem_ultima
    w.items.insert(3, ultimo)
    assert ctl._mentions(w.hist.done[-1], w) and not ctl._mentions(w.hist.done[-1], overlay)
    tecla(Qt.Key_Delete)
    assert w.items == [livre]
    tecla(Qt.Key_Z, ctrl)
    assert w.items == originais
    tecla(Qt.Key_Z, ctrl)
    assert funil.stages == 3 and not ultimo.hidden_label()
    clique(284, 108, Qt.RightButton)
    assert w.items == [livre]
    tecla(Qt.Key_Z, ctrl)
    assert w.items == originais
    w.bar.named["refazer"].click()
    assert w.items == [livre]

    # Só a seta direita transforma uma sugestão em texto. O PNG ignora a dica do editor.
    tecla(Qt.Key_Z, ctrl)
    tecla(Qt.Key_T)
    for i, numero in enumerate(("1.000", "140", "37")):
        w.open_slot(funil, i, "num")
        QTest.keyClicks(w, numero)
        tecla(Qt.Key_Return)
        assert w.suggested_rate(w.editing) == (None, "14%", "26,43%")[i]
        if i == 1:
            tecla(Qt.Key_Right)
            assert w.editing.text == "14%"
        antes = w.export().toImage()
        tecla(Qt.Key_Escape)
        assert w.export().toImage() == antes
    assert w.anchored_text(funil, 2, "pct") is None
    for entrada in ("0", "15 mil", "3.5", "1,1"):
        w.open_slot(funil, 1, "num")
        w.editing.text = entrada
        tecla(Qt.Key_Escape)
        w.open_slot(funil, 2, "pct")
        assert not w.suggested_rate(w.editing)
        tecla(Qt.Key_Escape)
    tecla(Qt.Key_U)
    clique(290, 125)
    tecla(Qt.Key_Delete)
    assert w.items == [livre]
    tecla(Qt.Key_N)
    for x in (130, 260, 390):
        clique(x, 230)
    passos = [it for it in w.items if it.tool == "passo"]
    assert [it.text for it in passos] == ["1", "2", "3"]
    clique(260, 230, Qt.RightButton)
    assert passos[1] not in w.items and passos[-1].text == "2"
    tecla(Qt.Key_Z, ctrl)
    assert passos[1] in w.items and passos[-1].text == "3"
    tecla(Qt.Key_X)
    clique(620, 160)
    assert len(w.items) == 4
    original = w.export().toImage()
    QTest.mousePress(w, Qt.LeftButton, Qt.NoModifier, QPoint(810, 190))
    QTest.mouseMove(w, QPoint(600, 100))
    tecla(Qt.Key_C, ctrl)
    assert w in ctl.snips
    QTest.mouseRelease(w, Qt.LeftButton, Qt.NoModifier, QPoint(600, 100))
    tecla(Qt.Key_Z, ctrl)
    assert w.export().toImage() == original
    tecla(Qt.Key_Y, ctrl)
    tecla(Qt.Key_S, ctrl)
    copia = QGuiApplication.clipboard().image()
    assert copia.size() == QSize(1350, 600)
    assert copia == QImage(ctl.last_snip["arquivo"]).convertToFormat(copia.format())
    tarja = copia.copy(870, 90, 315, 135)
    assert all(tarja.pixel(x, y) == QColor("#10141C").rgba()
               for y in range(tarja.height()) for x in range(tarja.width()))
    assert copia.pixel(869, 90) == original.pixel(869, 90)
    print("Funil, edição, passos e tarja de 42.525 pixels conferidos na cópia e no arquivo")

    # Shift+Enter quebra linha também em texto pronto, solto ou no funil. Enter sozinho encerra.
    solto = c.Item("texto", "#333333", 2, QPointF(40, 60), text="Plano", family="Caveat", px=40)
    funil = c.Item("funil", "#333333", 2, QPointF(300, 60))
    funil.add(QPointF(700, 360))
    overlay.commit(solto)
    overlay.commit(funil)
    overlay.open_slot(funil, 0, "faixa")
    QTest.keyClicks(overlay, "Topo")
    overlay.finish_text()
    preso = overlay.anchored_text(funil, 0, "faixa")
    for item, abrir in ((solto, lambda: overlay.edit_word(solto)), (preso, lambda: overlay.open_slot(funil, 0, "faixa"))):
        inicio = item.text
        abrir()
        QTest.keyClick(overlay, Qt.Key_Return, Qt.ShiftModifier)
        QTest.keyClicks(overlay, "B")
        assert overlay.editing is item and item.text == inicio + "\nB", (inicio, item.text)
        QTest.keyClick(overlay, Qt.Key_Return, Qt.NoModifier if item is solto else Qt.ControlModifier)
        assert overlay.editing is None
        ctl.undo()
        assert item.text == inicio
    ctl.clear()


def letra(c, ctl, overlay):
    """Palavras da mesma linha saem com um tamanho só e na mesma linha de base, em cada letra do app."""
    def a_mao(texto, x, base, px):
        """O retângulo que a palavra ocuparia se fosse escrita à mão nesse tamanho."""
        item = c.Item("texto", "#222222", 2, QPointF(0, 0), text=texto, family=familia, px=px)
        tinta = item.path().boundingRect()
        return texto, tinta.translated(x - tinta.left(), base - QFontMetricsF(item.font()).ascent())

    def converter(*palavras):
        traco = c.Item("escrita", "#222222", 2, QPointF(0, 0))
        overlay.commit(traco)
        antes = [id(item) for item in overlay.items]
        ctl.apply_handwriting(overlay, [traco], [(texto, area, [texto]) for texto, area in palavras])
        novas = [item for item in overlay.items if id(item) not in antes]
        assert [item.text for item in novas] == [texto for texto, _ in palavras]
        return novas

    def base(item):
        return item.pts[0].y() + QFontMetricsF(item.font()).ascent()

    def alinhadas(itens):
        assert len({item.px for item in itens}) == 1, (familia, [(item.text, item.px) for item in itens])
        assert max(map(base, itens)) - min(map(base, itens)) < 1, (familia, [(item.text, base(item)) for item in itens])
        for a, b in zip(itens, itens[1:]):
            assert a.pts[0].x() + a.line_width(a.text) < b.pts[0].x(), (familia, a.text, b.text)

    tela = overlay.geometry()
    overlay.resize(1200, 800)
    familias = c.available_fonts()
    assert familias
    for familia in familias:
        with patch.object(ctl, "handwriting_family", return_value=familia):
            ctl.clear()
            # "casa" não tem haste, "do" sobe, "projeto" sobe e desce. A mão varia de uma palavra para outra.
            alinhadas(converter(a_mao("casa", 40, 200, 70), a_mao("do", 230, 203, 65), a_mao("projeto", 350, 198, 72)))
            abaixo = converter(a_mao("nota", 40, 330, 28))
            assert abaixo[0].px < 40, "outra linha guarda o próprio tamanho"
            # Uma palavra por vez, com pausa: a segunda acompanha a que já virou texto, que não sai do lugar.
            ctl.clear()
            primeira = converter(a_mao("era", 40, 200, 60))
            parada = primeira[0].text_state()
            alinhadas(primeira + converter(a_mao("hoje", 180, 196, 64)))
            assert primeira[0].text_state() == parada
            # O traço no meio da conta não tem altura própria: usa o tamanho da linha.
            ctl.clear()
            alinhadas(converter(a_mao("10", 40, 200, 60), a_mao("-", 140, 200, 60), a_mao("20", 220, 200, 60)))
            # Perto da borda, a linha encolhe inteira em vez de sair da tela.
            ctl.clear()
            ponta = a_mao("grande", 0, 200, 60)
            ponta[1].moveRight(overlay.width() - 6)
            itens = converter(a_mao("casa", ponta[1].left() - 190, 200, 60), ponta)
            alinhadas(itens)
            assert itens[-1].pts[0].x() + itens[-1].line_width("grande") <= overlay.width(), familia
            # Subida de propósito continua subida.
            ctl.clear()
            subida = converter(a_mao("meta", 40, 400, 60), a_mao("no", 175, 386, 60), a_mao("topo", 245, 378, 60))
            assert len({item.px for item in subida}) == 1, (familia, [(item.text, item.px) for item in subida])
            assert base(subida[0]) - base(subida[2]) > 15, (familia, list(map(base, subida)))
    ctl.clear()
    overlay.setGeometry(tela)
    print(f"Mesma linha com um tamanho só em {len(familias)} letras, de uma vez e com pausa")


def protecao(c, ctl, overlay, pasta):
    with patch.object(c, "CONFIG_PATH", pasta / "config.json"):
        original = b'{"versao":6, "espessura":7,}'
        c.CONFIG_PATH.write_bytes(original)
        with patch.object(c.QSystemTrayIcon, "showMessage") as avisar:
            outro = c.Controller(ctl.app)
            outro.shutdown()
            assert avisar.called
        backups = list(pasta.glob("config-invalida-*.json"))
        assert len(backups) == 1 and backups[0].read_bytes() == original
        with patch.object(c, "load_config", side_effect=OSError), patch.object(c, "save_config") as salvar:
            somente_leitura = c.Controller(ctl.app)
            somente_leitura.shutdown()
            salvar.assert_not_called()

    # Simula uma tela que sumiu com ações de geometria nos dois lados do histórico.
    ausente = c.Overlay(ctl, ctl.app.primaryScreen())
    ausente.setGeometry(QRect(-1024, 0, 1024, 768))
    ctl.overlays.append(ausente)
    ctl.hist = overlay.hist = ausente.hist = c.History()
    fundo = c.Item("caneta", "#333333", 2, QPointF(6, 8))
    overlay.commit(fundo)
    funil = c.Item("funil", "#333333", 2, QPointF(20, 60))
    funil.add(QPointF(430, 330))
    ausente.commit(funil)
    ausente.wheel_shape(1)
    ausente.wheel_shape(1)
    ctl.undo()
    ctl.sync_screens()
    assert ctl.overlays == [overlay] and not ctl.hist.undone
    assert ctl.hist.done == [("add", overlay, fundo)]
    ctl.undo()
    assert not overlay.items
    print("Preferências inválidas e indisponíveis preservadas. Histórico da tela restante conferido")


def esperar(teste, prazo):
    fim = time.monotonic() + prazo
    while not teste() and time.monotonic() < fim:
        QApplication.processEvents()
        time.sleep(0.001)
    QApplication.processEvents()
    return teste()


def escrita(c, ctl, overlay, pasta, atraso_ms, limite_ms):
    def anotar(x):
        item = c.Item("escrita", "#333333", 2, QPointF(x, 45))
        item.add(QPointF(x + 15, 68))
        overlay.commit(item)
        ctl.run_handwriting()
        return item

    def textos():
        return [i.text for i in overlay.items if i.tool == "texto"]

    pasta_aux = pasta / "auxiliar"
    pasta_aux.mkdir()
    auxiliar = pasta_aux / "reconhecedor.py"
    auxiliar.write_text(
        "import json, sys, time\n"
        "print(json.dumps({'pronto': True}), flush=True)\n"
        "for linha in sys.stdin:\n"
        "    x = int(json.loads(linha)['tracos'][0][0][0])\n"
        f"    time.sleep({atraso_ms / 1000} if x == 20 else 0.15)\n"
        "    resposta = [] if x == 99 else {'palavras': [[str(x), [10, 30, 50, 25], [str(x)]]]}\n"
        "    print(json.dumps(resposta), flush=True)\n",
        encoding="utf-8",
    )
    with patch.object(c, "__file__", str(pasta_aux / "caneta.py")):
        batidas = [time.monotonic()]
        pulso = QTimer()
        pulso.setInterval(10)
        pulso.timeout.connect(lambda: batidas.append(time.monotonic()))
        pulso.start()
        QTimer.singleShot(25, lambda: anotar(20))
        try:
            assert esperar(lambda: textos() == ["20"], atraso_ms / 1000 + 4)
        finally:
            pulso.stop()
        batidas.append(time.monotonic())
        maior = max((b - a) * 1000 for a, b in zip(batidas, batidas[1:]))
        print(f"Auxiliar com {atraso_ms} ms de espera. Maior intervalo na interface de {maior:.1f} ms")
        assert maior < limite_ms, maior

        anotar(21)
        ctl.undo()
        anotar(22)
        anotar(23)
        assert esperar(lambda: textos() == ["20", "22", "23"], 3)
        invalido = anotar(99)
        assert esperar(lambda: ctl.recognizer.active is None, 2)
        assert invalido in overlay.items

        ctl.recognizer.timer.setInterval(30)
        tardio = anotar(24)
        assert esperar(lambda: ctl.recognizer.active is None, 2)
        assert tardio in overlay.items
        ctl.recognizer.timer.setInterval(6000)
        anotar(25)
        assert esperar(lambda: "25" in textos(), 3)
        anotar(26)
        ctl.clear()
        assert esperar(lambda: ctl.recognizer.active is None, 2)
        assert not overlay.items
        ctl.recognizer.stop()


def reconhecedor(c, ctl, overlay):
    """Leitura de verdade, com o reconhecedor de escrita do Windows. Pula onde ele não existe em português."""
    consulta = ("from winrt.windows.ui.input.inking import InkRecognizerContainer as R\n"
                "print(*[ascii(r.name) for r in R().get_recognizers()], sep='\\n')")
    nomes = subprocess.run([sys.executable, "-c", consulta], capture_output=True, text=True, timeout=30).stdout
    if "Portugu" not in nomes:
        print("Este Windows não tem o reconhecimento de escrita em português instalado")
        return "pulado"

    def textos():
        return [i.text for i in overlay.items if i.tool == "texto"]

    letras = [
        [[(0, 0), (0, 50)], [(0, 0), (23, 0)], [(0, 23), (19, 23)]],
        [[(0, 0), (0, 39), (4, 47), (11, 50), (19, 48), (23, 40), (23, 0)]],
        [[(0, 50), (0, 0), (24, 50), (24, 0)]],
        [[(0, 0), (14, 0)], [(7, 0), (7, 50)], [(0, 50), (14, 50)]],
        [[(0, 0), (0, 50), (23, 50)]],
    ]
    for i, letra in enumerate(letras):
        for linha in letra:
            pontos = [QPointF(x + 32 * i, y + 20) for x, y in linha]
            item = c.Item("escrita", "#222222", 2, pontos[0])
            for ponto in pontos[1:]:
                item.add(ponto)
            overlay.commit(item)
    ctl.run_handwriting()
    assert esperar(lambda: textos() == ["FUNIL"], 7), textos()
    print("Reconhecedor local pt-BR leu FUNIL")


def executar(fonte, pasta, atraso, ensaio, limite_ms):
    os.environ.update(CANETA_DIR=str(pasta / "perfil"), QT_QPA_PLATFORM="offscreen")
    sys.path.insert(0, str(fonte))
    import caneta as c

    app = QApplication([])
    assert app.platformName() == "offscreen"
    app.setQuitOnLastWindowClosed(False)
    c.load_bundled_fonts()

    class Win32Isolado:
        def __getattr__(self, nome):
            return lambda *args: 0

    c.user32 = Win32Isolado()
    c.force_foreground = lambda hwnd: False
    c.topmost_no_activate = lambda hwnd: None

    def atalhos_isolados(ctl, warn=False):
        ctl.hk = SimpleNamespace(paused=False, stop=lambda: None)

    c.Controller.start_hotkeys = atalhos_isolados
    ctl = c.Controller(app)
    ctl.hold_timer.stop()
    overlay = ctl.overlays[0]
    try:
        ensaios = {
            "traco": lambda: traco(overlay, limite_ms),
            "opcoes": lambda: opcoes(c, ctl),
            "canto": lambda: canto(c, ctl),
            "gravacao": lambda: gravacao(c, ctl, overlay, pasta),
            "fluxo": lambda: fluxo(c, ctl, overlay, pasta),
            "edicao": lambda: edicao(c, ctl, overlay, pasta),
            "letra": lambda: letra(c, ctl, overlay),
            "protecao": lambda: protecao(c, ctl, overlay, pasta),
            "escrita": lambda: escrita(c, ctl, overlay, pasta, atraso, limite_ms),
            "reconhecedor": lambda: reconhecedor(c, ctl, overlay),
        }
        for nome, testar in ensaios.items():
            if ensaio in ("todos", nome):
                print(nome, testar() or "aprovado")
    finally:
        ctl.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonte", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--atraso-ms", type=int, choices=(500, 3000), default=500)
    parser.add_argument("--ensaio", choices=("todos", "traco", "opcoes", "canto", "gravacao", "fluxo",
                                            "edicao", "letra", "protecao", "escrita", "reconhecedor"), default="todos")
    parser.add_argument("--limite-ms", type=float, default=50,
                        help="maior espera aceita na interface; aumente em máquina lenta ou dividida")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="caneta-auditoria-") as temporaria:
        executar(args.fonte.resolve(), Path(temporaria), args.atraso_ms, args.ensaio, args.limite_ms)
