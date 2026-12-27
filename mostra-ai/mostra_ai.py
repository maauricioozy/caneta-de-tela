"""Mostra Aí para Windows. O parâmetro --gravar só abre a escolha de origem."""
import os
import sys
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QThread, Qt, QTimer, Signal, QSize
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFileDialog, QHBoxLayout,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QMessageBox, QPlainTextEdit, QProgressBar, QStackedWidget,
                               QVBoxLayout, QWidget)

import compor
from gravador import Audio, Barra, Escolha, botao, fileira, rotulo
from interface import ESTILO, Previa, Tela, icone, ilustracao, parar_som, tocar
from projeto import tem_modelo, BASE, PROJETOS, SAIDAS, Projeto, Conflito, normalizar, novo_passo


class Trabalho(QThread):
    progresso = Signal(int)

    def __init__(self, fn):
        super().__init__()
        self.fn, self.erro, self.resultado = fn, "", None

    def run(self):
        try:
            self.resultado = self.fn(self.progresso.emit)
        except Exception as exc:
            self.erro = str(exc) or type(exc).__name__


def painel(nome=""):
    w = QWidget()
    w.setObjectName(nome)
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(10)
    return w, v


class Editor(QMainWindow):
    def __init__(self, raiz=BASE):
        super().__init__()
        self.raiz = raiz
        self.projetos = raiz / PROJETOS.name
        self.saidas = raiz / SAIDAS.name
        self.projetos.mkdir(exist_ok=True, parents=True)
        self.setWindowTitle("Mostra Aí")
        self.resize(1170, 790)
        self.setMinimumSize(950, 620)
        self.resize(min(self.width(), self.screen().availableGeometry().width() - 40),
                    min(self.height(), self.screen().availableGeometry().height() - 70))
        self.projeto = self.trabalho = self.barra = self.passo = None
        self.removidos = []
        self.sujo = False
        self.auto = QTimer(self)
        self.auto.setSingleShot(True)
        self.auto.timeout.connect(self.salvar)
        self.paginas = QStackedWidget()
        self.setCentralWidget(self.paginas)
        self.montar_inicio()
        self.montar_editor()
        self.inicio()

    def montar_inicio(self):
        janela, v = painel()
        self.paginas.addWidget(janela)
        v.setContentsMargins(48, 34, 48, 32)
        v.addLayout(fileira(rotulo("Mostra Aí", "marca"), None, rotulo("●   Tudo fica neste computador", "indicador")))
        v.addStretch()
        linha = QHBoxLayout()
        linha.addStretch()
        miolo, m = painel()
        miolo.setMaximumWidth(770)
        miolo.setMinimumWidth(700)
        m.setSpacing(16)
        apresentacao, texto = painel()
        texto.addStretch()
        texto.addWidget(rotulo("NOVO TUTORIAL", "indicador"))
        titulo = rotulo("Mostre uma vez.")
        titulo.setStyleSheet("font-size:38pt;font-weight:700;letter-spacing:-2px;")
        texto.addWidget(titulo)
        desc = rotulo("Cada clique vira um passo. Revise sua explicação\ne salve o guia e o vídeo para celular.")
        desc.setStyleSheet("font-size:14pt;color:#486471;")
        texto.addWidget(desc)
        texto.addStretch()
        m.addLayout(fileira(apresentacao, None, ilustracao()))
        self.gravar = botao("●   Gravar tutorial", self.gravar_tutorial, "grande")
        m.addLayout(fileira(self.gravar, botao("Começar com captura", lambda: self.capturar("novo"), "amplo"),
                             botao("Abrir projeto", self.abrir, "amplo"), None))
        m.addSpacing(12)
        m.addWidget(rotulo("PROJETOS RECENTES", "indicador"))
        self.recentes = QListWidget()
        self.recentes.setFixedHeight(166)
        self.recentes.itemClicked.connect(lambda item: self.abrir(item.data(Qt.UserRole)))
        m.addWidget(self.recentes)
        linha.addWidget(miolo)
        linha.addStretch()
        v.addLayout(linha)
        v.addStretch()
        v.addLayout(fileira(rotulo("Os originais ficam na pasta local do projeto.", "nota"),
                            None, botao("Pasta dos projetos", lambda: os.startfile(self.projetos))))

    def inicio(self):
        if not self.salvar():
            return
        parar_som()
        self.projeto = self.passo = None
        self.paginas.setCurrentIndex(0)
        self.recentes.clear()
        arquivos = sorted(self.projetos.glob("*/tutorial.mostra"), key=lambda a: a.stat().st_mtime, reverse=True)
        for a in arquivos[:10]:
            try:
                p = Projeto.abrir(a)
                item = QListWidgetItem(f"{p.titulo}      ·      {len(p.passos)} passos      ·      {a.parent.name[9:-6]}")
                item.setData(Qt.UserRole, str(a))
                self.recentes.addItem(item)
            except (ValueError, OSError, KeyError, TypeError):
                continue
        if not self.recentes.count():
            item = QListWidgetItem("Seu primeiro tutorial aparecerá aqui.")
            item.setFlags(Qt.NoItemFlags)
            self.recentes.addItem(item)

    def montar_editor(self):
        janela, v = painel()
        v.setContentsMargins(22, 18, 22, 14)
        v.setSpacing(14)
        self.paginas.addWidget(janela)
        self.nome = QLineEdit()
        self.nome.setObjectName("nome")
        self.nome.setMaxLength(62)
        self.nome.setPlaceholderText("Nome do tutorial")
        self.nome.textEdited.connect(self.alterou)
        self.status = rotulo("Salvo", "nota")
        self.preview = botao("Prévia", self.previa)
        self.exportar = botao("Exportar os dois", self.exportar_click, "principal")
        v.addLayout(fileira(botao("‹  Início", self.inicio), self.nome, self.status,
                            botao("Salvar", lambda: self.salvar(True)), self.preview, self.exportar))
        corpo = QHBoxLayout()
        corpo.setSpacing(22)
        esquerda, l = painel()
        esquerda.setFixedWidth(232)
        self.contador = rotulo("", "indicador")
        l.addWidget(self.contador)
        self.lista = QListWidget()
        self.lista.setIconSize(QSize(66, 54))
        self.lista.setWordWrap(True)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.currentRowChanged.connect(self.selecionar)
        l.addWidget(self.lista, 1)
        self.subir = botao("↑", lambda: self.mover(-1))
        self.descer = botao("↓", lambda: self.mover(1))
        self.subir.setToolTip("Subir um passo")
        self.descer.setToolTip("Descer um passo")
        self.excluir = botao("Remover", self.remover, "perigo")
        l.addLayout(fileira(self.subir, self.descer, self.excluir))
        self.recuperar = botao("Desfazer remoção", self.restaurar)
        l.addWidget(self.recuperar)
        l.addWidget(botao("+  Adicionar captura", lambda: self.capturar("adicionar")))
        l.addWidget(botao("+  Importar imagem", lambda: self.importar(False)))
        corpo.addWidget(esquerda)
        direita, d = painel()
        self.etapa = rotulo("", "forte")
        self.substituir = botao("Refazer captura", lambda: self.capturar("trocar"))
        self.arquivo = botao("Trocar imagem", lambda: self.importar(True))
        d.addLayout(fileira(self.etapa, None, self.substituir, self.arquivo))
        self.tela = Tela()
        self.tela.mudou.connect(self.atualizar_marca)
        self.grupo = QButtonGroup(self)
        barra = QHBoxLayout()
        barra.setSpacing(5)
        for nome, modo in (("Foco", "foco"), ("Círculo", "círculo"), ("Seta", "seta"),
                           ("Caneta", "caneta"), ("Cobrir dados", "cobrir")):
            b = botao(nome, lambda m=modo: self.ferramenta(m))
            self.grupo.addButton(b)
            b.setCheckable(True)
            b.setChecked(modo == "foco")
            barra.addWidget(b)
        barra.addStretch()
        barra.addWidget(botao("Sem foco", self.tela.sem_foco))
        barra.addWidget(botao("Desfazer", self.tela.desfazer))
        d.addLayout(barra)
        d.addWidget(self.tela, 1)
        self.dica = rotulo("", "nota")
        self.ferramenta("foco")
        d.addWidget(self.dica)
        self.frase = QPlainTextEdit()
        self.frase.setFixedHeight(77)
        self.frase.setPlaceholderText("Digite a instrução ou grave sua voz.")
        self.frase.textChanged.connect(self.alterou)
        self.voz = rotulo("", "nota")
        d.addLayout(fileira(rotulo("Frase do guia e da legenda", "forte"), None, self.voz))
        d.addWidget(self.frase)
        self.ouvir = botao("Ouvir", self.escutar)
        self.gravar_frase = botao("Gravar frase", self.narrar)
        self.importar_voz = botao("Usar áudio", self.escolher_voz)
        self.ditar = botao("Transcrever", self.retranscrever)
        self.silenciar = botao("Tirar voz", self.tirar_voz, "perigo")
        d.addLayout(fileira(self.ouvir, self.gravar_frase, self.importar_voz, self.ditar, self.silenciar, None))
        corpo.addWidget(direita, 1)
        v.addLayout(corpo, 1)
        v.addLayout(fileira(rotulo("Mostra Aí", "marca"), None,
                            rotulo("Confira a voz, a frase e os dados visíveis de cada passo.", "nota"),
                            botao("Pasta local", lambda: os.startfile(self.projeto.pasta))))

    def ferramenta(self, modo):
        self.tela.modo = modo
        self.dica.setText({"foco": "Clique na imagem para reposicionar o destaque e o zoom.",
                           "cobrir": "Arraste sobre o dado. A tarja é opaca nas duas saídas. O original fica no projeto.",
                           "seta": "Arraste até o ponto para onde a seta deve apontar.",
                           "caneta": "Desenhe à mão livre sobre a imagem.",
                           "círculo": "Arraste em torno do que deseja destacar."}[modo])

    def aviso(self, txt):
        QMessageBox.warning(self, "Mostra Aí", str(txt))

    def executar(self, mensagem, funcao, pronto, falhou=None, progresso=False):
        if self.trabalho:
            return
        parar_som()
        self.auto.stop()
        d = QDialog(self, Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        d.setWindowTitle("Mostra Aí")
        d.setWindowModality(Qt.ApplicationModal)
        d.reject = lambda: None
        v = QVBoxLayout(d)
        v.setContentsMargins(32, 26, 32, 26)
        v.addWidget(rotulo(mensagem, "forte"))
        indicador = QProgressBar()
        indicador.setRange(0, 100 if progresso else 0)
        indicador.setTextVisible(False)
        v.addWidget(indicador)
        d.setMinimumWidth(390)
        self.trabalho = t = Trabalho(funcao)

        def concluir():
            self.trabalho = None
            d.accept()
            d.deleteLater()
            t.deleteLater()
            if t.erro:
                if falhou:
                    falhou()
                self.aviso(t.erro)
            else:
                pronto(t.resultado)

        t.progresso.connect(indicador.setValue)
        t.finished.connect(concluir)
        if mensagem:
            d.show()
        t.start()

    def abrir(self, arquivo=None):
        if not arquivo:
            arquivo = QFileDialog.getOpenFileName(self, "Abrir tutorial", str(self.projetos),
                                                  "Projeto Mostra Aí (tutorial.mostra)")[0]
        if arquivo:
            try:
                self.editar(Projeto.abrir(arquivo))
            except Exception as erro:
                self.aviso(erro)

    def editar(self, projeto):
        self.projeto = projeto
        self.passo = None
        self.sujo = False
        self.removidos = []
        self.nome.setText(projeto.titulo)
        self.status.setText("Salvo aqui")
        self.paginas.setCurrentIndex(1)
        self.relistar(0)

    def alterou(self, *_):
        if not self.projeto:
            return
        self.projeto.titulo = self.nome.text().strip() or "Meu tutorial"
        if self.passo:
            self.passo["texto"] = " ".join(self.frase.toPlainText().split())
            self.rotular(self.lista.currentRow())
        self.sujo = True
        self.status.setText("Editando")
        self.auto.start(650)

    def atualizar_marca(self):
        self.miniatura(self.lista.currentRow())
        self.alterou()

    def salvar(self, explicito=False):
        self.auto.stop()
        if self.projeto and (self.sujo or explicito):
            try:
                try:
                    self.projeto.salvar()
                except Conflito:
                    indice = self.lista.currentRow()
                    self.editar(self.projeto.copiar(self.projetos))
                    self.lista.setCurrentRow(indice)
                    self.aviso("Outra janela salvou o projeto. Mantive as duas versões e abri sua cópia local.")
                self.sujo = False
                self.status.setText("Salvo aqui")
                self.status.setToolTip(str(self.projeto.indice))
            except Exception as erro:
                self.status.setText("Falha ao salvar")
                self.aviso(erro)
                return False
        return True

    def rotular(self, i):
        if i < 0:
            return
        s = self.projeto.passos[i]
        item = self.lista.item(i)
        frase = s["texto"] or "Sem frase"
        item.setText(f"{i+1:02d}    " + ("Com voz" if s["voz"] else "Sem voz") + "\n"
                     + (frase[:14].rstrip() + "…" if len(frase) > 15 else frase))
        item.setToolTip(frase)

    def miniatura(self, i):
        passo = self.projeto.passos[i]
        img = compor.marcado(self.projeto.imagem(passo), passo)
        self.lista.item(i).setIcon(QIcon(QPixmap.fromImage(img.scaled(140, 100, Qt.KeepAspectRatio,
                                                                     Qt.SmoothTransformation))))

    def relistar(self, i):
        self.lista.blockSignals(True)
        self.lista.clear()
        for j, passo in enumerate(self.projeto.passos):
            item = QListWidgetItem()
            item.setSizeHint(QSize(186, 76))
            self.lista.addItem(item)
            self.rotular(j)
            self.miniatura(j)
        self.lista.blockSignals(False)
        self.lista.setCurrentRow(i)
        self.recuperar.setVisible(bool(self.removidos))
        self.contador.setText(f"PASSOS   /   {self.lista.count():02}")

    def selecionar(self, i):
        if i < 0:
            return
        parar_som()
        self.passo = passo = self.projeto.passos[i]
        n = len(self.projeto.passos)
        self.subir.setEnabled(i > 0)
        self.descer.setEnabled(i < n - 1)
        self.excluir.setEnabled(n > 1)
        self.etapa.setText(f"Passo {i + 1} de {n}")
        self.frase.blockSignals(True)
        self.frase.setPlainText(passo["texto"])
        self.frase.blockSignals(False)
        self.tela.carregar(self.projeto.imagem(passo), passo)
        self.atualizar_voz()

    def atualizar_voz(self):
        tem = bool(self.passo["voz"])
        for b in (self.ouvir, self.ditar, self.silenciar):
            b.setEnabled(tem)
        automatico = tem_modelo()
        self.ditar.setEnabled(tem and automatico)
        self.ditar.setToolTip("Gerar texto a partir da voz" if automatico else
                              "Execute Instalar.cmd e escolha baixar a transcrição local.")
        self.voz.setText(("Voz gravada" if automatico else "Voz gravada · escreva a frase")
                         if tem else "Sem voz neste passo")
        self.gravar_frase.setText("Regravar frase" if tem else "Gravar frase")
        self.rotular(self.lista.currentRow())

    def mudar_lista(self, i):
        self.sujo = True
        self.salvar()
        self.relistar(i)

    def mover(self, delta):
        i = self.lista.currentRow()
        passos = self.projeto.passos
        passos.insert(i + delta, passos.pop(i))
        self.mudar_lista(i + delta)

    def remover(self):
        i = self.lista.currentRow()
        if len(self.projeto.passos) > 1:
            self.removidos.append((i, self.projeto.passos.pop(i)))
            self.mudar_lista(max(0, i-1))

    def restaurar(self):
        i, passo = self.removidos.pop()
        self.projeto.passos.insert(i, passo)
        self.mudar_lista(i)

    def gravar_tutorial(self):
        self.iniciar("tutorial")

    def narrar(self):
        if self.salvar():
            self.iniciar("voz")

    def escolher(self, modo):
        parar_som()
        self.hide()
        d = Escolha(modo)
        if not d.exec():
            self.show()
            return None
        return d

    def iniciar(self, modo):
        d = self.escolher(modo)
        if not d:
            return
        p = Projeto.criar(raiz=self.projetos) if modo == "tutorial" else self.projeto
        audio = Audio(d.dispositivo, p.pasta / ("tomada-" + uuid4().hex + ".wav"))
        self.barra = Barra(p, d.alvo, audio)
        self.barra.encerrada.connect(lambda: QTimer.singleShot(0, lambda: self.concluir(modo)))
        QTimer.singleShot(150, self.barra.comecar)

    def concluir(self, modo):
        b, self.barra = self.barra, None
        self.show()
        self.raise_()
        self.activateWindow()
        b.deleteLater()
        if b.erro:
            self.aviso(b.erro)
            return
        if b.audio.falha:
            self.aviso("Houve uma interrupção do microfone. Confira a voz dos passos antes de exportar.")
        if modo == "voz":
            if b.pcm:
                self.aplicar_voz(b.pcm)
            else:
                self.aviso("Não recebi áudio. A frase anterior foi mantida.")
            return
        if not b.cliques:
            self.aviso("Nenhum quadro recebido. Verifique se a janela está visível.")
            return
        p = b.projeto
        p.organizar(b.cliques, b.pcm)
        self.editar(p)
        if b.pcm and tem_modelo():
            self.transcrever(p.passos)

    def transcrever(self, passos):
        i = self.lista.currentRow()
        def pronto(n):
            self.relistar(i)
            if n < len(passos):
                self.aviso("Não identifiquei fala em todos os passos. Confira a voz e complete as frases.")
        self.executar("Transcrevendo neste computador…", lambda _: self.projeto.ditar(passos), pronto,
                      lambda: self.relistar(i))

    def retranscrever(self):
        if self.salvar():
            self.transcrever([self.passo])

    def aplicar_voz(self, pcm):
        if not pcm:
            self.aviso("O arquivo não contém áudio. Mantive a frase anterior.")
            return
        self.projeto.voz(self.passo, pcm)
        if tem_modelo():
            self.passo["texto"] = ""
            self.frase.setPlainText("")
        self.atualizar_voz()
        if self.salvar(True) and tem_modelo():
            self.transcrever([self.passo])

    def escolher_voz(self):
        if not self.salvar():
            return
        caminho = QFileDialog.getOpenFileName(self, "Escolha a narração", str(Path.home()),
                                              "Áudio (*.wav *.mp3 *.m4a *.flac *.ogg *.aac)")[0]
        if caminho:
            self.executar("Lendo a voz…", lambda _: normalizar(caminho), self.aplicar_voz)

    def tirar_voz(self):
        if QMessageBox.question(self, "Remover voz", "Manter somente o texto neste passo?") == QMessageBox.Yes:
            parar_som()
            self.passo.update(voz=None, tempos=[])
            self.atualizar_voz()
            self.salvar(True)

    def escutar(self):
        tocar(self.projeto.midia(self.passo["voz"]))

    def capturar(self, operacao):
        if not self.salvar():
            return
        d = self.escolher("foto")
        if d:
            def ler(_):
                frame = d.alvo.avulsa()
                if not frame:
                    raise ValueError("A janela mudou de tamanho. Tente de novo.")
                return frame[1]
            def pronto(img):
                self.show()
                self.aplicar_foto(img, operacao)
            # Nada visível durante o BitBlt, nem a janela de progresso.
            QTimer.singleShot(230, lambda: self.executar("", ler, pronto, self.show))

    def importar(self, trocar):
        arquivo = QFileDialog.getOpenFileName(self, "Imagem do passo", str(Path.home()),
                                              "Captura (*.png *.jpeg *.jpg *.bmp *.webp)")[0]
        if arquivo:
            leitor = QImageReader(arquivo)
            leitor.setAutoTransform(True)
            self.aplicar_foto(leitor.read(), "trocar" if trocar else "adicionar")

    def aplicar_foto(self, img, operacao):
        novo = operacao == "novo"
        p = Projeto.criar(raiz=self.projetos) if novo else self.projeto
        nome = p.foto(img)
        if operacao == "trocar":
            tarjas = [m for m in self.passo["marcas"] if m[0] == "cobrir"]
            self.passo.update(imagem=nome, foco=None, marcas=tarjas)
            i = self.lista.currentRow()
        else:
            p.passos.append(novo_passo(nome))
            i = len(p.passos) - 1
        if novo:
            p.salvar()
            self.editar(p)
        else:
            self.mudar_lista(i)
        self.grupo.buttons()[0].click()
        self.dica.setText("Clique para definir o foco. Confira a posição das tarjas e os dados visíveis.")

    def conferir(self):
        if not self.salvar():
            return False
        for i, p in enumerate(self.projeto.passos):
            if not p["texto"] or len(p["texto"]) > 450:
                self.lista.setCurrentRow(i)
                self.aviso(f"Escreva uma frase de até 450 caracteres no passo {i+1}.")
                self.frase.setFocus()
                return False
        return True

    def previa(self):
        if self.conferir():
            parar_som()
            Previa(self, self.projeto).exec()

    def exportar_click(self):
        if not self.conferir():
            return
        sem = [str(i + 1) for i, p in enumerate(self.projeto.passos) if not p["voz"]]
        alerta = "\nSem voz nos passos " + ", ".join(sem) + "." if sem else ""
        d = QMessageBox(self)
        d.setWindowTitle("Salvar guia e vídeo")
        d.setText("Já conferiu as imagens, as legendas e a voz?")
        d.setInformativeText("Cubra dados privados antes de salvar. A tarja protege a imagem das duas saídas. "
                             "A edição do texto não muda o que você falou." + alerta +
                             f"\n\nUma pasta nova será criada em\n{self.saidas}")
        ok = d.addButton("Salvar os dois", QMessageBox.AcceptRole)
        d.addButton("Voltar", QMessageBox.RejectRole)
        d.exec()
        if d.clickedButton() == ok:
            self.gerar()

    def gerar(self):
        snapshot = Projeto.abrir(self.projeto.indice)
        self.executar("Montando o guia e o vídeo…", lambda cb: compor.exportar(snapshot, self.saidas, cb),
                      self.resultado, progresso=True)

    def resultado(self, pasta):
        self.ultima_saida = pasta
        d = QDialog(self)
        d.setWindowTitle("Mostra Aí")
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 24)
        v.setSpacing(18)
        v.addWidget(rotulo("Seu tutorial está pronto.", "titulo"))
        v.addWidget(rotulo(str(pasta), "nota"))
        v.addLayout(fileira(botao("Abrir guia", lambda: os.startfile(next(pasta.glob("Guia.*")))),
                             botao("Ver MP4", lambda: os.startfile(pasta / "Tutorial.mp4")),
                             botao("Abrir pasta", lambda: os.startfile(pasta), "principal"),
                             botao("Fechar", d.accept)))
        d.exec()

    def closeEvent(self, ev):
        if self.trabalho or self.barra or not self.salvar():
            ev.ignore()
            return
        parar_som()
        ev.accept()
        QApplication.quit()


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(ESTILO)
    app.setWindowIcon(icone())
    app.setApplicationName("Mostra Aí")
    app.setQuitOnLastWindowClosed(False)
    janela = Editor()

    def erro(tipo, ex, tb):
        if janela.barra:
            janela.barra.finalizar()
        janela.show()
        janela.aviso(str(ex) or tipo.__name__)

    sys.excepthook = erro
    if "--gravar" in sys.argv:
        QTimer.singleShot(0, janela.gravar_tutorial)
    else:
        janela.show()
        if len(sys.argv) == 2:
            janela.abrir(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
