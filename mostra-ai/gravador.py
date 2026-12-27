"""Escolha explícita de origem, controles flutuantes e áudio local."""
import queue
import time
import wave

import numpy as np
import sounddevice as sd
from PySide6.QtCore import QEventLoop, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout, QLabel,
                               QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from captura import Alvo, Captura, janelas, u
from projeto import HZ, ler_wav


def botao(s, fn, tipo=""):
    b = QPushButton(s)
    b.setAutoDefault(False)
    b.setObjectName(tipo)
    b.clicked.connect(lambda _=False: fn())
    return b


def rotulo(s, tipo=""):
    l = QLabel(s)
    l.setTextFormat(Qt.PlainText)
    l.setObjectName(tipo)
    return l


def fileira(*itens):
    caixa = QHBoxLayout()
    caixa.setSpacing(8)
    for item in itens:
        if item is None:
            caixa.addStretch()
        else:
            caixa.addWidget(item)
    return caixa


def entradas():
    fontes = []
    try:
        for i, dev in enumerate(sd.query_devices()):
            if dev["max_input_channels"] and sd.query_hostapis(dev["hostapi"])["name"] == "Windows WASAPI":
                fontes.append((dev["name"], i))
        if not fontes:
            fontes = [(f"{d['name']} ({i})", i) for i, d in enumerate(sd.query_devices())
                      if d["max_input_channels"]]
    except sd.PortAudioError:
        return []
    fontes.sort(key=lambda item: item[1] != sd.default.device[0])
    return fontes


class Audio:
    """Um WAV de recuperação. A pausa fecha fisicamente a entrada."""
    def __init__(self, dispositivo, destino):
        self.dispositivo, self.destino = dispositivo, destino
        self.fluxo = self.wav = None
        self.amostras = 0
        self.ativo = False
        self.pico = 0
        self.falha = False
        self.fila = queue.SimpleQueue()
        self.acumulado = 0.

    def tempo(self):
        if self.dispositivo is not None:
            return self.amostras / HZ
        return self.acumulado + (time.monotonic() - self.t0 if self.ativo else 0.)

    def receber(self, dados, n, instante, status):
        if self.ativo:
            self.fila.put(bytes(dados))
            self.amostras += n
            if status:
                self.falha = True

    def iniciar(self):
        if self.dispositivo is not None:
            if not self.wav:
                self.wav = wave.open(str(self.destino), "wb")
                self.wav.setparams((1, 2, HZ, 0, "NONE", ""))
            self.fluxo = sd.RawInputStream(device=self.dispositivo, channels=1, samplerate=HZ,
                                           dtype="int16", blocksize=960, callback=self.receber)
            self.fluxo.start()
        self.t0 = time.monotonic()
        self.ativo = True

    def drenar(self):
        while not self.fila.empty():
            dados = self.fila.get_nowait()
            self.wav.writeframes(dados)
            x = np.frombuffer(dados, dtype="<i2")
            self.pico = max(self.pico * .90, abs(int(x.min())), abs(int(x.max())))

    def pausar(self):
        self.acumulado = self.tempo()
        self.ativo = False
        if self.fluxo:
            self.fluxo.close()
            self.fluxo = None
        self.drenar()

    def fechar(self):
        self.pausar()
        if self.wav:
            self.wav.close()
            self.wav = None
            return ler_wav(self.destino)
        return b""


class Selecao(QWidget):
    def __init__(self, tela, encerrar, pai=None):
        super().__init__(pai, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        self.setScreen(tela)
        self.setGeometry(tela.geometry())
        self.inicio = None
        self.area = QRect()
        self.encerrar = encerrar

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(2, 18, 32, 105))
        p.setPen(Qt.white)
        p.drawText(self.rect().adjusted(0, 32, 0, 0), Qt.AlignHCenter | Qt.AlignTop,
                   "Arraste para selecionar uma área deste monitor.   Esc para cancelar.")
        if not self.area.isEmpty():
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.fillRect(self.area, QColor(0, 0, 0, 1))
            p.setPen(QPen(QColor("#50EDBA"), 3))
            p.drawRect(self.area)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.encerrar(None)
        else:
            self.inicio = e.position().toPoint()

    def mouseMoveEvent(self, e):
        if self.inicio is not None:
            self.area = QRect(self.inicio, e.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self, e):
        if self.inicio is None:
            return
        self.mouseMoveEvent(e)
        if min(self.area.width(), self.area.height()) < 42:
            self.inicio = None
            return
        # A origem de cada QScreen no Windows já está em pixels físicos.
        k = self.devicePixelRatioF()
        r = self.area
        x, y = round(r.x() * k), round(r.y() * k)
        self.encerrar(Alvo(area=(self.x() + x, self.y() + y,
                                 round((r.right() + 1) * k) - x, round((r.bottom() + 1) * k) - y)))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.encerrar(None)

    def closeEvent(self, e):
        self.encerrar(None)


def selecionar(pai):
    loop = QEventLoop()
    alvo = None

    def fim(a):
        nonlocal alvo
        alvo = a
        loop.quit()

    telas = [Selecao(t, fim, pai) for t in QApplication.screens()]
    for tela in telas:
        tela.show()
        tela.raise_()
    telas[0].activateWindow()
    loop.exec()
    for tela in telas:
        tela.hide()
        tela.deleteLater()
    return alvo


class Escolha(QDialog):
    def __init__(self, modo):
        super().__init__()
        self.modo = modo
        self.alvo = self.dispositivo = None
        self.setWindowTitle("Mostra Aí")
        self.setFixedWidth(530)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(15)
        titulo = {"tutorial": "Gravar tutorial", "foto": "Nova captura", "voz": "Gravar esta frase"}[modo]
        layout.addWidget(rotulo(titulo, "titulo"))
        if modo != "voz":
            layout.addWidget(rotulo("O que você quer mostrar?", "forte"))
            self.combo = QComboBox()
            self.combo.setMinimumWidth(340)
            self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            self.combo.currentIndexChanged.connect(self.mudou)
            layout.addLayout(fileira(self.combo, botao("Atualizar", self.atualizar)))
            self.area = botao("Selecionar área da tela", self.recortar)
            layout.addWidget(self.area)
            aviso = rotulo("Janela inclui só o conteúdo dela. Área inclui tudo que ficar dentro do retângulo, "
                           "inclusive avisos de outros programas.", "nota")
            aviso.setWordWrap(True)
            layout.addWidget(aviso)
            self.atualizar()
        if modo != "foto":
            layout.addWidget(rotulo("Narração", "forte"))
            self.audio = QComboBox()
            for nome, i in entradas():
                self.audio.addItem(nome, i)
            if modo == "tutorial":
                self.audio.addItem("Sem microfone, vou narrar depois", None)
            layout.addWidget(self.audio)
        if modo == "tutorial":
            nota = rotulo("Um clique cria um passo. Fale uma frase por clique e deixe uma pequena pausa entre elas. "
                          "Só a gravação iniciada aqui usa o microfone.", "nota")
            nota.setWordWrap(True)
            layout.addWidget(nota)
        self.confirmar = botao("Capturar" if modo == "foto" else "Iniciar gravação", self.iniciar, "gravar")
        layout.addLayout(fileira(botao("Cancelar", self.reject), None, self.confirmar))

    def atualizar(self):
        self.combo.clear()
        self.combo.addItem("Escolha uma janela…", None)
        for titulo, alvo in janelas():
            self.combo.addItem(titulo, alvo)

    def mudou(self, i):
        self.alvo = self.combo.currentData()
        self.area.setText("Selecionar área da tela")

    def recortar(self):
        # Ocultar um QDialog modal encerra o exec() antes de confirmar a origem.
        self.setWindowOpacity(0)
        try:
            a = selecionar(self)
        finally:
            self.setWindowOpacity(1)
            self.raise_()
            self.activateWindow()
        if a:
            self.combo.setCurrentIndex(0)
            self.alvo = a
            self.area.setText(f"Área selecionada   {a.area[2]} × {a.area[3]} px    •    Trocar")

    def iniciar(self):
        if self.modo != "voz" and not self.alvo:
            QMessageBox.information(self, "Mostra Aí", "Escolha uma janela ou arraste uma área na tela.")
            return
        if self.modo != "foto":
            self.dispositivo = self.audio.currentData()
            if self.modo == "voz" and self.dispositivo is None:
                QMessageBox.warning(self, "Mostra Aí", "Não encontrei microfone. Confira as entradas do Windows.")
                return
        self.accept()


class Barra(QWidget):
    encerrada = Signal()
    def __init__(self, projeto, alvo, audio):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setWindowTitle("Mostra Aí | Gravação")
        self.setObjectName("barra")
        self.projeto, self.alvo, self.audio = projeto, alvo, audio
        self.cliques = []
        self.ultima = self.cap = None
        self.pcm = b""
        self.erro = ""
        self.pausada = self.terminou = False
        self.arraste = None
        self.estado = rotulo("Preparando…", "luz")
        self.estado.setFixedWidth(210)
        self.nivel = QProgressBar()
        self.nivel.setRange(0, 100)
        self.nivel.setTextVisible(False)
        self.nivel.setFixedSize(48, 9)
        self.nivel.setVisible(self.audio.dispositivo is not None)
        self.pausa = botao("Pausar", self.alternar)
        self.parar = botao("Encerrar", self.finalizar, "gravar")
        self.marcar = botao("+ Passo", self.adicionar)
        self.marcar.setVisible(bool(alvo))
        self.setLayout(fileira(rotulo("⠿", "luz"), self.estado, self.nivel, self.marcar, self.pausa, self.parar))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.atualizar)
        self.timer.setInterval(65)

    def comecar(self):
        self.adjustSize()
        telas = QApplication.screens()
        area = self.alvo.limites() if self.alvo else None
        tela = QApplication.screenAt(QCursor.pos()) or telas[0]
        if area:
            tela = next((t for t in telas if not t.geometry().intersects(QRect(*area))), tela)
        r = tela.availableGeometry()
        self.move(r.center().x() - self.width() // 2, r.top() + 18)
        self.show()
        self.raise_()
        if not u.SetWindowDisplayAffinity(int(self.winId()), 0x11) and self.alvo and self.alvo.area:
            if QRect(*self.alvo.area).intersects(self.frameGeometry()):
                self.erro = "Não consegui excluir a barra. Selecione uma área menor ou uma janela."
                self.finalizar()
                return
        self.retomar()

    def retomar(self):
        self.pausada = False
        self.pausa.setText("Pausar")
        self.estado.setText("Preparando…")
        self.inicio = time.monotonic()
        self.marcar.setEnabled(False)
        if self.alvo:
            self.cap = Captura(self.alvo, self.audio.tempo)
            self.cap.iniciar()
        self.timer.start()

    def alternar(self):
        if self.pausada:
            self.retomar()
        else:
            self.suspender()

    def consumir(self):
        if not self.cap:
            return
        while not self.cap.fila.empty():
            t, foco, imagem = self.cap.fila.get_nowait()
            self.cliques.append(dict(t=t, foco=foco, imagem=self.projeto.foto(imagem)))
        if self.cap.ultima:
            self.ultima = self.cap.ultima[2]

    def suspender(self):
        self.timer.stop()
        self.pausada = True
        self.pausa.setText("Retomar")
        self.estado.setText("Ⅱ   Pausado")
        self.nivel.setValue(0)
        self.marcar.setEnabled(False)
        if self.cap:
            self.cap.fechar()
        self.audio.pausar()
        self.consumir()
        self.cap = None

    def adicionar(self):
        if self.cap and self.cap.ativo and self.cap.ultima:
            self.cap.fila.put((self.audio.tempo(), None, self.cap.ultima[2]))

    def atualizar(self):
        try:
            if self.cap and self.cap.erro:
                raise RuntimeError(self.cap.erro)
            if self.cap and (not self.cap.preparada() or time.monotonic() - self.cap.ultima[0] > 1.5):
                if time.monotonic() - self.inicio > 3:
                    raise RuntimeError("A janela não respondeu. Restaure-a ou escolha uma área.")
                return
            if not self.audio.ativo:
                self.audio.iniciar()
                if self.cap:
                    self.cap.ligar()
                    self.marcar.setEnabled(True)
            self.audio.drenar()
            if self.audio.fluxo and not self.audio.fluxo.active:
                raise RuntimeError("O áudio parou. Verifique o microfone.")
            self.consumir()
            s = int(self.audio.tempo())
            passos = f"   •   {len(self.cliques)} passos" if self.alvo else "   •   Voz"
            self.estado.setText(f"●  REC   {s // 60:02}:{s % 60:02}{passos}")
            self.nivel.setValue(int(min(100, 100 * (self.audio.pico / 20000) ** .5)))
        except Exception as erro:
            self.suspender()
            QMessageBox.warning(self, "Gravação pausada", str(erro))

    def finalizar(self):
        if self.terminou:
            return
        self.terminou = True
        try:
            self.suspender()
            self.pcm = self.audio.fechar()
            if self.alvo and not self.cliques and self.ultima is not None:
                self.cliques.append(dict(t=0, foco=None, imagem=self.projeto.foto(self.ultima)))
        except Exception as erro:
            self.erro = str(erro)
        self.hide()
        self.encerrada.emit()

    def closeEvent(self, e):
        self.finalizar()

    def mousePressEvent(self, e):
        self.arraste = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self.arraste is not None:
            self.move(e.globalPosition().toPoint() - self.arraste)

    def mouseReleaseEvent(self, e):
        self.arraste = None
