"""Área de anotação e prévia dos dois formatos."""
import time
import winsound
from copy import deepcopy

from PySide6.QtCore import QPointF, QRectF, Signal, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QLabel, QSizePolicy, QVBoxLayout, QWidget

import compor
from gravador import botao, fileira, rotulo
from projeto import FPS

ESTILO = """
QWidget {background:#f6f7f5;color:#172f3b;font:10.5pt "Segoe UI";}
QWidget#branco, QWidget#branco QLabel, QWidget#branco QWidget#transparente {background:white;}
QLabel {background:transparent;}
QLabel#titulo {font-size:20pt;font-weight:700;letter-spacing:-1px;}
QLabel#marca {font-size:18pt;font-weight:700;color:#0b6358;letter-spacing:-1px;}
QLabel#forte {font-size:11pt;font-weight:600;}
QLabel#nota {color:#526b74;font-size:10pt;}
QLabel#indicador {color:#106859;font-weight:700;font-size:10pt;}
QLineEdit,QPlainTextEdit,QComboBox {border:1px solid #cedbd6;background:white;padding:7px 10px;
    border-radius:8px;selection-background-color:#0b695c;}
QLineEdit#nome {font-weight:600;font-size:12pt;min-width:140px;}
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {border:1px solid #097569;}
QComboBox {min-height:22px;}
QComboBox QAbstractItemView {background:white;selection-background-color:#126757;selection-color:white;}
QPushButton {border:1px solid #d0dbd9;background:#ffffff;border-radius:8px;
    color:#193744;padding:7px 11px;font-weight:600;min-height:20px;}
QPushButton:hover {background:#e8f5ee;color:#075249;border-color:#83bda9;}
QPushButton:pressed, QPushButton:checked {background:#cceddf;border-color:#52ad92;color:#075249;}
QPushButton:disabled {color:#8da19f;background:#eef2f1;border-color:#e2e9e6;}
QPushButton#principal {background:#086959;color:white;border-color:#086959;}
QPushButton#principal:hover {background:#075345;}
QPushButton#gravar {background:#c73820;color:white;border-color:#c73820;}
QPushButton#gravar:hover {background:#a12a18;}
QPushButton#perigo {color:#ad311f;}
QPushButton#grande {font-size:12pt;padding:11px 20px;background:#096b59;color:white;}
QPushButton#grande:hover {background:#075345;}
QPushButton#amplo {padding:11px 20px;font-size:12pt;}
QListWidget {border:none;background:transparent;outline:none;padding:1px;}
QListWidget::item {background:white;color:#25424a;border:1px solid #dce7e5;
    border-radius:10px;padding:9px 7px;margin:3px 0;}
QListWidget::item:selected {color:#075447;background:#dcf4e9;border:1px solid #48a993;}
QListWidget::item:hover:!selected {background:#eaf1ee;}
QWidget#barra,QWidget#barra QLabel {background:#142c38;color:white;font-size:11pt;font-weight:600;}
QProgressBar {background:#d7e6e1;border:none;border-radius:4px;text-align:center;}
QProgressBar::chunk {background:#3fbd8f;border-radius:4px;}
QScrollArea {border:none;}
QToolTip {background:#122d3b;color:white;border:none;padding:5px;}
"""


def icone():
    img = QPixmap(128, 128)
    img.fill(Qt.transparent)
    p = compor.pintor(img)
    compor.bloco(p, QRectF(3, 3, 122, 122), compor.VERDE, 33)
    p.setPen(QPen(QColor(compor.OURO), 9, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QRectF(21, 30, 86, 65))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    from PySide6.QtGui import QPolygonF
    p.drawPolygon(QPolygonF([QPointF(54, 46), QPointF(82, 63), QPointF(54, 80)]))
    p.end()
    return QIcon(img)


def ilustracao():
    """Desenha a passagem da tela clicada para os dois formatos."""
    pix = QPixmap(560, 400)
    pix.fill(Qt.transparent)
    p = compor.pintor(pix)
    p.scale(2, 2)
    def caixa(x, y, w, h, cor, raio=5):
        compor.bloco(p, QRectF(x, y, w, h), cor, raio)
    try:
        caixa(16, 34, 225, 135, "#D6EDE4", 65)
        caixa(21, 28, 168, 124, compor.TINTA, 12)
        caixa(25, 48, 160, 100, "#ffffff", 9)
        for i, cor in enumerate((compor.CORAL, compor.OURO, compor.MENTA)):
            caixa(31 + i * 9, 36, 5, 5, cor)
        for i in range(3):
            y = 62 + 29 * i
            caixa(40, y, 18, 18, compor.VERDE, 9)
            compor.texto(p, QRectF(40, y-1, 18, 18), str(i+1), 11, "white", 700, Qt.AlignHCenter)
            caixa(69, y+2, (81, 61, 73)[i], 5, compor.TINTA)
            caixa(69, y+12, (60, 75, 52)[i], 4, "#B6CBC8")
        compor.foco(p, QRectF(30, 55, 150, 90), QPointF(106, 99), 18)
        caixa(166, 48, 80, 140, compor.TINTA, 16)
        caixa(170, 53, 72, 130, compor.PAPEL, 12)
        caixa(195, 57, 22, 5, compor.TINTA)
        caixa(178, 75, 43, 5, compor.TINTA)
        caixa(177, 88, 58, 48, compor.MENTA)
        caixa(191, 97, 30, 30, compor.VERDE, 15)
        from PySide6.QtGui import QPolygonF
        p.setBrush(QColor("white"))
        p.drawPolygon(QPolygonF([QPointF(202, 105), QPointF(213, 112), QPointF(202, 119)]))
        caixa(178, 146, 49, 5, compor.TINTA)
        caixa(178, 156, 36, 5, compor.TINTA)
        caixa(193, 175, 26, 3, "#B6CBC8")
        p.setPen(QPen(QColor("#EFAA25"), 4, Qt.SolidLine, Qt.RoundCap))
        for a, b, c, d in [(214, 30, 215, 14), (231, 34, 244, 21), (247, 45, 263, 39)]:
            p.drawLine(a, b, c, d)
    finally:
        p.end()
    pix.setDevicePixelRatio(2)
    l = QLabel()
    l.setPixmap(pix)
    return l


class Tela(QWidget):
    mudou = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 165)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.CrossCursor)
        self.modo = "foco"
        self.img = self.passo = None
        self.traco = []
        self.historico = []

    def carregar(self, img, passo):
        self.img, self.passo = img, passo
        self.historico = []
        self.traco = []
        self.refazer()

    def refazer(self):
        self.plana = compor.marcado(self.img, self.passo)
        self.update()

    def lembrar(self):
        self.historico = self.historico[-39:] + [deepcopy((self.passo["foco"], self.passo["marcas"]))]

    def desfazer(self):
        if self.historico:
            self.passo["foco"], self.passo["marcas"] = self.historico.pop()
        elif self.passo["marcas"]:
            self.passo["marcas"].pop()
        else:
            self.passo["foco"] = None
        self.refazer()
        self.mudou.emit()

    def sem_foco(self):
        self.lembrar()
        self.passo["foco"] = None
        self.update()
        self.mudou.emit()

    def area(self):
        s = self.img.size().scaled(self.width() - 16, self.height() - 16, Qt.KeepAspectRatio)
        return QRectF((self.width() - s.width()) / 2, (self.height() - s.height()) / 2, s.width(), s.height())

    def coordenada(self, p):
        r = self.area()
        return [max(0., min(1., (p.x() - r.x()) / r.width())),
                max(0., min(1., (p.y() - r.y()) / r.height()))]

    def paintEvent(self, e):
        if not self.img:
            return
        p = compor.pintor(self)
        try:
            r = self.area()
            compor.bloco(p, QRectF(self.rect()), "#DFE8E5", 12)
            img = self.plana
            if self.traco:
                img = compor.marcado(img, {"marcas": [[self.modo, self.traco]]})
            p.drawImage(r, img)
            if self.passo["foco"]:
                x, y = self.passo["foco"]
                compor.foco(p, r, QPointF(r.x() + x * r.width(), r.y() + y * r.height()),
                            max(10, min(r.width(), r.height()) * .082))
        finally:
            p.end()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or not self.area().contains(e.position()):
            return
        pos = self.coordenada(e.position())
        if self.modo == "foco":
            self.lembrar()
            self.passo["foco"] = pos
            self.update()
            self.mudou.emit()
        else:
            self.traco = [pos]

    def mouseMoveEvent(self, e):
        if self.traco:
            self.traco.append(self.coordenada(e.position()))
            if self.modo != "caneta":
                self.traco = [self.traco[0], self.traco[-1]]
            self.update()

    def mouseReleaseEvent(self, e):
        if self.traco:
            self.mouseMoveEvent(e)
            self.lembrar()
            self.passo["marcas"].append([self.modo, self.traco])
            self.traco = []
            self.refazer()
            self.mudou.emit()


def parar_som():
    winsound.PlaySound(None, 0)


def tocar(arquivo):
    winsound.PlaySound(str(arquivo), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)


class Previa(QDialog):
    def __init__(self, pai, projeto):
        super().__init__(pai)
        self.setWindowTitle("Prévia do tutorial")
        self.projeto = projeto
        self.resize(650, min(878, pai.screen().availableGeometry().height() - 90))
        caixa = QVBoxLayout(self)
        self.modo = "guia"
        self.indice = 0
        self.guia = botao("Guia ilustrado", lambda: self.mudar("guia"))
        self.video = botao("Vídeo vertical", lambda: self.mudar("video"))
        for b in (self.guia, self.video):
            b.setCheckable(True)
        caixa.addLayout(fileira(self.guia, self.video, None, botao("Fechar", self.accept)))
        self.visor = QLabel()
        self.visor.setAlignment(Qt.AlignCenter)
        self.visor.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.visor.setMinimumHeight(260)
        caixa.addWidget(self.visor, 1)
        self.status = rotulo("", "nota")
        self.play = botao("Reproduzir", self.iniciar, "principal")
        self.voltar = botao("Anterior", lambda: self.ir(-1))
        self.avancar = botao("Próximo", lambda: self.ir(1))
        caixa.addLayout(fileira(self.voltar, self.status, self.avancar, None, self.play))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.finished.connect(self.parar)
        self.mudar("guia")

    def mudar(self, modo):
        self.parar()
        self.guia.setChecked(modo == "guia")
        self.video.setChecked(modo == "video")
        self.play.setVisible(modo == "video")
        self.modo, self.indice = modo, 0
        self.ir(0)

    def parar(self):
        self.timer.stop()
        parar_som()
        self.play.setText("Reproduzir")

    def ir(self, delta):
        self.parar()
        self.indice += delta
        n = len(self.projeto.passos)
        if self.modo == "guia":
            n = (n + 5) // 6
            self.imagem = compor.guia(self.projeto, self.indice)
            tipo = "Página"
        else:
            self.cena = compor.Cena(self.projeto, self.indice)
            self.imagem = self.cena.quadro(min(self.cena.frames - 1, 2 * FPS))
            tipo = "Passo"
        self.status.setText(f"{tipo} {self.indice+1} de {n}")
        self.voltar.setEnabled(self.indice > 0)
        self.avancar.setEnabled(self.indice < n - 1)
        self.desenhar()

    def desenhar(self):
        self.visor.setPixmap(QPixmap.fromImage(self.imagem).scaled(
            self.visor.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        if hasattr(self, "imagem"):
            self.desenhar()

    def iniciar(self):
        if self.timer.isActive():
            self.parar()
            return
        self.play.setText("Parar")
        if self.cena.passo["voz"]:
            tocar(self.projeto.midia(self.cena.passo["voz"]))
        self.t0 = time.monotonic()
        self.timer.start(33)
        self.tick()

    def tick(self):
        frame = int((time.monotonic() - self.t0) * FPS)
        if frame >= self.cena.frames:
            self.parar()
            if self.indice < len(self.projeto.passos) - 1:
                self.ir(1)
                self.iniciar()
            else:
                self.ir(-self.indice)
            return
        self.imagem = self.cena.quadro(frame)
        self.desenhar()
