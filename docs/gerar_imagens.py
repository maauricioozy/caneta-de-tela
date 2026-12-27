"""Gera as fotos e o GIF do README a partir do app de verdade, sobre uma página inventada.

    python docs/gerar_imagens.py            todas as imagens
    python docs/gerar_imagens.py fotos      só docs/telas/*.png
    python docs/gerar_imagens.py gif        só docs/demo.gif (precisa do ffmpeg no PATH)

A Caneta abre em uma área de trabalho separada do Windows, com pasta de dados temporária: nada aparece
na sua tela, nenhum atalho é registrado e a área de transferência não é usada. Cada traço, clique e
tecla passa pelo código do app. O roteiro só desenha a página de fundo, o cursor e as legendas do GIF.
"""
import ctypes
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path
from types import SimpleNamespace

DOCS = Path(__file__).resolve().parent
RAIZ = DOCS.parent
AREA = "CanetaTesteImagens"
ESCALA = {"fotos": "1.5", "gif": "1"}  # as fotos saem como em um notebook Full HD com escala de 150%


def separar_area():
    """Cria a área de trabalho particular e liga este processo a ela, antes de o Qt começar."""
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.CreateDesktopW.restype = wintypes.HANDLE
    u.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                                 wintypes.DWORD, ctypes.c_void_p]
    u.SetThreadDesktop.argtypes = [wintypes.HANDLE]
    area = u.CreateDesktopW(AREA, None, None, 0, 0x10000000, None)
    if not area or not u.SetThreadDesktop(area):
        sys.exit(f"Não consegui criar a área de trabalho separada (erro {ctypes.get_last_error()}).")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(max(subprocess.call([sys.executable, __file__, parte]) for parte in ESCALA))
    PARTE = sys.argv[1]
    os.environ["QT_SCALE_FACTOR"] = ESCALA[PARTE]
    separar_area()
    PERFIL = tempfile.mkdtemp(prefix="caneta-imagens-")
    os.environ.update(CANETA_DIR=PERFIL, CANETA_DESKTOP_TESTE=AREA)
    sys.path.insert(0, str(RAIZ))

import caneta as c  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QKeyEvent,  # noqa: E402
                           QMouseEvent, QPainter, QPen, QPixmap, QPolygonF)
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

CTRL = Qt.ControlModifier


# ---------------------------------------------------------------- a página de fundo, inventada

PEDIDOS = [("1042", "Padaria do Bairro", "ter, 14h", "ana@exemplo.com.br", "Atrasado"),
           ("1043", "Floricultura Girassol", "qua, 9h", "loja@exemplo.com.br", "Em produção"),
           ("1044", "Café da Praça", "qui, 16h", "cafe@exemplo.com.br", "Em produção"),
           ("1045", "Escola Arco-Íris", "sex, 10h", "escola@exemplo.com.br", "Pronto")]
SELOS = {"Atrasado": ("#FBE1DE", "#A8251C"), "Em produção": ("#FFF0D1", "#7D5200"), "Pronto": ("#DFF1DC", "#28602A")}
COLUNAS = (("Pedido", 56), ("Cliente", 136), ("Entrega", 356), ("Contato", 470), ("Situação", 760))


def letra(px, peso=QFont.Normal, familia="Segoe UI"):
    f = QFont(familia)
    f.setPixelSize(px)
    f.setWeight(peso)
    return f


def pagina(largura, altura, dpr):
    """Painel de pedidos do Ateliê Kiwi, desenhado em uma base de 960 x 540."""
    pm = QPixmap(round(largura * dpr), round(altura * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor("#F3F5EF"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(largura / 960, largura / 960)

    def texto(x, y, t, px, cor, peso=QFont.Normal, w=400, lado=Qt.AlignLeft):
        p.setFont(letra(px, peso))
        p.setPen(QColor(cor))
        p.drawText(QRectF(x, y - 20, w, 40), lado | Qt.AlignVCenter, t)

    def bloco(x, y, w, h, cor, raio=8, borda=None):
        p.setPen(QPen(QColor(borda), 1) if borda else Qt.NoPen)
        p.setBrush(QColor(cor))
        p.drawRoundedRect(QRectF(x, y, w, h), raio, raio)

    p.fillRect(QRectF(0, 0, 960, 54), QColor("#22402F"))
    centro = QPointF(46, 27)
    p.setPen(Qt.NoPen)
    for raio, cor in ((14, "#8A6A3F"), (12.4, "#9CCB52"), (4.4, "#F4F7E4")):
        p.setBrush(QColor(cor))
        p.drawEllipse(centro, raio, raio)
    p.setBrush(QColor("#26331C"))
    for i in range(12):
        a = math.tau * i / 12
        p.drawEllipse(centro + QPointF(7.2 * math.cos(a), 7.2 * math.sin(a)), 0.9, 0.9)
    texto(70, 26, "Ateliê Kiwi", 17, "#FFFFFF", QFont.DemiBold)
    for x, nome in ((212, "Pedidos"), (296, "Clientes"), (382, "Estoque"), (468, "Agenda")):
        texto(x, 26, nome, 13, "#FFFFFF" if nome == "Pedidos" else "#B9CDBF",
              QFont.DemiBold if nome == "Pedidos" else QFont.Normal)
    p.fillRect(QRectF(212, 50, 50, 4), QColor("#9CCB52"))
    bloco(890, 13, 28, 28, "#9CCB52", 14)
    texto(890, 26, "A", 14, "#22402F", QFont.Bold, 28, Qt.AlignHCenter)
    texto(780, 26, "Ana", 13, "#FFFFFF", w=100, lado=Qt.AlignRight)

    texto(32, 84, "Pedidos da semana", 22, "#1C2A21", QFont.DemiBold)
    texto(728, 84, "de terça a sexta", 13, "#66756B", w=200, lado=Qt.AlignRight)
    for i, (nome, valor, cor) in enumerate((("Recebidos", "24", "#1C2A21"), ("Em produção", "8", "#1C2A21"),
                                            ("Prontos", "13", "#1C2A21"), ("Atrasados", "3", "#B3261E"))):
        x = 32 + i * 227
        bloco(x, 110, 215, 72, "#FFFFFF", borda="#DEE4D9")
        texto(x + 18, 131, nome, 13, "#66756B")
        texto(x + 18, 159, valor, 26, cor, QFont.DemiBold)

    bloco(32, 198, 896, 34 + 48 * len(PEDIDOS), "#FFFFFF", borda="#DEE4D9")
    for nome, x in COLUNAS:
        texto(x, 215, nome, 12, "#66756B")
    for i, linha in enumerate(PEDIDOS):
        y = 232 + 48 * i
        p.fillRect(QRectF(33, y, 894, 1), QColor("#E8ECE4"))
        for (nome, x), valor in zip(COLUNAS, linha):
            if nome == "Situação":
                fundo, tinta = SELOS[valor]
                w = QFontMetricsF(letra(12, QFont.DemiBold)).horizontalAdvance(valor) + 24
                bloco(x, y + 12, w, 24, fundo, 12)
                texto(x, y + 23, valor, 12, tinta, QFont.DemiBold, w, Qt.AlignHCenter)
            else:
                texto(x, y + 24, valor, 14, "#1C2A21" if nome != "Contato" else "#3B6E8F",
                      QFont.DemiBold if nome == "Cliente" else QFont.Normal)
    p.end()
    return pm


# ---------------------------------------------------------------- letra de quem escreve com o mouse

# Baseline em y = 0, altura do "x" em -50. Cada letra é uma lista de traços.
LETRAS = {
    "r": (36, [[(2, -46), (5, -20), (6, 0), (6, -22), (13, -42), (24, -49), (32, -44)]]),
    "e": (40, [[(4, -24), (18, -26), (32, -31), (30, -43), (19, -50), (8, -42), (3, -24), (8, -7), (20, 0), (34, -7)]]),
    "n": (44, [[(3, -48), (4, -20), (4, 0), (5, -22), (12, -42), (23, -49), (31, -40), (32, -18), (34, -1), (40, -3)]]),
    "a": (48, [[(31, -40), (20, -49), (7, -42), (2, -24), (6, -6), (16, 0), (27, -10), (31, -30), (32, -47),
                (32, -20), (35, -3), (43, -3)]]),
    "o": (44, [[(20, -49), (7, -42), (2, -24), (7, -6), (19, 0), (31, -8), (35, -26), (30, -43), (18, -49), (12, -45)]]),
    "h": (44, [[(3, -98), (3, -50), (4, 0), (5, -22), (12, -42), (23, -49), (31, -40), (32, -18), (34, -1), (40, -3)]]),
    "t": (36, [[(15, -84), (14, -44), (15, -10), (23, 0), (32, -6)], [(1, -53), (15, -55), (31, -53)]]),
    "g": (46, [[(31, -40), (20, -49), (7, -42), (2, -24), (6, -6), (16, 0), (27, -10), (31, -30), (32, -47),
                (33, -10), (31, 18), (23, 33), (11, 34), (3, 25)]]),
    "j": (32, [[(20, -47), (20, -10), (19, 18), (12, 33), (1, 33), (-5, 24)], [(20, -67), (21, -66)]]),
}


def curva(pontos, passos=7):
    """Catmull-Rom: passa por todos os pontos, como a mão faria."""
    pts = [pontos[0], *pontos, pontos[-1]]
    saida = []
    for (x0, y0), (x1, y1), (x2, y2), (x3, y3) in zip(pts, pts[1:], pts[2:], pts[3:]):
        for i in range(passos):
            t = i / passos
            saida.append(tuple(0.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t
                                      + (3 * b - a - 3 * d + e) * t ** 3)
                               for a, b, d, e in ((x0, x1, x2, x3), (y0, y1, y2, y3))))
    return saida + [pontos[-1]]


def a_mao(frase, x, y, tamanho, semente=5):
    """Traços da frase em pixels, com o tremor e o desalinho de quem escreve com o mouse."""
    sorteio = random.Random(semente)
    tracos = []
    for ch in frase:
        if ch == " ":
            x += 42 * tamanho
            continue
        largura, partes = LETRAS[ch]
        sobe, estica, inclina = sorteio.uniform(-5, 5), sorteio.uniform(0.9, 1.1), sorteio.uniform(-0.12, 0.1)
        fase = sorteio.uniform(0, 6)
        for traco in partes:
            tracos.append([QPoint(round(x + tamanho * (px - inclina * py + 1.9 * math.sin(fase + py / 8))),
                                  round(y + tamanho * (py * estica + sobe + 1.9 * math.cos(fase + px / 7))))
                           for px, py in curva(traco)])
        x += tamanho * (largura + sorteio.uniform(-2, 5))
    return tracos


# ---------------------------------------------------------------- o app, isolado

class Palco:
    """A Caneta de verdade em uma tela de mentira. compor() devolve o que apareceria no monitor."""

    def __init__(self, app, largura, altura):
        self.app, self.w, self.h = app, largura, altura
        self.dpr = app.primaryScreen().devicePixelRatio()
        self.pagina = pagina(largura, altura, self.dpr)
        self.isolar()
        self.ctl = ctl = c.Controller(app)
        ctl.hold_timer.stop()
        ctl.tray.hide()
        self.tela, *outras = ctl.overlays
        for tela in outras:
            tela.hide()
        ctl.overlays = [self.tela]
        self.tela.setGeometry(0, 0, largura, altura)
        ctl.overlay_under_cursor = lambda: self.tela
        ctl.grab_screens = lambda: {self.tela: self.compor(janelas=False)}
        self.cursor, self.canto_da_bolinha = None, QPoint(18, altura - 64)
        self.andar()

    @staticmethod
    def isolar():
        class Win32Parado:
            def __getattr__(self, nome):
                return lambda *args: 0

        class SemClipboard:
            def __getattr__(self, nome):
                return getattr(QGuiApplication, nome)

            @staticmethod
            def clipboard():
                return SimpleNamespace(setPixmap=lambda imagem: None)

        c.user32 = Win32Parado()
        c.QGuiApplication = SemClipboard()
        c.force_foreground = lambda hwnd: False
        c.topmost_no_activate = lambda hwnd: None

    def andar(self, segundos=0.0):
        fim = time.monotonic() + segundos
        self.app.processEvents()
        while time.monotonic() < fim:
            self.app.processEvents()
            time.sleep(0.002)

    @property
    def alvo(self):
        return self.ctl.snips[0] if self.ctl.snips else self.tela

    def compor(self, janelas=True):
        """Junta as janelas do app na ordem em que o Windows mostraria."""
        ctl, pm = self.ctl, QPixmap(self.pagina)
        self.tela.capturing = not janelas  # o app também tira a moldura colorida antes de capturar
        p = QPainter(pm)
        p.drawPixmap(0, 0, self.tela.grab())
        self.tela.capturing = False
        if not janelas:
            p.end()
            return pm
        if ctl.snips:
            p.drawPixmap(0, 0, ctl.snips[0].grab())
        elif ctl.toolbar.isVisible():
            p.drawPixmap(ctl.toolbar.pos(), ctl.toolbar.grab())
        elif ctl.bubble.isVisible():
            p.drawPixmap(self.canto_da_bolinha, ctl.bubble.grab())
        for aviso in ctl.live_notices():
            if isinstance(aviso, c.CaptureToast):
                canto = QPoint(self.w - aviso.W - 18, self.h - aviso.H - 18)
                p.setOpacity(aviso.windowOpacity())
                p.drawPixmap(aviso.pos() - aviso.home + canto, aviso.grab())
                p.setOpacity(1)
        if self.cursor is not None:
            self.pintar_cursor(p, self.cursor, self.alvo.cursor() if ctl.snips or ctl.draw else QCursor())
        p.end()
        return pm

    @staticmethod
    def pintar_cursor(p, pos, cursor):
        """O cursor que o app pediu ao Windows; os do próprio sistema são redesenhados."""
        giros = {Qt.SizeHorCursor: 0, Qt.SizeFDiagCursor: 45, Qt.SizeVerCursor: 90, Qt.SizeBDiagCursor: 135}
        seta = ((0, 0), (15.5, 11.2), (8.5, 12.2), (12.5, 19.5), (9.5, 21.1), (5.5, 13.7), (0, 18.4))
        dupla = ((-11, 0), (-5, -5.5), (-5, -1.5), (5, -1.5), (5, -5.5),
                 (11, 0), (5, 5.5), (5, 1.5), (-5, 1.5), (-5, 5.5))
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(pos)
        if cursor.shape() == Qt.BitmapCursor:
            p.drawPixmap(-cursor.hotSpot(), cursor.pixmap())
        elif cursor.shape() == Qt.CrossCursor:
            for cor, espessura in (("#141416", 4), ("#FFFFFF", 2)):
                p.setPen(QPen(QColor(cor), espessura, Qt.SolidLine, Qt.FlatCap))
                p.drawLine(QPointF(-12, 0), QPointF(12, 0))
                p.drawLine(QPointF(0, -12), QPointF(0, 12))
        else:
            p.rotate(giros.get(cursor.shape(), 0))
            p.setPen(QPen(QColor("#FFFFFF"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(QColor("#141416"))
            p.drawPolygon(QPolygonF([QPointF(*xy) for xy in (dupla if cursor.shape() in giros else seta)]))
        p.restore()

    # --- gestos: tudo entra pelos eventos de mouse e teclado do Qt

    def tecla(self, tecla, mod=Qt.NoModifier):
        QTest.keyClick(self.alvo, tecla, mod)
        self.andar()

    def digitar(self, texto):
        for letra_digitada in texto:  # o QTest.keyClicks aborta com cedilha e til
            QApplication.sendEvent(self.alvo, QKeyEvent(QEvent.KeyPress, 0, Qt.NoModifier, letra_digitada))
        self.andar()

    def clicar(self, x, y):
        QTest.mouseClick(self.alvo, Qt.LeftButton, Qt.NoModifier, QPoint(round(x), round(y)))
        self.andar()

    def passar(self, ponto, botao=Qt.LeftButton):
        """Só o evento: sem botão apertado, o QTest.mouseMove tentaria mexer no cursor do computador."""
        alvo = self.alvo
        QApplication.sendEvent(alvo, QMouseEvent(QEvent.MouseMove, QPointF(ponto), QPointF(alvo.mapToGlobal(ponto)),
                                                 Qt.NoButton, botao, Qt.NoModifier))

    def riscar(self, pontos):
        alvo = self.alvo
        QTest.mousePress(alvo, Qt.LeftButton, Qt.NoModifier, pontos[0])
        for ponto in pontos[1:]:
            self.passar(ponto)
        QTest.mouseRelease(alvo, Qt.LeftButton, Qt.NoModifier, pontos[-1])
        self.andar()

    def reta(self, x1, y1, x2, y2, passos=14):
        self.riscar([QPoint(round(x1 + (x2 - x1) * i / passos), round(y1 + (y2 - y1) * i / passos))
                     for i in range(passos + 1)])

    def usar(self, ferramenta, cor=None, espessura=None):
        if cor is not None:
            self.ctl.set_color_index(cor)
        if espessura is not None:
            self.ctl.set_width(espessura)
        if self.ctl.snips:
            self.alvo.set_tool(ferramenta)
        else:
            self.ctl.select_tool(ferramenta)

    def escrever(self, x, y, texto, cor=None, tamanho=None):
        self.usar("texto", cor)
        if tamanho:
            self.ctl.cfg["tamanho_texto"] = tamanho
        self.clicar(x, y)
        self.digitar(texto)
        self.tecla(Qt.Key_Escape)

    def escrever_no_meio(self, x, y, largura, texto, cor, tamanho):
        w = QFontMetricsF(letra(round(tamanho), familia=self.ctl.text_family())).horizontalAdvance(texto)
        self.escrever(x + (largura - w) / 2, y, texto, cor, tamanho)

    def limpar(self):
        self.ctl.clear()
        self.ctl.board = None
        self.ctl.cfg["tamanho_texto"] = None
        self.andar()


def volta(cx, cy, rx, ry, inicio=-2.2, sobra=0.5, passos=44):
    """Um círculo de mão livre: passa um pouco do ponto em que começou."""
    total = math.tau + sobra
    return [QPoint(round(cx + rx * (1 + 0.05 * k / passos) * math.cos(inicio + total * k / passos)),
                   round(cy + ry * (1 + 0.07 * k / passos) * math.sin(inicio + total * k / passos)))
            for k in range(passos + 1)]


PRETO, ROSA, AMARELO, AZUL, VERDE, BRANCO = 5, 0, 1, 2, 3, 4  # posição na paleta de fábrica


# ---------------------------------------------------------------- fotos

def emoldurar(pm, raio=14, filete=2):
    """Cantos redondos e um contorno fino: sem eles, foto de fundo branco some na página branca do GitHub."""
    media = pm.toImage().scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).pixelColor(0, 0)
    pronta = QPixmap(pm.size())
    pronta.fill(Qt.transparent)
    p = QPainter(pronta)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(pm))
    p.drawRoundedRect(QRectF(pronta.rect()), raio, raio)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#3D444D" if media.lightness() < 110 else "#D1D9E0"), filete))
    borda = QRectF(pronta.rect()).adjusted(filete / 2, filete / 2, -filete / 2, -filete / 2)
    p.drawRoundedRect(borda, raio - filete / 2, raio - filete / 2)
    p.end()
    return pronta


def salvar(pm, nome, recorte=None):
    if recorte is not None:
        dpr = pm.devicePixelRatio()
        pm = pm.copy(QRect(*(round(v * dpr) for v in recorte)))
    destino = DOCS / "telas" / f"{nome}.png"
    destino.parent.mkdir(exist_ok=True)
    pm.setDevicePixelRatio(1)
    emoldurar(pm).save(str(destino))
    print(f"{destino.name}: {pm.width()} x {pm.height()}, {destino.stat().st_size / 1024:.0f} KB")


def foto_barra(palco):
    """A barra de verdade, com o nome de cada grupo escrito embaixo."""
    ctl, barra = palco.ctl, palco.ctl.toolbar
    ctl.select_tool("caneta")
    palco.andar(0.2)
    nomes = ("mouse, caneta, marca-texto,\nborracha, laser, letra bonita\ne texto",
             "linha, seta, retângulo,\nelipse e funis", "cores", "espessura", "tinta que\nsome e\nquadros",
             "desfazer, refazer, limpar,\nrecorte, foto, tutorial,\nopções e recolher")
    margem, topo = 14, 16
    pm = QPixmap(round((barra.width() + 2 * margem) * palco.dpr), round(156 * palco.dpr))
    pm.setDevicePixelRatio(palco.dpr)
    pm.fill(QColor("#F3F5EF"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.drawPixmap(margem, topo, barra.grab())
    p.setFont(letra(18, QFont.DemiBold))
    for grupo, nome in zip(barra.groups, nomes):
        x0 = margem + grupo[0].mapTo(barra, QPoint(0, 0)).x() + 2
        x1 = margem + grupo[-1].mapTo(barra, QPoint(grupo[-1].width(), 0)).x() - 2
        y = topo + barra.height() + 8
        p.setPen(QPen(QColor("#8FA095"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(*xy) for xy in ((x0, y), (x0, y + 6), (x1, y + 6), (x1, y))]))
        p.setPen(QColor("#22402F"))
        p.drawText(QRectF((x0 + x1) / 2 - 150, y + 8, 300, 80), Qt.AlignHCenter | Qt.AlignTop, nome)
    p.end()
    salvar(pm, "barra")


def foto_desenho(palco):
    palco.limpar()
    barra = palco.ctl.toolbar
    casa = barra.pos()
    barra.move((palco.w - barra.width()) // 2, palco.h - barra.height() - 14)
    palco.usar("marca", AMARELO, 6)
    palco.reta(478, 345, 536, 344)
    palco.usar("caneta", ROSA, 5)
    palco.riscar(volta(1061, 342, 74, 30))
    palco.usar("seta", ROSA, 5)
    palco.reta(930, 592, 1003, 388)
    palco.escrever(560, 608, "ligar para a Ana hoje", ROSA, 42)
    palco.usar("caneta", ROSA, 5)
    palco.andar(0.1)
    salvar(palco.compor(), "desenho")
    barra.move(casa)


def foto_recorte(palco):
    palco.limpar()
    ctl = palco.ctl
    ctl.start_snip()
    palco.andar(0.1)
    palco.reta(36, 256, 1244, 572)
    palco.usar("passo", ROSA, 5)
    for x in (157, 450, 987):
        palco.clicar(x, 343)
    palco.usar("tarja")
    for i in range(len(PEDIDOS)):
        palco.reta(618, 327 + 64 * i, 836, 359 + 64 * i)
    palco.andar(0.1)
    salvar(palco.compor(), "recorte")
    ctl.cancel_snip()
    palco.andar()


def foto_funil(palco):
    palco.limpar()
    ctl = palco.ctl
    ctl.toggle_board("preto")
    ctl.set_funnel_stages(3)
    palco.usar("funil", AZUL, 5)
    palco.reta(210, 150, 730, 610)
    palco.usar("texto", BRANCO)
    palco.clicar(470, 225)
    for nome, total in (("Visitas", "1.000"), ("Orçamentos", "140"), ("Vendas", "37")):
        palco.digitar(nome)
        palco.tecla(Qt.Key_Return)
        palco.digitar(total)
        palco.tecla(Qt.Key_Return)
        if nome == "Orçamentos":
            palco.tecla(Qt.Key_Right)
        if nome != "Vendas":
            palco.tecla(Qt.Key_Return)
    palco.andar(0.1)
    salvar(palco.compor(), "funil")
    palco.tecla(Qt.Key_Right)
    print("  conversão calculada pelo app:", [it.text for it in palco.tela.items if it.text.endswith("%")])
    palco.tecla(Qt.Key_Escape)


def foto_letra(palco):
    """Antes e depois da letra bonita. Quem lê os traços é o reconhecedor de escrita do Windows."""
    palco.limpar()
    palco.ctl.toggle_board("branco")
    palco.usar("escrita", PRETO, 5)
    for traco in a_mao("entrega hoje", 250, 300, 0.95):
        palco.riscar(traco)
    area = (215, 175, 640, 190)
    salvar(palco.compor(), "letra-antes", area)
    limite = time.monotonic() + 30
    while time.monotonic() < limite and any(it.tool == "escrita" for it in palco.tela.items):
        palco.andar(0.05)
    palco.andar(0.2)
    print("  lido pelo Windows:", [it.text for it in palco.tela.items])
    salvar(palco.compor(), "letra-depois", area)


def foto_quadro(palco):
    palco.limpar()
    palco.ctl.toggle_board("branco")
    palco.usar("marca", AMARELO, 9)
    palco.reta(100, 128, 412, 130)
    palco.escrever(92, 118, "Plano da semana", PRETO, 46)
    for x, nome, cor in ((90, "Pedido", AZUL), (490, "Produção", ROSA), (890, "Entrega", VERDE)):
        palco.usar("retangulo", cor, 5)
        palco.reta(x, 210, x + 280, 320)
        palco.escrever_no_meio(x, 265, 280, nome, PRETO, 44)
    palco.usar("seta", PRETO, 4)
    palco.reta(384, 265, 476, 265)
    palco.reta(784, 265, 876, 265)
    for i, nome in enumerate(("comprar tinta azul", "ligar para a Padaria do Bairro", "embalar o pedido 1042")):
        y = 420 + 78 * i
        palco.usar("retangulo", PRETO, 3)
        palco.reta(100, y - 14, 128, y + 14)
        palco.escrever(150, y, nome, PRETO, 38)
    palco.usar("caneta", ROSA, 5)
    palco.riscar([QPoint(*xy) for xy in ((102, 417), (107, 424), (113, 430), (120, 421), (130, 406), (142, 390))])
    palco.usar("marca", VERDE, 15)  # uma fatia de kiwi, para não ficar só em caixinha
    palco.riscar(volta(1030, 520, 62, 60, sobra=0))
    palco.usar("caneta", VERDE, 7)
    palco.riscar(volta(1030, 520, 104, 100, sobra=0.3))
    palco.usar("caneta", PRETO, 6)
    for i in range(12):
        dx, dy = math.cos(math.tau * i / 12), math.sin(math.tau * i / 12)
        palco.reta(1030 + 46 * dx, 520 + 44 * dy, 1030 + 53 * dx, 520 + 51 * dy, 3)
    palco.usar("caneta", ROSA, 5)
    palco.andar(0.1)
    salvar(palco.compor(), "quadro-branco")


def fotos_configuracoes(palco):
    palco.limpar()
    ctl = palco.ctl
    for modo, nome in ((Qt.ColorScheme.Light, "claro"), (Qt.ColorScheme.Dark, "escuro")):
        palco.app.styleHints().setColorScheme(modo)
        palco.andar(0.2)
        ctl.open_settings()
        ctl.hold_timer.stop()
        palco.andar(0.4)
        salvar(ctl.settings.grab(), f"configuracoes-{nome}")
        ctl.settings.close()
        palco.andar(0.2)


def tutorial(palco):
    """O editor instalado, com a mesma página de pedidos e as caixas de contato cobertas."""
    sys.path.insert(0, str(RAIZ / "mostra-ai"))
    from interface import ESTILO
    from mostra_ai import Editor
    from projeto import Projeto, novo_passo

    editor = Editor(Path(PERFIL) / "mostra-ai")
    editor.setStyleSheet(ESTILO)
    editor.resize(1140, 728)
    projeto = Projeto.criar("Como conferir um pedido atrasado", editor.projetos)
    foto = pagina(960, 540, palco.dpr).toImage()
    foto.setDevicePixelRatio(1)
    for x, y, frase in [(236, 26, "Abra a aba Pedidos."),
                        (796, 256, "Procure o selo Atrasado na coluna Situação."),
                        (383, 256, "Confira a data de entrega na mesma linha.")]:
        passo = novo_passo(projeto.foto(foto), [x / 960, y / 540])
        passo["texto"] = frase
        passo["marcas"] = [["cobrir", [[461 / 960, (242 + i * 48) / 540],
                                       [635 / 960, (270 + i * 48) / 540]]] for i in range(4)]
        projeto.passos.append(passo)
    projeto.salvar()
    editor.editar(projeto)
    editor.show()
    palco.andar(0.12)
    return editor


def foto_tutorial(palco):
    editor = tutorial(palco)
    editor.lista.setCurrentRow(1)
    palco.andar(0.1)
    salvar(editor.grab(), "tutorial")
    editor.hide()


def fotos(app, so=()):
    palco = Palco(app, 1280, 720)
    for tirar in (foto_barra, foto_desenho, foto_recorte, foto_funil, foto_letra, foto_quadro, fotos_configuracoes, foto_tutorial):
        if not so or tirar.__name__ in so:
            tirar(palco)
    palco.ctl.shutdown()


# ---------------------------------------------------------------- GIF

class Filme:
    """Grava em tempo real, 12,5 quadros por segundo, com uma faixa de legenda embaixo."""

    FPS, FAIXA = 12.5, 56

    def __init__(self, palco):
        self.palco, self.legenda, self.quadros = palco, "", []
        self.relogio = time.monotonic()

    def quadro(self, vezes=1):
        for _ in range(vezes):
            self.relogio += 1 / self.FPS
            self.palco.andar(max(0.0, self.relogio - time.monotonic()))
            pm = QPixmap(self.palco.w, self.palco.h + self.FAIXA)
            pm.fill(QColor("#141416"))
            p = QPainter(pm)
            p.drawPixmap(0, 0, self.palco.compor())
            p.setFont(letra(23, QFont.DemiBold))
            p.setPen(QColor("#F4F4F2"))
            p.drawText(QRectF(0, self.palco.h, self.palco.w, self.FAIXA - 2), Qt.AlignCenter, self.legenda)
            p.end()
            self.quadros.append(pm)

    def mover(self, pontos, quadros, apertar=False, soltar=False):
        """Leva o cursor pelos pontos, acelerando e freando. Com apertar, desenha enquanto anda."""
        palco, dado = self.palco, 0
        if apertar:
            QTest.mousePress(palco.alvo, Qt.LeftButton, Qt.NoModifier, pontos[0])
        for n in range(1, quadros + 1):
            t = n / quadros
            ate = round((len(pontos) - 1) * t * t * (3 - 2 * t))
            for ponto in pontos[dado + 1:ate + 1]:
                palco.passar(ponto, Qt.LeftButton if apertar else Qt.NoButton)
            dado = ate
            palco.cursor = QPointF(pontos[ate])
            self.quadro()
        if soltar:
            QTest.mouseRelease(palco.alvo, Qt.LeftButton, Qt.NoModifier, pontos[-1])

    def ir(self, x, y, quadros):
        a, b = self.palco.cursor, QPointF(x, y)
        curva_leve = QPointF(a.y() - b.y(), b.x() - a.x()) * 0.06
        self.mover([(a + (b - a) * (i / 40) + curva_leve * math.sin(math.pi * i / 40)).toPoint() for i in range(41)],
                   quadros)

    def arrastar(self, x, y, quadros):
        a, b = self.palco.cursor, QPointF(x, y)
        self.mover([(a + (b - a) * (i / 40)).toPoint() for i in range(41)], quadros, apertar=True, soltar=True)

    def clicar(self):
        QTest.mouseClick(self.palco.alvo, Qt.LeftButton, Qt.NoModifier, self.palco.cursor.toPoint())

    def emendar(self, quadros=5):
        """Dissolve o fim no começo, para o GIF voltar sem tranco."""
        primeiro, ultimo = self.quadros[0], self.quadros[-1]
        for n in range(1, quadros + 1):
            pm = QPixmap(ultimo)
            p = QPainter(pm)
            p.setOpacity(n / (quadros + 1))
            p.drawPixmap(0, 0, primeiro)
            p.end()
            self.quadros.append(pm)

    def gravar(self, destino):
        with tempfile.TemporaryDirectory(prefix="caneta-gif-") as pasta:
            for n, pm in enumerate(self.quadros):
                pm.save(f"{pasta}/{n:04d}.png")
            filtro = "split[a][b];[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(self.FPS), "-i", f"{pasta}/%04d.png",
                            "-vf", filtro, "-loop", "0", str(destino)], check=True)
        print(f"{destino.name}: {self.quadros[0].width()} x {self.quadros[0].height()}, {len(self.quadros)} quadros, "
              f"{len(self.quadros) / self.FPS:.1f} s, {destino.stat().st_size / 1024 / 1024:.2f} MB")


def gif(app):
    """A história: marcar algo na tela, recortar, numerar dois passos, tarjar um dado e copiar."""
    palco = Palco(app, 960, 540)
    ctl, filme = palco.ctl, Filme(palco)
    ctl.collapse_toolbar()
    ctl.set_width(5)
    palco.cursor = QPointF(560, 372)
    palco.andar(0.4)
    filme.relogio = time.monotonic()

    filme.legenda = "Ctrl+Shift+2: risque por cima de qualquer janela"
    filme.quadro(5)
    ctl.select_tool("caneta")
    circulo = volta(796, 256, 58, 24, passos=60)
    filme.ir(circulo[0].x(), circulo[0].y(), 9)
    filme.mover(circulo, 17, apertar=True, soltar=True)
    filme.quadro(4)

    filme.legenda = "Ctrl+Q: recorte só a parte que interessa"
    ctl.start_snip()
    filme.ir(24, 192, 12)
    filme.quadro(2)
    filme.arrastar(936, 430, 12)
    filme.quadro(6)

    filme.legenda = "Tecla N: um clique numera cada passo"
    palco.tecla(Qt.Key_N)
    filme.ir(116, 256, 11)
    filme.clicar()
    filme.quadro(5)
    filme.ir(716, 256, 11)
    filme.clicar()
    filme.quadro(2)
    filme.ir(690, 316, 5)  # tira o cursor de cima do número
    filme.quadro(4)

    filme.legenda = "Tecla X: a tarja cobre o que não pode aparecer"
    palco.tecla(Qt.Key_X)
    filme.ir(462, 243, 10)
    filme.arrastar(630, 269, 12)
    filme.quadro(9)

    filme.legenda = "Ctrl+C: a imagem está pronta para colar"
    palco.tecla(Qt.Key_C, CTRL)
    filme.quadro(12)

    editor = tutorial(palco)
    for passo in (0, 1):
        editor.lista.setCurrentRow(passo)
        palco.andar(0.1)
        pm = QPixmap(palco.w, palco.h + filme.FAIXA)
        pm.fill(QColor("#141416"))
        p = QPainter(pm)
        img = editor.grab().scaled(palco.w, palco.h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((palco.w - img.width()) // 2, 0, img)
        p.setFont(letra(23, QFont.DemiBold))
        p.setPen(QColor("#F4F4F2"))
        p.drawText(QRectF(0, palco.h, palco.w, filme.FAIXA - 2), Qt.AlignCenter,
                   "Gravar tutorial transforma seus cliques em um guia e um vídeo")
        p.end()
        filme.quadros.extend([pm] * 16)
    editor.hide()
    filme.emendar()
    filme.gravar(DOCS / "demo.gif")
    ctl.shutdown()


if __name__ == "__main__":
    aplicativo = QApplication([])
    aplicativo.setQuitOnLastWindowClosed(False)
    aplicativo.styleHints().setColorScheme(Qt.ColorScheme.Light)
    c.load_bundled_fonts()
    if PARTE == "gif":
        gif(aplicativo)
    else:
        fotos(aplicativo, sys.argv[2:])
    shutil.rmtree(PERFIL, ignore_errors=True)
    sys.stdout.flush()
    # A saída normal libera os recursos de áudio carregados pelo editor.
    sys.exit(0)
