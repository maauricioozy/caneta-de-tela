"""Captura limitada ao alvo escolhido. Não há leitura de teclado."""
import ctypes as ct
import os
import queue
import threading
import time
from ctypes import wintypes as w
from dataclasses import dataclass

from PySide6.QtGui import QImage

u = ct.WinDLL("user32", use_last_error=True)
g = ct.WinDLL("gdi32", use_last_error=True)
k = ct.WinDLL("kernel32", use_last_error=True)
PTR = ct.c_void_p
I = ct.c_int
H = w.HWND
LONG = ct.c_ssize_t
CALL = ct.WINFUNCTYPE(LONG, I, w.WPARAM, w.LPARAM)
ENUM = ct.WINFUNCTYPE(w.BOOL, H, w.LPARAM)


def api(dll, nome, retorno, *args):
    fn = getattr(dll, nome)
    fn.restype, fn.argtypes = retorno, args
    return fn


api(u, "GetWindowThreadProcessId", w.DWORD, H, PTR)
api(u, "GetClientRect", I, H, PTR)
api(u, "ClientToScreen", I, H, PTR)
api(u, "IsWindowVisible", I, H)
api(u, "IsIconic", I, H)
api(u, "GetWindowTextW", I, H, w.LPWSTR, I)
api(u, "EnumWindows", I, ENUM, w.LPARAM)
api(u, "WindowFromPoint", H, w.POINT)
api(u, "GetAncestor", H, H, w.UINT)
api(u, "GetDC", PTR, H)
api(u, "ReleaseDC", I, H, PTR)
api(u, "PrintWindow", I, H, PTR, w.UINT)
api(u, "SetWindowDisplayAffinity", I, H, w.DWORD)
api(g, "CreateCompatibleDC", PTR, PTR)
api(g, "CreateDIBSection", PTR, PTR, PTR, w.UINT, PTR, PTR, w.DWORD)
api(g, "SelectObject", PTR, PTR, PTR)
api(g, "BitBlt", I, PTR, I, I, I, I, PTR, I, I, w.DWORD)
api(g, "DeleteObject", I, PTR)
api(g, "DeleteDC", I, PTR)
api(k, "GetModuleHandleW", PTR, w.LPCWSTR)
api(u, "SetWindowsHookExW", PTR, I, CALL, PTR, w.DWORD)
api(u, "UnhookWindowsHookEx", I, PTR)
api(u, "CallNextHookEx", LONG, PTR, I, w.WPARAM, w.LPARAM)
api(u, "PostThreadMessageW", I, w.DWORD, w.UINT, w.WPARAM, w.LPARAM)
api(u, "GetMessageW", I, PTR, H, w.UINT, w.UINT)
api(u, "PeekMessageW", I, PTR, H, w.UINT, w.UINT, w.UINT)


def dono(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(hwnd, ct.byref(pid))
    return pid.value


def cliente(hwnd):
    r, p = w.RECT(), w.POINT()
    if (not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd)
            or not u.GetClientRect(hwnd, ct.byref(r)) or not u.ClientToScreen(hwnd, ct.byref(p))
            or min(r.right, r.bottom) < 8):
        return None
    return p.x, p.y, r.right, r.bottom


def janelas():
    itens = []

    @ENUM
    def listar(hwnd, _):
        pid = dono(hwnd)
        if pid and pid != os.getpid() and cliente(hwnd):
            titulo = ct.create_unicode_buffer(300)
            if u.GetWindowTextW(hwnd, titulo, len(titulo)):
                itens.append((titulo.value, Alvo(hwnd=hwnd, pid=pid)))
        return True

    u.EnumWindows(listar, 0)
    return itens


@dataclass(frozen=True)
class Alvo:
    area: tuple = None        # pixels físicos x, y, largura, altura
    hwnd: int = 0
    pid: int = 0

    def limites(self):
        if self.area:
            return self.area
        if self.hwnd and dono(self.hwnd) == self.pid:
            return cliente(self.hwnd)

    def ponto(self, x, y, limites):
        if not limites or self.limites() != limites:
            return None
        a, b, largura, altura = limites
        if not (a <= x < a + largura and b <= y < b + altura):
            return None
        h = u.GetAncestor(u.WindowFromPoint(w.POINT(x, y)), 2)
        if (self.hwnd and h != self.hwnd) or not h or dono(h) == os.getpid():
            return None
        return [(x - a) / largura, (y - b) / altura]

    def ler(self):
        limites = self.limites()
        if not limites:
            raise ValueError("Janela minimizada ou fechada. Restaure a janela e retome.")
        x, y, largura, altura = limites
        if largura * altura > 40_000_000:
            raise ValueError("Selecione uma área menor.")
        tela = u.GetDC(None)
        dc = g.CreateCompatibleDC(tela)
        dados = PTR()
        info = (w.DWORD * 11)(40, largura, -altura, (32 << 16) + 1)
        bmp = g.CreateDIBSection(dc, info, 0, ct.byref(dados), None, 0)
        antigo = g.SelectObject(dc, bmp)
        try:
            if not (tela and dc and bmp and antigo and dados.value):
                raise OSError("Memória insuficiente para a captura.")
            if self.hwnd:
                # Nunca substituir uma janela por pixels da área de trabalho.
                if self.limites() != limites or not u.PrintWindow(self.hwnd, dc, 3):
                    raise ValueError("A janela não forneceu uma imagem. Tente selecionar uma área.")
            elif not g.BitBlt(dc, 0, 0, largura, altura, tela, x, y, 0x40CC0020):
                raise ValueError("Não foi possível ler a área.")
            g.GdiFlush()
            if self.limites() != limites:
                return None
            img = QImage(ct.string_at(dados, largura * altura * 4), largura, altura,
                         QImage.Format_RGB32).copy()
            if self.hwnd:
                amostra = img.scaled(18, 12)
                if len({amostra.pixel(i, j) for i in range(18) for j in range(12)}) <= 1:
                    raise ValueError("Janela sem imagem. Confira se o conteúdo está visível.")
            return limites, img
        finally:
            if antigo:
                g.SelectObject(dc, antigo)
            if bmp:
                g.DeleteObject(bmp)
            if dc:
                g.DeleteDC(dc)
            if tela:
                u.ReleaseDC(None, tela)

    def avulsa(self):
        if self.area:
            return self.ler()
        resposta = queue.SimpleQueue()

        def capturar():
            try:
                resposta.put(self.ler())
            except Exception as erro:
                resposta.put(erro)

        threading.Thread(target=capturar, daemon=True).start()
        try:
            resultado = resposta.get(timeout=4)
        except queue.Empty:
            raise TimeoutError("A janela não respondeu. Restaure a janela ou selecione uma área.")
        if isinstance(resultado, Exception):
            raise resultado
        return resultado


class Captura:
    """Retém só o último quadro e os quadros de cliques. Dois threads, sem bloquear a barra."""
    def __init__(self, alvo, relogio):
        self.alvo, self.relogio = alvo, relogio
        self.fila = queue.SimpleQueue()
        self.ativo = False
        self.fim = threading.Event()
        self.pronto = threading.Event()
        self.ultima = None
        self.erro = ""
        self.anterior = None
        self.thread_id = None

    def iniciar(self):
        threading.Thread(target=self._quadros, daemon=True).start()
        threading.Thread(target=self._mouse, daemon=True).start()

    def _quadros(self):
        while not self.fim.is_set():
            if self.ativo or not self.pronto.is_set():
                try:
                    frame = self.alvo.ler()
                    if frame and not self.fim.is_set() and (self.ativo or not self.pronto.is_set()):
                        self.ultima = (time.monotonic(), *frame)
                except Exception as e:
                    self.erro = str(e)
                    return
            self.fim.wait(.095)

    def clique(self, x, y):
        if not self.ativo:
            return
        frame = self.ultima
        if not frame or time.monotonic() - frame[0] > .85:
            return
        foco = self.alvo.ponto(x, y, frame[1])
        if foco is None:
            return
        t = self.relogio()
        if self.anterior:
            antes, ax, ay = self.anterior
            if t - antes < .38 and abs(ax - x) < 6 and abs(ay - y) < 6:
                return
        self.anterior = (t, x, y)
        self.fila.put((t, foco, frame[2]))

    def _mouse(self):
        @CALL
        def tratar(codigo, evento, endereco):
            if codigo >= 0 and evento in (0x201, 0x204) and self.ativo:
                p = ct.cast(endereco, ct.POINTER(w.POINT)).contents
                self.clique(p.x, p.y)
            return u.CallNextHookEx(None, codigo, evento, endereco)

        msg = w.MSG()
        u.PeekMessageW(ct.byref(msg), None, 0, 0, 0)
        self.thread_id = k.GetCurrentThreadId()
        gancho = u.SetWindowsHookExW(14, tratar, k.GetModuleHandleW(None), 0)
        if not gancho:
            self.erro = "O Windows não liberou os cliques. Feche e tente de novo."
            return
        try:
            self.mouse_ok = True
            while not self.fim.is_set() and u.GetMessageW(ct.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            u.UnhookWindowsHookEx(gancho)
            self.thread_id = None

    def preparada(self):
        return self.ultima is not None and getattr(self, "mouse_ok", False)

    def ligar(self):
        self.ativo = True
        self.pronto.set()

    def fechar(self):
        self.ativo = False
        self.fim.set()
        if self.thread_id:
            u.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
