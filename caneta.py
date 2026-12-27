"""Caneta de tela: desenhar sobre qualquer janela do Windows e recortar, anotar e copiar parte da tela.

Abrir sem console:  "Caneta de tela" no Menu Iniciar (criado por instalar.ps1) ou pythonw caneta.py
Teste de desenho:   python caneta.py --autoteste <pasta>
Estado ao vivo:     python caneta.py --estado <arquivo.json>   (usado por testes/teste_real.py)

Atalhos e opções: tela de Configurações (engrenagem na barra) ou %USERPROFILE%\\.caneta-de-tela\\config.json
(CANETA_DIR troca a pasta). Letra bonita usa o reconhecedor de escrita do próprio Windows (local).
"""
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from copy import deepcopy
from ctypes import wintypes
from datetime import datetime
from itertools import combinations
from pathlib import Path
from statistics import median
from typing import NamedTuple

from PySide6.QtCore import (QEasingCurve, QEvent, QObject, QPoint, QPointF, QPropertyAnimation, QProcess, QIODevice, QSaveFile, QRect, QRectF, QSize,
                            QStandardPaths, Qt, QTimer, Signal)
from PySide6.QtGui import (QAction, QColor, QCursor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication,
                           QIcon, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap, QPolygonF, QRegion)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QScrollArea, QTabWidget,
                               QSystemTrayIcon, QToolButton, QToolTip, QVBoxLayout, QWidget)

# ---------------------------------------------------------------- Win32

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
LONG_PTR = ctypes.c_ssize_t
user32.GetWindowLongPtrW.restype = LONG_PTR
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.restype = LONG_PTR
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.SetWindowPos.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
user32.GetThreadDesktop.argtypes = [wintypes.DWORD]
user32.GetThreadDesktop.restype = wintypes.HANDLE
user32.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                             ctypes.POINTER(wintypes.DWORD)]
user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20
WS_EX_NOACTIVATE = 0x08000000
WM_HOTKEY, WM_QUIT, WM_TIMER, WM_APP = 0x0312, 0x0012, 0x0113, 0x8000
MOD_NOREPEAT = 0x4000
WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0x0, 0x11
HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10
GA_ROOT = 2

MODS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
VK = {chr(c).lower(): c for c in range(0x41, 0x5B)}
VK.update({str(d): 0x30 + d for d in range(10)})
VK.update({f"f{i}": 0x6F + i for i in range(1, 25)})
VK.update({
    "space": 0x20, "pause": 0x13, "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21,
    "pagedown": 0x22, "scrolllock": 0x91, "capslock": 0x14, "tab": 0x09, "esc": 0x1B,
    "printscreen": 0x2C, "prtsc": 0x2C,
    "lctrl": 0xA2, "rctrl": 0xA3, "lshift": 0xA0, "rshift": 0xA1, "lalt": 0xA4, "ralt": 0xA5,
    "mbutton": 0x04, "xbutton1": 0x05, "xbutton2": 0x06,
})
VK_NAME = {}
for _n, _v in VK.items():
    VK_NAME.setdefault(_v, _n)
NICE = {"ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "win": "Win", "printscreen": "PrtSc",
        "prtsc": "PrtSc", "space": "Espaço", "rctrl": "Ctrl direito", "ralt": "Alt direito", "esc": "Esc",
        "capslock": "Caps Lock", "pause": "Pause", "insert": "Insert", "home": "Home", "end": "End",
        "pageup": "Page Up", "pagedown": "Page Down", "xbutton1": "botão lateral do mouse (voltar)",
        "xbutton2": "botão lateral do mouse (avançar)"}


def split_parts(text):
    return [p.strip() for p in str(text or "").split(",") if p.strip()]


def parse_hotkey(text):
    """'ctrl+shift+1' -> (mods, vk). Devolve None se não entender."""
    mods, vk = 0, None
    for part in text.lower().replace(" ", "").split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif part in VK:
            vk = VK[part]
        else:
            return None
    return (mods, vk) if vk else None


def combo_text(mods, vk):
    return "+".join([n for n in ("ctrl", "shift", "alt", "win") if mods & MODS[n]] + [VK_NAME.get(vk, "?")])


def nice(text):
    one = lambda t: "+".join(NICE.get(p, p.upper()) for p in t.lower().replace(" ", "").split("+"))
    return " ou ".join(one(p) for p in split_parts(text))


def root_of(hwnd):
    return user32.GetAncestor(hwnd, GA_ROOT) if hwnd else 0


def title_of(hwnd):
    buf = ctypes.create_unicode_buffer(200)
    if hwnd:
        user32.GetWindowTextW(hwnd, buf, 200)
    return buf.value


def force_foreground(hwnd):
    """SetForegroundWindow, com o recurso de anexar a entrada quando o Windows nega."""
    if user32.SetForegroundWindow(hwnd):
        return True
    fg = user32.GetForegroundWindow()
    theirs = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    mine = kernel32.GetCurrentThreadId()
    if theirs and theirs != mine and user32.AttachThreadInput(mine, theirs, True):
        user32.BringWindowToTop(hwnd)
        ok = user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(mine, theirs, False)
        return bool(ok)
    return False


def topmost_no_activate(hwnd):
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


# ---------------------------------------------------------------- ações, atalhos e configuração

# chave: (nome, o que faz, tecla com a caneta ligada)
ACTIONS = {
    "alternar": ("Ligar ou desligar a caneta", "alterna entre desenhar e usar o mouse", "Esc desliga"),
    "caneta": ("Caneta", "desenho livre", "P"),
    "marca": ("Marca-texto", "traço largo e transparente", "M"),
    "borracha": ("Borracha", "apaga o traço que tocar; o botão direito também apaga", "E"),
    "laser": ("Laser", "rastro vermelho que some sozinho", "K"),
    "escrita": ("Letra bonita", "escreva à mão e grande; ao parar, vira texto em letra caprichada; "
                "errou? clique na palavra: sugestões, digitar a certa ou voltar ao traço", "H"),
    "texto": ("Texto", "clique e digite, já na letra bonita; no funil, encaixa na faixa ou na coluna à direita "
              "(Tab desce de faixa, Enter vai para número e %; Alt ao clicar escreve livre); puxe o "
              "quadradinho do canto para mudar o tamanho, arraste para mover; Esc termina", "T"),
    "linha": ("Linha", "Shift trava em 45°", "L"),
    "seta": ("Seta", "Shift trava em 45°", "A"),
    "retangulo": ("Retângulo", "Shift faz quadrado", "R"),
    "elipse": ("Elipse", "Shift faz círculo", "O"),
    "funil": ("Funil preenchido", "arraste para desenhar; depois, puxe os quadradinhos para mudar o tamanho, "
              "arraste por dentro para mover, roda do mouse muda as etapas, Delete apaga; clique num funil "
              "pronto para ajustar de novo; a setinha do botão escolhe as etapas", "U"),
    "funil_vazado": ("Funil vazado", "só o contorno; ajusta igual ao preenchido (quadradinhos, arrastar, roda)",
                     "Shift+U"),
    "desfazer": ("Desfazer", "volta o último passo", "Ctrl+Z"),
    "limpar": ("Limpar tudo", "apaga todos os desenhos", "Delete"),
    "tinta_que_some": ("Tinta que some", "cada traço some em poucos segundos", "F"),
    "quadro_branco": ("Quadro branco", "fundo branco para desenhar", "W"),
    "quadro_negro": ("Quadro negro", "fundo escuro para desenhar", "B"),
    "mostrar_tinta": ("Esconder ou mostrar a tinta", "oculta os desenhos sem apagar", ""),
    "recorte": ("Recortar a tela", "selecione, ajuste, anote e copie com Ctrl+C", ""),
    "captura": ("Capturar a tela inteira", "com os desenhos; vai direto para a área de transferência (Ctrl+V) "
                "e também fica salva em Imagens\\Caneta", ""),
    "barra": ("Recolher ou abrir a barra", "use a bolinha ou a aba no canto, à sua escolha em Opções", ""),
    "configuracoes": ("Configurações", "atalhos e opções", ""),
}
TOOL_NAMES = ("caneta", "marca", "borracha", "laser", "escrita", "texto", "linha", "seta", "retangulo",
              "elipse", "funil", "funil_vazado")
SETTINGS_ORDER = ["alternar", "caneta", "borracha", "funil", "funil_vazado", "escrita", "texto", "laser",
                  "marca", "linha", "seta", "retangulo", "elipse", "desfazer", "limpar", "quadro_branco",
                  "quadro_negro", "tinta_que_some", "mostrar_tinta", "recorte", "captura", "barra", "configuracoes"]

# Fora do AppData de propósito: o que um programa empacotado em MSIX (o Python da Microsoft Store, por
# exemplo) grava em AppData vai para uma cópia particular, que o Menu Iniciar e os outros programas não
# enxergam. A pasta do usuário não é desviada.
DEFAULT_DIR = Path.home() / ".caneta-de-tela"
APP_DIR = Path(os.environ.get("CANETA_DIR") or DEFAULT_DIR)
CONFIG_PATH = APP_DIR / "config.json"
CONFIG_VERSION = 6
DEFAULT_HOTKEYS = {
    "alternar": "ctrl+shift+1",
    "caneta": "ctrl+shift+2",
    "borracha": "ctrl+shift+3",
    "funil": "ctrl+shift+4",
    "laser": "ctrl+shift+5",
    "desfazer": "ctrl+shift+6",
    "limpar": "ctrl+shift+7",
    "quadro_branco": "ctrl+shift+8",
    "mostrar_tinta": "ctrl+shift+9",
    "barra": "ctrl+shift+0",
    "recorte": "ctrl+q",
    "captura": "printscreen, shift+printscreen",
    "funil_vazado": "", "escrita": "", "texto": "", "marca": "", "linha": "", "seta": "",
    "retangulo": "", "elipse": "", "tinta_que_some": "", "quadro_negro": "", "configuracoes": "",
}
DEFAULTS = {
    "versao": CONFIG_VERSION,
    "_leia": "Prefira a tela de Configurações (engrenagem na barra). Atalhos no formato ctrl+shift+1; "
             "dois atalhos para a mesma ação separados por vírgula; printscreen = PrtSc; vazio desliga.",
    "atalhos": dict(DEFAULT_HOTKEYS),
    "segurar_para_desenhar": "rctrl",
    "limpar_ao_voltar_ao_mouse": False,
    "moldura_no_modo_desenho": True,
    "suavizar_traco": True,
    "letra_bonita_fonte": "Ink Free",
    "letra_bonita_pausa": 1.2,
    "fonte_texto": "Ink Free",
    "tamanho_texto": None,
    "tamanho_texto_funil": None,  # {"faixa"|"num"|"pct": tamanho / altura da faixa}, o último ajustado
    "cores": ["#FF0B88", "#FEF200", "#00ADEF", "#1FD430", "#FFFFFF", "#000000"],
    "cor": "#FF0B88",
    "espessura": 4,
    "etapas_funil": 3,
    "segundos_tinta_que_some": 3.0,
    "pasta_capturas": "~/Pictures/Caneta",
    "salvar_recortes": False,
    "tela_inteira_monitores": "mouse",
    "tela_inteira_salvar": True,
    "barra_estado": "aberta",
    "barra_pos": None,
    "bolha_pos": None,
    "barra_recolhida": "bolha",
    "aba_canto": "inferior_direito",
    "aba_monitor": "",
    "barra_modo": "automatica",
    "barra_orientacao": "horizontal",
    "iniciar_com_windows": False,
    "encaixe_funil": True,
}
SNAP_DISTANCE = 60  # soltar a barra a menos disto da lateral a deixa em pé
CORNERS = {"inferior_direito": "inferior direito", "inferior_esquerdo": "inferior esquerdo",
           "superior_direito": "superior direito", "superior_esquerdo": "superior esquerdo"}
BAR_MODES = [("Automática: encostada na lateral fica em pé", "automatica"), ("Sempre deitada", "horizontal"),
             ("Sempre em pé", "vertical")]


def load_config():
    cfg = deepcopy(DEFAULTS)
    try:
        saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        saved = {}
    if not isinstance(saved, dict) or not isinstance(saved.get("versao", 1), int):
        raise ValueError("Configuração inválida")
    for key in ("espessura", "etapas_funil"):
        if key in saved:
            try:
                saved[key] = int(saved[key])
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(key) from exc
    if not isinstance(saved.get("cores", []), list) or not all(isinstance(c, str) for c in saved.get("cores", [])):
        raise ValueError("Paleta inválida")
    if saved.get("versao", 1) >= 2 and not isinstance(saved.get("atalhos", {}), dict):
        raise ValueError("Atalhos inválidos")
    ver = saved.get("versao", 1)
    hk = saved.get("atalhos") if isinstance(saved.get("atalhos"), dict) else None
    if ver < 2:
        saved.pop("atalhos", None)  # o esquema de atalhos mudou na versão 2
    elif ver < 3 and hk and hk.get("recorte") == "printscreen":
        hk["recorte"] = DEFAULT_HOTKEYS["recorte"]  # versão 3: Ctrl+Q recorta
    if 2 <= ver < 4 and hk:
        # versão 4: PrtSc volta a ser a tela inteira na área de transferência, como no Windows
        if hk.get("recorte") in ("ctrl+q, printscreen", "printscreen"):
            hk["recorte"] = DEFAULT_HOTKEYS["recorte"]
        if hk.get("captura") == "shift+printscreen":
            hk["captura"] = DEFAULT_HOTKEYS["captura"]
    if saved and ver < 6 and not saved.get("bolha_pos") and saved.get("barra_estado") == "bolha":
        # até a versão 5 a posição da bolinha era gravada como se fosse a da barra
        saved["bolha_pos"], saved["barra_pos"] = saved.get("barra_pos"), None
    if ver < 5 and saved.get("fonte_texto") == "Segoe UI":
        saved["fonte_texto"] = DEFAULTS["fonte_texto"]  # versão 5: o texto já sai na letra bonita
    for k, v in saved.items():
        if k == "atalhos" and isinstance(v, dict):
            cfg["atalhos"].update({a: t for a, t in v.items() if a in DEFAULT_HOTKEYS})
        elif k in cfg and k not in ("versao", "_leia"):
            cfg[k] = v
    if not isinstance(cfg["aba_canto"], str) or cfg["aba_canto"] not in CORNERS:
        cfg["aba_canto"] = DEFAULTS["aba_canto"]
    if cfg["pasta_capturas"] == captures_dir(DEFAULTS["pasta_capturas"]).as_posix():
        cfg["pasta_capturas"] = DEFAULTS["pasta_capturas"]  # a 1.0.0 gravava o caminho inteiro
    return cfg


def captures_dir(folder):
    """A pasta das capturas. "~/Pictures" é a Imagens que o Windows informa agora: com o backup do OneDrive
    ligado, ela não é %USERPROFILE%\\Pictures."""
    pictures = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
    if pictures and re.match(r"~[\\/]Pictures([\\/]|$)", folder):
        return Path(pictures + folder[len("~/Pictures"):])
    return Path(os.path.expanduser(folder))


def save_config(cfg):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CONFIG_PATH)


def open_preferences():
    """Preserva o original se o JSON falhar e evita salvar depois de uma falha de leitura."""
    warning = ""
    cfg = None
    try:
        try:
            cfg = load_config()
        except ValueError:
            backup = CONFIG_PATH.with_name(datetime.now().strftime("config-invalida-%Y%m%d-%H%M%S-%f.json"))
            CONFIG_PATH.rename(backup)
            cfg = deepcopy(DEFAULTS)
            warning = f"Preferências inválidas. Original preservado em {backup}."
        save_config(cfg)
        return cfg, warning, True
    except OSError:
        warning += " Preferências indisponíveis. Mudanças valem só nesta sessão."
        return cfg or deepcopy(DEFAULTS), warning.strip(), False


# Python próprio da Caneta, criado por instalar.ps1: mexer nos pacotes do Python do sistema não quebra a
# Caneta, e a Caneta não mexe nos pacotes de ninguém.
RUNTIME_PYTHONW = DEFAULT_DIR / "runtime" / "Scripts" / "pythonw.exe"


def make_shortcut(lnk, icon):
    """Atalho .lnk para abrir a Caneta sem console."""
    pythonw = RUNTIME_PYTHONW if RUNTIME_PYTHONW.exists() else Path(sys.executable).with_name("pythonw.exe")
    script = Path(__file__).resolve()
    q = lambda s: str(s).replace("'", "''")
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(lnk)}');"
          f"$s.TargetPath='{q(pythonw)}';$s.Arguments='\"{q(script)}\"';"
          f"$s.WorkingDirectory='{q(script.parent)}';$s.IconLocation='{q(icon)}';"
          f"$s.Description='Caneta de tela';$s.Save()")
    lnk.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                   creationflags=0x08000000, timeout=30, check=False)
    return lnk.exists()


START_MENU = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs"
STARTUP_LNK = START_MENU / "Startup" / "Caneta de tela.lnk"
MENU_LNK = START_MENU / "Caneta de tela.lnk"


# ---------------------------------------------------------------- atalhos globais

class Bridge(QObject):
    hotkey = Signal(str)
    raw = Signal(str)  # combinação apertada enquanto a tela de configurações grava um atalho


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


HOOKPROC = ctypes.WINFUNCTYPE(LONG_PTR, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LONG_PTR
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
WH_KEYBOARD_LL = 13
VK_SNAPSHOT = 0x2C
# teclas que o próprio Windows toma antes do RegisterHotKey (o PrtSc abre a Ferramenta de Captura
# do Windows 11); para estas a Caneta usa um gancho de teclado
HOOKED_VKS = {VK_SNAPSHOT}


class HotkeyThread(threading.Thread):
    """RegisterHotKey precisa de uma fila de mensagens própria; esta thread a mantém.
    Atalho ocupado por outro programa é tentado de novo a cada 5 s, porque ele pode ser fechado depois.
    Com paused=True, cada atalho apertado é só informado (raw) para a tela de configurações."""

    def __init__(self, bindings, bridge):
        super().__init__(daemon=True)
        self.bindings = bindings
        self.bridge = bridge
        self.ready = threading.Event()
        self.ids, self.active, self.invalid, self.failed = {}, set(), [], []
        self.hooked, self.hook, self.swallowed = {}, None, set()
        self.raw_queue = deque()
        self.paused = False
        self._proc = HOOKPROC(self._on_key)
        self.tid = 0

    def try_register(self):
        for i, (name, text, mods, vk) in self.ids.items():
            if i not in self.active and user32.RegisterHotKey(None, i, mods | MOD_NOREPEAT, vk):
                self.active.add(i)
        self.failed = [f"{n} ({nice(t)})" for i, (n, t, _, _) in self.ids.items() if i not in self.active]
        if self.hooked and not self.hook:
            self.failed += [f"{n} ({nice(t)})" for n, t, _, _ in self.hooked.values()]
        self.failed += self.invalid

    @staticmethod
    def _mods_now():
        down = lambda vk: bool(user32.GetAsyncKeyState(vk) & 0x8000)
        return ((MODS["ctrl"] if down(0x11) else 0) | (MODS["shift"] if down(0x10) else 0)
                | (MODS["alt"] if down(0x12) else 0) | (MODS["win"] if down(0x5B) or down(0x5C) else 0))

    def _on_key(self, code, wparam, lparam):
        if code >= 0:
            kb = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if kb.vkCode in HOOKED_VKS:
                up = wparam in (0x101, 0x105)
                if up and kb.vkCode in self.swallowed:
                    self.swallowed.discard(kb.vkCode)
                    return 1
                mods = self._mods_now()
                if self.paused:
                    if not up:
                        self.swallowed.add(kb.vkCode)
                        self.raw_queue.append(combo_text(mods, kb.vkCode))
                        user32.PostThreadMessageW(self.tid, WM_APP + 2, 0, 0)
                    return 1
                for i, (_, _, m, vk) in self.hooked.items():
                    if vk == kb.vkCode and m == mods:
                        if not up:
                            self.swallowed.add(vk)
                        user32.PostThreadMessageW(self.tid, WM_APP + 1, i, 0)
                        return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def run(self):
        self.tid = kernel32.GetCurrentThreadId()
        n = 0
        for name, text in self.bindings.items():
            for part in split_parts(text):
                n += 1
                parsed = parse_hotkey(part)
                if not parsed:
                    self.invalid.append(f"{name} ({part}: não entendi)")
                elif parsed[1] in HOOKED_VKS:
                    self.hooked[n] = (name, part, parsed[0], parsed[1])
                else:
                    self.ids[n] = (name, part, parsed[0], parsed[1])
        self.hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, kernel32.GetModuleHandleW(None), 0)
        self.try_register()
        self.ready.set()
        user32.SetTimer(None, 0, 5000, None)
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            entry = None
            if msg.message == WM_HOTKEY and msg.wParam in self.active:
                entry = self.ids[msg.wParam]
            elif msg.message == WM_APP + 1 and msg.wParam in self.hooked:
                entry = self.hooked[msg.wParam]
            elif msg.message == WM_APP + 2:
                while self.raw_queue:
                    self.bridge.raw.emit(self.raw_queue.popleft())
            elif msg.message == WM_TIMER and len(self.active) < len(self.ids):
                self.try_register()
            if entry:
                if self.paused:
                    self.bridge.raw.emit(entry[1])
                else:
                    self.bridge.hotkey.emit(entry[0])
        for i in self.active:
            user32.UnregisterHotKey(None, i)
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)

    def stop(self):
        if self.tid:
            user32.PostThreadMessageW(self.tid, WM_QUIT, 0, 0)
            self.join(2)


# ---------------------------------------------------------------- traços

FREEHAND = ("caneta", "marca", "escrita")
FUNNELS = ("funil", "funil_vazado")
SHAPES = ("linha", "seta", "retangulo", "elipse") + FUNNELS
FADE_TAIL = 0.8  # segundos de esmaecimento no fim da tinta que some
LASER_LIFE = 0.7
FUNNEL_NECK = 0.22  # largura da boca de baixo do funil, em fração da de cima
LAZY_RADIUS = 4.0  # estabilizador do traço: a ponta segue o mouse com esta folga, em pixels
# na letra bonita a folga é menor: em 30 palavras e 6 condições de escrita, 2 px acertou 151 de 180 de
# primeira contra 140 com 4 px; na cursiva pequena, 20 de 30 contra 11
LAZY_RADIUS_WRITING = 2.0
TEXT_GRAB = 9  # raio, em pixels, para pegar a alça de tamanho do texto
SHAPE_GRAB = 8  # raio, em pixels, para pegar uma alça do funil selecionado
# fonte -> (fonte substituta, escala, símbolos que trocam)
GLYPH_FALLBACK = {"Ink Free": ("Segoe Script", 0.86, set("%@"))}
SEED_WORDS = """funil lead leads venda vendas cliente clientes campanha campanhas anúncio anúncios tráfego
conversão conversões orçamento verba meta metas resultado resultados proposta contrato reunião agenda prazo
semana mês topo meio fundo público oferta valor retorno investimento custo lucro faturamento site página
formulário contato agendamento consulta paciente pacientes WhatsApp Instagram Google Facebook YouTube vídeo
criativo criativos texto título palavra palavras busca pesquisa clique cliques acesso acessos lista ação ações
plano estratégia marca posicionamento mensagem atendimento equipe relatório dados número números teste
objetivo etapa etapas próximo passo hoje amanhã semana sim não ok""".split()


class MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def private_test_desktop():
    """Só um perfil isolado, ligado de propósito à área de trabalho de teste, ganha instância própria."""
    name = os.environ.get("CANETA_DESKTOP_TESTE", "")
    if not os.environ.get("CANETA_DIR") or not name.startswith("CanetaTeste") or not name.isalnum():
        return ""
    if APP_DIR.resolve() == DEFAULT_DIR.resolve():
        return ""
    handle = user32.GetThreadDesktop(kernel32.GetCurrentThreadId())
    buf, needed = ctypes.create_unicode_buffer(256), wintypes.DWORD()
    ok = user32.GetUserObjectInformationW(handle, 2, buf, ctypes.sizeof(buf), ctypes.byref(needed))
    return name if ok and buf.value == name else ""


class TextState(NamedTuple):
    text: str
    pos: QPointF
    px: float
    color: QColor
    anchor: tuple | None
    funnel: "Item | None"
    sizes: dict | None


class Item:
    __slots__ = ("tool", "color", "width", "pts", "shift", "expire", "stages", "text", "family", "px",
                 "alts", "anchor", "slot_px", "_path", "_prefix")

    def __init__(self, tool, color, width, p, expire=None, stages=3, text="", family="Segoe UI", px=26.0):
        self.tool, self.color, self.width = tool, QColor(color), width
        self.pts, self.shift, self.expire, self.stages, self._path = [QPointF(p)], False, expire, stages, None
        self.text, self.family, self.px, self.alts = text, family, px, []
        self._prefix = None  # parte da curva livre já definida pelos pontos anteriores
        self.anchor = None  # [funil, faixa, "faixa"|"num"|"pct", tamanho automático] quando encaixado
        self.slot_px = {}  # no funil: tamanho dos textos encaixados por tipo, em fração da altura da faixa

    def add(self, p):
        if self.tool in FREEHAND:
            last = self.pts[-1]
            if abs(p.x() - last.x()) + abs(p.y() - last.y()) < 1.0:
                return
            if len(self.pts) == 1:
                self._prefix = QPainterPath(last)
            elif self._prefix is not None:
                self._prefix.quadTo(last, (last + p) * 0.5)
            self.pts.append(QPointF(p))
        elif len(self.pts) == 1:
            self.pts.append(QPointF(p))
        else:
            self.pts[-1] = QPointF(p)
        self._path = None

    def smooth(self, rounds=2):
        """Chaikin: arredonda os cantos do traço feito no mouse."""
        pts = self.pts
        for _ in range(rounds):
            if len(pts) < 3:
                break
            new = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                new.append(a * 0.75 + b * 0.25)
                new.append(a * 0.25 + b * 0.75)
            new.append(pts[-1])
            pts = new
        self.pts, self._path, self._prefix = pts, None, None

    def end(self):
        a, b = self.pts[0], self.pts[-1]
        if not self.shift or self.tool in FUNNELS:
            return b
        dx, dy = b.x() - a.x(), b.y() - a.y()
        if self.tool in ("linha", "seta"):
            step = math.pi / 4
            ang = round(math.atan2(dy, dx) / step) * step
            r = math.hypot(dx, dy)
            return QPointF(a.x() + r * math.cos(ang), a.y() + r * math.sin(ang))
        d = max(abs(dx), abs(dy))
        return QPointF(a.x() + math.copysign(d, dx), a.y() + math.copysign(d, dy))

    def pen_width(self):
        return self.width * 4 if self.tool == "marca" else self.width

    def pen(self, alpha=1.0):
        c = QColor(self.color)
        c.setAlphaF((0.42 if self.tool == "marca" else c.alphaF()) * alpha)
        return QPen(c, self.pen_width(), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

    def font(self):
        f = QFont(self.family)
        f.setPixelSize(max(6, int(round(self.px))))
        return f

    def runs(self, line):
        """Trechos da linha com a fonte de cada um: na Ink Free, % e @ saem feios (parecem "o/o"),
        então esses símbolos usam a Segoe Script, um pouco menor."""
        main = self.font()
        fb = GLYPH_FALLBACK.get(self.family, ("Segoe Script", 0.86, set()))
        fm = QFontMetricsF(main)
        bad = {ch for ch in set(line) if ch in fb[2] or (not ch.isspace() and not fm.inFont(ch))}
        if not bad:  # caractere que a fonte não tem também cai na substituta, sem misturar ao acaso
            return [(line, main)]
        alt = QFont(fb[0])
        alt.setPixelSize(max(6, int(round(self.px * fb[1]))))
        out = []
        for ch in line:
            f = alt if ch in bad else main
            if out and out[-1][1] is f:
                out[-1] = (out[-1][0] + ch, f)
            else:
                out.append((ch, f))
        return out

    def line_width(self, line):
        return sum(QFontMetricsF(f).horizontalAdvance(s) for s, f in self.runs(line))

    def text_state(self, funnel=None):
        """A posição e o tamanho dos rótulos são calculados. A proporção pertence ao funil."""
        if self.anchor is not None:
            self.place_anchor()
            funnel = self.anchor[0]
        return TextState(self.text, QPointF(self.pts[0]), self.px, QColor(self.color),
                         tuple(self.anchor) if self.anchor else None, funnel, dict(funnel.slot_px) if funnel else None)

    def restore_text(self, state):
        self.text, pos, self.px, color, anchor, funnel, sizes = state
        self.pts[0], self.color = QPointF(pos), QColor(color)
        self.anchor = list(anchor) if anchor else None
        if funnel is not None:
            funnel.slot_px = dict(sizes)
        self._path = None

    def hidden_label(self):
        # Conservar a faixa removida permite recuperar o texto ao voltar a aumentar o funil.
        return self.anchor is not None and self.anchor[1] >= self.anchor[0].stages

    def place_anchor(self):
        """Texto encaixado no funil: posição e tamanho vêm da faixa. O tamanho é o mesmo para todos os
        textos do mesmo tipo no funil: o último ajustado na alça ou na roda, senão o padrão."""
        f, band, kind, auto = self.anchor
        r = funnel_slot_rect(f, band, kind)
        if r is None:
            return
        lines = self.text.split("\n")
        if auto:
            ratio = f.slot_px.get(kind)
            self.px = (max(10.0, min(400.0, r.height() * ratio)) if ratio else
                       max(12.0, min(160.0, r.height() * {"faixa": 0.42, "num": 0.5, "pct": 0.36}[kind])))
        w = max([self.line_width(line) for line in lines] + [1.0])
        if auto and kind == "faixa" and w > r.width() * 0.9:
            self.px = max(10.0, self.px * r.width() * 0.9 / w)
            w = max([self.line_width(line) for line in lines] + [1.0])
        h = QFontMetricsF(self.font()).lineSpacing() * len(lines)
        x = r.center().x() - w / 2 if kind == "faixa" else r.left()
        self.pts[0] = QPointF(x, r.center().y() - h / 2)

    def text_rect(self):
        if self.anchor is not None:
            self.place_anchor()
        fm = QFontMetricsF(self.font())
        lines = self.text.split("\n")
        w = max([self.line_width(line) for line in lines] + [fm.averageCharWidth()])
        return QRectF(self.pts[0].x(), self.pts[0].y(), w, fm.lineSpacing() * len(lines))

    def funnel_bands(self):
        """Faixas do funil, de cima para baixo, cada uma um trapézio."""
        r = QRectF(self.pts[0], self.end()).normalized()
        cx, top, h, half = r.center().x(), r.top(), max(r.height(), 1.0), r.width() / 2
        hw = lambda y: half * (1 - (1 - FUNNEL_NECK) * (y - top) / h)
        bands = []
        for i in range(self.stages):
            y0, y1 = top + h * i / self.stages, top + h * (i + 1) / self.stages
            bands.append(QPolygonF([QPointF(cx - hw(y0), y0), QPointF(cx + hw(y0), y0),
                                    QPointF(cx + hw(y1), y1), QPointF(cx - hw(y1), y1)]))
        return bands

    def path(self):
        if self._path is not None and self.anchor is None:
            return self._path
        if self.anchor is not None:
            self.place_anchor()  # acompanha o funil quando ele muda de tamanho ou de lugar
        pts = self.pts
        if self.tool in FREEHAND:
            path = QPainterPath(self._prefix) if self._prefix is not None else QPainterPath(pts[0])
            if len(pts) == 1:
                path.lineTo(pts[0] + QPointF(0.01, 0))
            else:
                if self._prefix is None:
                    for i in range(1, len(pts) - 1):
                        path.quadTo(pts[i], (pts[i] + pts[i + 1]) * 0.5)
                path.lineTo(pts[-1])
        elif self.tool == "texto":
            path = QPainterPath()
            font, fm = self.font(), QFontMetricsF(self.font())
            for i, line in enumerate(self.text.split("\n")):
                x, base = pts[0].x(), pts[0].y() + fm.ascent() + i * fm.lineSpacing()
                for chunk, f in self.runs(line):
                    path.addText(QPointF(x, base), f, chunk)
                    x += QFontMetricsF(f).horizontalAdvance(chunk)
        else:
            a, b = pts[0], self.end()
            path = QPainterPath(a)
            if self.tool in ("linha", "seta"):
                path.lineTo(b)
            elif self.tool == "retangulo":
                path = QPainterPath()
                path.addRect(QRectF(a, b).normalized())
            elif self.tool == "elipse":
                path = QPainterPath()
                path.addEllipse(QRectF(a, b).normalized())
            elif self.tool in FUNNELS:
                path = QPainterPath()
                for band in self.funnel_bands():
                    path.addPolygon(band)
                    path.closeSubpath()
        self._path = path
        return path

    def arrow_head(self):
        a, b = self.pts[0], self.end()
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        size = max(14.0, self.width * 4.5)
        left = QPointF(b.x() - size * math.cos(ang - 0.42), b.y() - size * math.sin(ang - 0.42))
        right = QPointF(b.x() - size * math.cos(ang + 0.42), b.y() - size * math.sin(ang + 0.42))
        return QPolygonF([b, left, right])

    def paint(self, p, alpha=1.0):
        if self.hidden_label():
            return
        pen = self.pen(alpha)
        if self.tool == "texto":
            c = QColor(self.color)
            c.setAlphaF(c.alphaF() * alpha)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawPath(self.path())
            return
        if self.tool == "funil" and len(self.pts) > 1:
            p.setPen(Qt.NoPen)
            for i, band in enumerate(self.funnel_bands()):
                fill = QColor(self.color)
                fill.setAlphaF(min(0.55, 0.12 + 0.08 * i) * alpha)
                p.setBrush(fill)
                p.drawPolygon(band)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(self.path())
        if self.tool == "seta" and len(self.pts) > 1:
            p.setBrush(pen.color())
            p.setPen(QPen(pen.color(), 1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolygon(self.arrow_head())

    def hit(self, pt, radius):
        if self.tool == "texto":
            return not self.hidden_label() and self.text_rect().adjusted(-radius, -radius, radius, radius).contains(pt)
        stroker = QPainterPathStroker()
        stroker.setWidth(self.pen_width() + 2 * radius)
        return stroker.createStroke(self.path()).contains(pt)

    def bounds(self):
        if self.tool == "texto":
            return self.text_rect().adjusted(-30, -30, 60, 30)
        m = self.pen_width() + max(20.0, self.width * 5)
        return self.path().controlPointRect().adjusted(-m, -m, m, m)


def funnel_slot_rect(f, band, kind):
    """Lugar de um texto encaixado no funil f: dentro da faixa, ou nas colunas à direita (número e %)."""
    if len(f.pts) < 2:
        return None
    if not 0 <= band < f.stages:
        return None
    r = QRectF(f.pts[0], f.end()).normalized()
    br = f.funnel_bands()[band].boundingRect()
    y0, y1 = br.top(), br.bottom()
    if kind == "faixa":
        mid = (y0 + y1) / 2
        half = r.width() / 2 * (1 - (1 - FUNNEL_NECK) * (mid - r.top()) / max(r.height(), 1.0))
        return QRectF(r.center().x() - half, y0, 2 * half, y1 - y0)
    gap = max(110.0, r.width() * 0.32)
    x1 = r.right() + 16
    return QRectF(x1 if kind == "num" else x1 + gap, y0, gap, y1 - y0)


class WordBox(NamedTuple):
    """Uma palavra da linha. As medidas da tinta são frações do tamanho da letra."""
    rect: QRectF  # o traço à mão ou, na palavra já convertida, a tinta que está na tela
    px: float | None  # tamanho que o traço pede; None quando é só um sinal, como "-" ou ","
    tall: float
    drop: float  # quanto a tinta desce da linha de base
    wide: float
    item: Item | None = None  # palavra já convertida: entra na conta da linha, mas não sai do lugar

    def base(self, px):
        """Linha de base do traço. Perna de "g" e de "p" varia de mão para mão: nelas vale o meio da tinta."""
        if self.item is not None:
            return self.item.pts[0].y() + QFontMetricsF(self.item.font()).ascent()
        if self.drop < 0.1:
            return self.rect.bottom() - self.drop * px
        return self.rect.center().y() + (self.tall / 2 - self.drop) * px

    def continues(self, line):
        """Mesma linha: perto da palavra anterior, quase na altura dela e com letra de tamanho parecido."""
        last = next((b for b in reversed(line) if b.px), line[-1])
        size = max(self.px or 0, last.px or 0) or max(self.rect.height(), last.rect.height())
        if self.rect.left() - line[-1].rect.right() > 3 * size:
            return False
        if self.px and last.px:
            return abs(self.base(self.px) - last.base(last.px)) <= size / 2 and 1 / 1.7 <= self.px / last.px <= 1.7
        word, mark = (last, self) if last.px else (self, last)  # sinal solto não tem linha de base
        return abs(mark.rect.center().y() - word.rect.center().y()) <= size / 2


def text_items_for_words(words, color, family, near=(), right=math.inf):
    """Texto em letra caprichada no lugar das palavras escritas à mão, na ordem de words: (texto, traço).

    A altura do traço sozinha engana: com a mesma letra, "casa" sai baixa e "projeto" sai alta. Por isso o
    tamanho vem da tinta que a palavra tem na fonte. A linha inteira fica com um tamanho só e na mesma linha
    de base, inclusive com as palavras que já estavam convertidas ali (near), e não passa da borda (right)."""
    def ink(text):
        probe = Item("texto", color, 2, QPointF(0, 0), text=text, family=family, px=100.0)
        r = probe.path().boundingRect()
        return r.height() / 100, (r.bottom() - QFontMetricsF(probe.font()).ascent()) / 100, probe.line_width(text) / 100

    full = ink("lp")[0]  # letra que sobe e letra que desce: a altura inteira da fonte
    new = []
    for text, rect in words:
        tall, drop, wide = ink(text)
        px = max(14.0, min(220.0, rect.height() * 0.9 * full / tall)) if tall > full * 0.3 else None
        new.append(WordBox(rect, px, tall, drop, wide))
    done = [WordBox(it.path().boundingRect(), it.px, 0.0, 0.0, 0.0, it) for it in near]

    lines = []
    for box in sorted(new + done, key=lambda b: b.rect.left()):
        options = [line for line in lines if box.continues(line)]
        if options:
            min(options, key=lambda line: abs(line[-1].rect.center().y() - box.rect.center().y())).append(box)
        else:
            lines.append([box])

    placed = {}
    for line in lines:
        fresh = [b for b in line if b.item is None]
        if not fresh:
            continue
        old = [b for b in line if b.item is not None]
        sized = [b for b in line if b.px]
        px = median([b.px for b in old or sized]) if sized else max(14.0, min(220.0, fresh[0].rect.height() * 0.9))

        def lefts():
            """Cada palavra começa onde foi escrita, ou logo depois da anterior quando ela invade o lugar."""
            out, end = [], None
            for b in line:
                out.append(b.rect.left() if end is None else max(b.rect.left(), end + 0.2 * px))
                end = b.rect.right() if b.item is not None else out[-1] + b.wide * px
            return out, end

        first, last = fresh[0].rect.left(), max(b.rect.right() for b in line)
        limit = max(last, min(first + 1.35 * (last - first), right))
        while px > 14 and lefts()[1] > limit:
            px = max(14.0, px * 0.95)

        marks = [(b.rect.center().x(), b.base(px)) for b in sized]
        slope = median([(y2 - y1) / (x2 - x1) for (x1, y1), (x2, y2) in combinations(marks, 2) if x2 - x1 > 1] or [0.0])
        if marks and abs(slope) * (marks[-1][0] - marks[0][0]) < 0.3 * px:
            slope = 0.0  # quase reta fica reta; linha inclinada de propósito continua inclinada
        kept = [(b.rect.center().x(), b.base(px)) for b in old] if not slope else []
        level = median([y - slope * x for x, y in kept or marks] or [0.0])
        for b, x in zip(line, lefts()[0]):
            if b.item is None:
                placed[id(b)] = px, x, level + slope * b.rect.center().x() if marks else None

    out = []
    for (text, rect), b in zip(words, new):
        px, x, base = placed[id(b)]
        it = Item("texto", color, 2, rect.topLeft(), text=text, family=family, px=px)
        fm = QFontMetricsF(it.font())
        it.pts[0] = QPointF(x, rect.center().y() - fm.lineSpacing() / 2 if base is None else base - fm.ascent())
        out.append(it)
    return out


class Vocab:
    """Palavras preferidas da letra bonita. Entre as sugestões do Windows, uma palavra daqui ganha da
    primeira. Toda correção feita na tela entra na lista (palavras.txt, uma por linha, editável)."""

    def __init__(self, path):
        self.path = path
        self.words = {w.lower() for w in SEED_WORDS}
        self.learned = []
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                w = line.strip()
                if w and not w.startswith("#"):
                    self.learned.append(w)
                    self.words.add(w.lower())
        except OSError:
            pass

    def pick(self, cands):
        """A primeira sugestão que já foi usada; senão a primeira do vocabulário; senão a do Windows."""
        learned = {w.lower() for w in self.learned}
        for pool in (learned, self.words):
            for c in cands[:6]:
                if c.lower() in pool:
                    return c
        return cands[0]

    def learn(self, word):
        word = word.strip()
        if not word or word.lower() in {w.lower() for w in self.learned}:
            return
        self.learned.append(word)
        self.words.add(word.lower())
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if not self.path.exists():
                self.path.write_text("# Palavras da letra bonita: as que estiverem aqui ganham das outras "
                                     "sugestões. Uma por linha.\n", encoding="utf-8")
            with self.path.open("a", encoding="utf-8") as f:
                f.write(word + "\n")
        except OSError:
            pass


class Recognizer(QObject):
    """Uma requisição por vez ao reconhecedor local. Leitura, morte e prazo chegam pelo loop Qt."""

    def __init__(self):
        super().__init__()
        self.proc = None
        self.pending = deque()
        self.active = None
        self.sent = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(6000)
        self.timer.timeout.connect(self.fail)

    def start(self):
        if self.proc is not None:
            return
        exe = Path(sys.executable)
        if exe.name.lower() == "pythonw.exe":
            exe = exe.with_name("python.exe")
        proc = self.proc = QProcess(self)
        proc.setProgram(str(exe))
        proc.setArguments([str(Path(__file__).with_name("reconhecedor.py"))])
        proc.setStandardErrorFile(QProcess.nullDevice())
        proc.started.connect(lambda: self.send(proc))
        proc.readyReadStandardOutput.connect(lambda: self.read(proc))
        proc.finished.connect(lambda *_: self.lost(proc))
        proc.errorOccurred.connect(lambda _: self.lost(proc))
        proc.start()

    def submit(self, strokes, valid, done):
        self.pending.append((strokes, valid, done))
        self.advance()

    def advance(self):
        if self.active is not None:
            return
        while self.pending:
            request = self.pending.popleft()
            if request[1]():
                self.active, self.sent = request, False
                self.timer.start()
                self.start()
                self.send(self.proc)
                return

    def send(self, proc):
        if proc is not self.proc or self.active is None or self.sent or proc.state() != QProcess.Running:
            return
        self.sent = True
        payload = json.dumps({"tracos": self.active[0]}, separators=(",", ":")).encode() + b"\n"
        if proc.write(payload) != len(payload):
            self.fail()

    def read(self, proc):
        while proc is self.proc and proc.canReadLine():
            try:
                reply = json.loads(bytes(proc.readLine()))
                if not isinstance(reply, dict):
                    raise ValueError("resposta inválida do reconhecedor")
                if reply.get("pronto"):
                    continue
                words = [(w, QRectF(*rect), alts) for w, rect, alts in reply["palavras"]]
            except (KeyError, TypeError, ValueError):
                words = None
            self.complete(words)

    def complete(self, words):
        self.timer.stop()
        active, self.active = self.active, None
        if active is not None and active[1]():
            active[2](words)
        self.advance()

    def retire(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        if proc.state() == QProcess.NotRunning:
            proc.deleteLater()
        else:
            proc.finished.connect(proc.deleteLater)
            proc.kill()

    def lost(self, proc):
        if proc is self.proc:
            self.fail()

    def fail(self):
        self.retire()
        self.complete(None)

    def discard_obsolete(self):
        self.pending = deque(job for job in self.pending if job[1]())
        if self.active is not None and not self.active[1]():
            self.fail()

    def stop(self):
        self.timer.stop()
        self.pending.clear()
        self.active = None
        self.retire()


class History:
    """Desfazer e refazer. Cada ação guarda a superfície (tela ou recorte) que mudou."""

    def __init__(self):
        self.done, self.undone = [], []

    def push(self, act):
        self.done.append(act)
        self.undone.clear()

    @staticmethod
    def _revert(act):
        kind = act[0]
        if kind == "add":
            if act[2] in act[1].items:
                act[1].items.remove(act[2])
        elif kind == "text":
            act[2].restore_text(act[3])
        elif kind == "del":
            for surf, i, it in reversed(act[1]):
                surf.items.insert(min(i, len(surf.items)), it)
        elif kind == "clear":
            for surf, items in act[1]:
                surf.items[:0] = items
        elif kind == "replace":
            surf, olds, news = act[1], act[2], act[3]
            surf.items = [it for it in surf.items if it not in news] + olds
        elif kind == "geom":  # tamanho, posição ou etapas de um funil já desenhado
            it = act[2]
            it.pts, it.stages, it._path = [QPointF(p) for p in act[3]], act[5], None

    @staticmethod
    def _apply(act):
        kind = act[0]
        if kind == "add":
            act[1].items.append(act[2])
        elif kind == "text":
            act[2].restore_text(act[4])
        elif kind == "del":
            for surf, _, it in act[1]:
                if it in surf.items:
                    surf.items.remove(it)
        elif kind == "clear":
            for surf, items in act[1]:
                surf.items = [it for it in surf.items if it not in items]
        elif kind == "replace":
            surf, olds, news = act[1], act[2], act[3]
            surf.items = [it for it in surf.items if it not in olds] + news
        elif kind == "geom":
            it = act[2]
            it.pts, it.stages, it._path = [QPointF(p) for p in act[4]], act[6], None

    def undo(self):
        if not self.done:
            return False
        act = self.done.pop()
        self._revert(act)
        self.undone.append(act)
        return True

    def redo(self):
        if not self.undone:
            return False
        act = self.undone.pop()
        self._apply(act)
        self.done.append(act)
        return True


# ---------------------------------------------------------------- ícones

def make_icon_pixmap(kind, size=48, badge=None):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.scale(size / 48, size / 48)
    fg = QColor("#EDEDED")

    def pen(w, c=fg):
        return QPen(c, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

    def funnel(fill):
        p.setBrush(QColor(0, 173, 239, 90) if fill else Qt.NoBrush)
        p.setPen(pen(2.6))
        p.drawPolygon(QPolygonF([QPointF(7, 9), QPointF(41, 9), QPointF(30, 39), QPointF(18, 39)]))
        p.drawLine(QPointF(10.7, 19), QPointF(37.3, 19))
        p.drawLine(QPointF(14.3, 29), QPointF(33.7, 29))

    if kind in ("app", "app_on"):
        p.setBrush(QColor("#111"))
        p.setPen(pen(4, QColor("#FF0B88" if kind == "app_on" else "#00ADEF")))
        p.drawEllipse(QRectF(3, 3, 42, 42))
        p.setBrush(QColor("#FFF"))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(24, 10), QPointF(34, 25), QPointF(28, 37), QPointF(20, 37), QPointF(14, 25)]))
        p.setBrush(QColor("#111"))
        p.drawEllipse(QPointF(24, 26), 3.2, 3.2)
        p.setPen(pen(2, QColor("#111")))
        p.drawLine(QPointF(24, 12), QPointF(24, 24))
    elif kind == "mouse":
        p.setBrush(fg)
        p.setPen(pen(1.5, QColor("#222")))
        p.drawPolygon(QPolygonF([QPointF(15, 7), QPointF(15, 37), QPointF(22, 30), QPointF(27, 41),
                                 QPointF(32, 39), QPointF(27, 28), QPointF(37, 28)]))
    elif kind == "ajustar":
        dash = QPen(fg, 2.4, Qt.DashLine, Qt.FlatCap)
        dash.setDashPattern([2.2, 1.6])
        p.setPen(dash)
        p.drawRect(QRectF(10, 10, 28, 28))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#00ADEF"))
        for x, y in ((10, 10), (38, 10), (10, 38), (38, 38)):
            p.drawRect(QRectF(x - 3.5, y - 3.5, 7, 7))
    elif kind in ("caneta", "marca", "borracha"):
        p.translate(24, 24)
        p.rotate(45)
        if kind == "marca":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(254, 242, 0, 230))
            p.drawRect(QRectF(-6, -18, 12, 24))
            p.drawPolygon(QPolygonF([QPointF(-6, 6), QPointF(6, 6), QPointF(3, 16), QPointF(-3, 16)]))
        elif kind == "caneta":
            p.setPen(Qt.NoPen)
            p.setBrush(fg)
            p.drawRect(QRectF(-4.5, -18, 9, 25))
            p.drawPolygon(QPolygonF([QPointF(-4.5, 9), QPointF(4.5, 9), QPointF(0, 18)]))
        else:
            p.setPen(pen(2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(-7, -16, 14, 30), 3, 3)
            p.setBrush(QColor("#FF6B9A"))
            p.drawRoundedRect(QRectF(-7, 2, 14, 12), 3, 3)
    elif kind == "texto":
        p.setPen(fg)
        p.setFont(QFont("Segoe UI", 22, QFont.Bold))
        p.drawText(QRectF(0, 0, 48, 48), Qt.AlignCenter, "T")
    elif kind == "escrita":
        p.setPen(fg)
        p.setFont(QFont("Segoe Script", 17, QFont.Bold))
        p.drawText(QRectF(-2, 2, 44, 44), Qt.AlignCenter, "Aa")
        p.setPen(pen(2.2, QColor("#FEF200")))
        p.drawLine(QPointF(40, 6), QPointF(40, 16))
        p.drawLine(QPointF(35, 11), QPointF(45, 11))
    elif kind == "linha":
        p.setPen(pen(3.5))
        p.drawLine(QPointF(10, 38), QPointF(38, 10))
    elif kind == "seta":
        p.setPen(pen(3.5))
        p.drawLine(QPointF(10, 38), QPointF(34, 14))
        p.setBrush(fg)
        p.drawPolygon(QPolygonF([QPointF(39, 9), QPointF(25, 13), QPointF(35, 23)]))
    elif kind == "retangulo":
        p.setPen(pen(3.5))
        p.drawRoundedRect(QRectF(9, 13, 30, 22), 2, 2)
    elif kind == "elipse":
        p.setPen(pen(3.5))
        p.drawEllipse(QRectF(8, 12, 32, 24))
    elif kind == "passo":
        p.setPen(pen(3))
        p.drawEllipse(QRectF(7, 7, 34, 34))
        p.setFont(QFont("Segoe UI", 16, QFont.Bold))
        p.drawText(QRectF(0, -1, 48, 48), Qt.AlignCenter, "1")
    elif kind == "tarja":
        p.setPen(pen(2.5))
        p.drawRoundedRect(QRectF(6, 12, 36, 24), 3, 3)
        p.fillRect(QRectF(11, 19, 26, 10), fg)
    elif kind == "funil":
        funnel(True)
    elif kind == "funil_vazado":
        funnel(False)
    elif kind == "laser":
        for r, a in ((15, 40), (10, 80), (6, 255)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 50, 50, a))
            p.drawEllipse(QPointF(24, 24), r, r)
    elif kind == "some":
        for i in range(5):
            c = QColor(fg)
            c.setAlpha(255 - i * 50)
            p.setPen(pen(3.5, c))
            x = 8 + i * 7
            p.drawLine(QPointF(x, 30 - (i % 2) * 8), QPointF(x + 7, 30 - ((i + 1) % 2) * 8))
    elif kind in ("branco", "preto"):
        p.setPen(pen(2))
        p.setBrush(QColor("#FFFFFF" if kind == "branco" else "#16181D"))
        p.drawRoundedRect(QRectF(8, 11, 32, 24), 3, 3)
        p.drawLine(QPointF(18, 35), QPointF(14, 42))
        p.drawLine(QPointF(30, 35), QPointF(34, 42))
    elif kind in ("desfazer", "refazer"):
        if kind == "refazer":
            p.translate(48, 0)
            p.scale(-1, 1)
        p.setPen(pen(3.5))
        path = QPainterPath(QPointF(14, 20))
        path.cubicTo(QPointF(24, 10), QPointF(40, 14), QPointF(38, 30))
        path.cubicTo(QPointF(37, 36), QPointF(32, 38), QPointF(28, 38))
        p.drawPath(path)
        p.setBrush(fg)
        p.drawPolygon(QPolygonF([QPointF(9, 13), QPointF(20, 13), QPointF(13, 24)]))
    elif kind == "limpar":
        p.setPen(pen(3))
        p.drawLine(QPointF(10, 14), QPointF(38, 14))
        p.drawLine(QPointF(20, 9), QPointF(28, 9))
        p.drawRoundedRect(QRectF(14, 14, 20, 26), 3, 3)
        p.drawLine(QPointF(21, 20), QPointF(21, 34))
        p.drawLine(QPointF(27, 20), QPointF(27, 34))
    elif kind == "recorte":
        dash = QPen(fg, 3, Qt.DashLine, Qt.FlatCap)
        dash.setDashPattern([2.2, 1.6])
        p.setPen(dash)
        p.drawRect(QRectF(8, 10, 32, 24))
        p.setPen(pen(3.5, QColor("#00ADEF")))
        p.drawLine(QPointF(30, 28), QPointF(42, 42))
        p.drawLine(QPointF(30, 28), QPointF(30, 40))
        p.drawLine(QPointF(30, 28), QPointF(42, 28))
    elif kind == "tutorial":
        p.setPen(pen(3))
        p.drawRoundedRect(QRectF(5, 12, 26, 24), 5, 5)
        p.drawPolygon(QPolygonF([QPointF(31, 20), QPointF(42, 14), QPointF(42, 34), QPointF(31, 28)]))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FF593D"))
        p.drawEllipse(QPointF(18, 24), 6, 6)
    elif kind == "captura":
        p.setPen(pen(3))
        p.drawRoundedRect(QRectF(7, 15, 34, 23), 4, 4)
        p.drawRect(QRectF(17, 10, 14, 5))
        p.drawEllipse(QPointF(24, 26.5), 6.5, 6.5)
    elif kind == "copiar":
        p.setPen(pen(3))
        p.drawRoundedRect(QRectF(16, 15, 22, 25), 3, 3)
        p.drawPolyline(QPolygonF([QPointF(11, 31), QPointF(11, 9), QPointF(30, 9)]))
    elif kind == "salvar":
        p.setPen(pen(3))
        p.drawRoundedRect(QRectF(9, 9, 30, 30), 3, 3)
        p.drawRect(QRectF(16, 9, 14, 9))
        p.drawRect(QRectF(15, 26, 18, 13))
    elif kind == "fechar":
        p.setPen(pen(3.5))
        p.drawLine(QPointF(14, 14), QPointF(34, 34))
        p.drawLine(QPointF(34, 14), QPointF(14, 34))
    elif kind == "config":
        p.translate(24, 24)
        p.setPen(Qt.NoPen)
        p.setBrush(fg)
        for i in range(8):
            p.save()
            p.rotate(i * 45)
            p.drawRoundedRect(QRectF(-3.5, -17, 7, 9), 1.5, 1.5)
            p.restore()
        p.setPen(pen(4.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0, 0), 10, 10)
    elif kind == "minimizar":
        p.setPen(pen(3))
        p.drawEllipse(QPointF(24, 24), 13, 13)
        p.drawLine(QPointF(18, 24), QPointF(30, 24))
    if badge is not None:  # número no canto (etapas do funil)
        p.resetTransform()
        p.scale(size / 48, size / 48)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FF0B88"))
        p.drawEllipse(QPointF(37, 37), 10.5, 10.5)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Segoe UI", 11, QFont.Bold))
        p.drawText(QRectF(26.5, 26.5, 21, 21), Qt.AlignCenter, str(badge))
    p.end()
    return pm


def make_icon(kind, size=48, badge=None):
    return QIcon(make_icon_pixmap(kind, size, badge))


# ---------------------------------------------------------------- superfície de desenho (tela e recorte)

class InkSurface:
    """Desenho, borracha e texto, iguais na tela de desenho e no recorte."""

    def init_surface(self, ctl, history):
        self.ctl, self.hist = ctl, history
        self.items, self.cur, self.erasing, self.editing, self.brush = [], None, None, None, None
        self.selected, self.shape_drag = None, None  # funil selecionado para ajustar
        self.text_drag = None
        self.hover_slot = None  # lugar do funil sob o mouse com a ferramenta Texto
        self.dirty = True

    # --- funil já desenhado: selecionar, redimensionar, mover

    @staticmethod
    def shape_rect(it):
        return QRectF(it.pts[0], it.end()).normalized()

    def shape_handles(self, it):
        r = self.shape_rect(it)
        cx, cy = r.center().x(), r.center().y()
        return {"tl": r.topLeft(), "t": QPointF(cx, r.top()), "tr": r.topRight(), "r": QPointF(r.right(), cy),
                "br": r.bottomRight(), "b": QPointF(cx, r.bottom()), "bl": r.bottomLeft(), "l": QPointF(r.left(), cy)}

    def shape_handle_at(self, pos):
        if self.selected is None or self.selected not in self.items:
            return None
        for name, pt in self.shape_handles(self.selected).items():
            if abs(pos.x() - pt.x()) <= SHAPE_GRAB and abs(pos.y() - pt.y()) <= SHAPE_GRAB:
                return name
        return None

    def funnel_at(self, pos):
        sel = self.selected
        if sel is not None and sel in self.items and self.shape_rect(sel).adjusted(-4, -4, 4, 4).contains(pos):
            return sel
        return next((t for t in reversed(self.items) if t.tool in FUNNELS and t.expire is None
                     and self.shape_rect(t).adjusted(-4, -4, 4, 4).contains(pos)), None)

    def shape_cursor(self, pos):
        h = self.shape_handle_at(pos)
        if h:
            return {"l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor, "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
                    "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor,
                    "bl": Qt.SizeBDiagCursor}[h]
        return Qt.SizeAllCursor if self.funnel_at(pos) is not None else None

    def funnel_slot(self, pos):
        """(funil, faixa, tipo) sob o ponto: dentro de uma faixa, ou nas colunas à direita do funil."""
        for f in reversed(self.items):
            if f.tool not in FUNNELS or f.expire is not None or len(f.pts) < 2:
                continue
            for i, poly in enumerate(f.funnel_bands()):
                if poly.containsPoint(pos, Qt.OddEvenFill):
                    return (f, i, "faixa")
            r = QRectF(f.pts[0], f.end()).normalized()
            if not (r.top() <= pos.y() <= r.bottom()) or r.height() < 1:
                continue
            i = min(f.stages - 1, int((pos.y() - r.top()) / (r.height() / f.stages)))
            num, pct = funnel_slot_rect(f, i, "num"), funnel_slot_rect(f, i, "pct")
            if r.center().x() < pos.x() <= num.right():
                return (f, i, "num")
            if pct.contains(pos):
                return (f, i, "pct")
        return None

    def snap_wanted(self):
        return (self.ctl.cfg.get("encaixe_funil", True)
                and not QGuiApplication.keyboardModifiers() & Qt.AltModifier)

    def anchored_text(self, f, band, kind):
        return next((t for t in self.items if t.tool == "texto" and t.anchor is not None and t.anchor[0] is f
                     and t.anchor[1] == band and t.anchor[2] == kind), None)

    def suggested_rate(self, it):
        """Conversão entre etapas consecutivas. Só contagens inteiras inequívocas em pt-BR."""
        if not it.anchor or it.anchor[2] != "pct" or it.text:
            return None
        funnel, band = it.anchor[:2]
        if band < 1:
            return None
        counts = []
        for row in (band - 1, band):
            number = self.anchored_text(funnel, row, "num")
            raw = number.text.strip() if number else ""
            if len(raw) > 20 or not re.fullmatch(r"[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+", raw):
                return None
            counts.append(int(raw.replace(".", "")))
        previous, current = counts
        if not previous:
            return None
        rate = current * 100 / previous
        if 0 < rate < 0.01:
            return "<0,01%"
        return f"{rate:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"

    def begin_edit(self, it):
        self.editing, self.editing_new = it, False
        self.before_edit = it.text_state()

    def open_slot(self, f, band, kind):
        """Começa (ou volta a) escrever no lugar do funil."""
        self.finish_text()
        it = self.anchored_text(f, band, kind)
        if it is not None:
            self.begin_edit(it)
        else:
            ctl = self.ctl
            if kind not in f.slot_px and ctl.slot_px(kind):
                f.slot_px[kind] = ctl.slot_px(kind)  # funil novo começa no último tamanho ajustado
            it = Item("texto", ctl.color, ctl.width, QPointF(0, 0), family=ctl.text_family(), px=ctl.text_px())
            it.anchor = [f, band, kind, True]
            self.items.append(it)
            self.editing, self.editing_new = it, True
        self.hover_slot = None
        self.touch()

    def jump_slot(self, it, k, mods):
        """Tab desce para a próxima faixa, Shift+Tab sobe; Enter vai faixa -> número -> % -> próxima faixa."""
        f, band, kind, _ = it.anchor
        order = ["faixa", "num", "pct"]
        if k == Qt.Key_Backtab or (k == Qt.Key_Tab and mods & Qt.ShiftModifier):
            nb, nk = band - 1, kind
        elif k == Qt.Key_Tab:
            nb, nk = band + 1, kind
        else:
            i = order.index(kind)
            nb, nk = (band, order[i + 1]) if i < 2 else (band + 1, "faixa")
        if 0 <= nb < f.stages:
            self.open_slot(f, nb, nk)
        else:
            self.finish_text()

    def update_hover_slot(self, pos):
        slot = self.funnel_slot(pos) if self.snap_wanted() else None
        if slot is not None and self.editing is not None and self.editing.anchor is not None \
                and tuple(self.editing.anchor[:3]) == slot:
            slot = None
        if slot != self.hover_slot:
            self.hover_slot = slot
            self.update()

    def paint_slot_hint(self, p):
        if self.hover_slot is None or self.hover_slot[0] not in self.items:
            return
        r = funnel_slot_rect(*self.hover_slot)
        if r is None:
            return
        c = QColor("#00ADEF")
        c.setAlpha(200)
        p.setPen(QPen(c, 1.5, Qt.DashLine))
        c.setAlpha(28)
        p.setBrush(c)
        p.drawRoundedRect(r.adjusted(4, 3, -4, -3), 6, 6)

    def deselect(self):
        if self.selected is not None:
            self.selected = None
            self.touch()

    def start_shape_drag(self, pos):
        """Com a ferramenta funil: alça redimensiona, dentro de um funil move. Devolve True se pegou."""
        handle = self.shape_handle_at(pos)
        target = self.selected if handle else self.funnel_at(pos)
        if target is None:
            return False
        self.finish_text()
        self.selected = target
        self.shape_drag = ("redim" if handle else "mover", handle, target, self.shape_rect(target),
                           QPointF(pos), [QPointF(p) for p in target.pts], target.stages)
        self.touch()
        return True

    def drag_shape(self, pos):
        kind, h, it, r0, start, _, _ = self.shape_drag
        d = pos - start
        if kind == "mover":
            r = QRectF(r0).translated(d)
        else:
            r = QRectF(r0)
            if "l" in h:
                r.setLeft(r0.left() + d.x())
            if "r" in h:
                r.setRight(r0.right() + d.x())
            if "t" in h:
                r.setTop(r0.top() + d.y())
            if "b" in h:
                r.setBottom(r0.bottom() + d.y())
            r = r.normalized()
            r.setWidth(max(r.width(), 16.0))
            r.setHeight(max(r.height(), 16.0))
        it.pts, it.shift, it._path = [r.topLeft(), r.bottomRight()], False, None
        self.touch()

    def end_shape_drag(self):
        kind, h, it, r0, start, old_pts, old_stages = self.shape_drag
        self.shape_drag = None
        if [(p.x(), p.y()) for p in old_pts] != [(p.x(), p.y()) for p in it.pts]:
            self.hist.push(("geom", self, it, old_pts, [QPointF(p) for p in it.pts], old_stages, it.stages))
        self.touch()

    def wheel_shape(self, step):
        """Roda do mouse com um funil selecionado: muda as etapas dele."""
        it = self.selected
        if it is None or it not in self.items or self.cur is not None:
            return False
        new = max(2, min(7, it.stages + step))
        if new != it.stages:
            pts = [QPointF(p) for p in it.pts]
            self.hist.push(("geom", self, it, pts, pts, it.stages, new))
            it.stages, it._path = new, None
            self.ctl.set_funnel_stages(new)
            self.touch()
        QToolTip.showText(QCursor.pos(), f"Funil com {it.stages} etapas", self)
        return True

    def paint_selection(self, p):
        it = self.selected
        if it is None or it not in self.items:
            return
        r = self.shape_rect(it)
        p.setPen(QPen(QColor("#00ADEF"), 1.2, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r)
        p.setPen(QPen(QColor("#FFFFFF"), 1.2))
        p.setBrush(QColor("#00ADEF"))
        for pt in self.shape_handles(it).values():
            p.drawRect(QRectF(pt.x() - 4.5, pt.y() - 4.5, 9, 9))

    def touch(self):
        self.dirty = True
        self.update()

    def start_erase(self, pos):
        self.finish_text()
        self.erasing = []
        self.erase_at(pos)

    def remove_items(self, targets):
        """Agrupa cada funil e seus rótulos, preservando os índices para um único desfazer."""
        removed = []
        for i in range(len(self.items) - 1, -1, -1):
            it = self.items[i]
            if it in targets or (it.anchor is not None and it.anchor[0] in targets):
                removed.append((self, i, self.items.pop(i)))
        if self.selected in targets:
            self.selected = None
        self.touch()
        return removed

    def delete_selected(self):
        if self.selected is None or self.selected not in self.items:
            return False
        self.hist.push(("del", self.remove_items({self.selected})))
        return True

    def erase_at(self, pos):
        r = max(8.0, self.ctl.width * 2.5)
        hit = {it for it in self.items if it is not self.editing and it.hit(pos, r)}
        if hit:
            self.erasing.extend(self.remove_items(hit))

    def start_draw(self, pos, tool):
        ctl = self.ctl
        if tool == "borracha":
            self.start_erase(pos)
            return
        if tool == "texto":
            ed = self.editing
            if ed is not None:
                h = self.text_handle(ed)
                if abs(pos.x() - h.x()) <= TEXT_GRAB and abs(pos.y() - h.y()) <= TEXT_GRAB:
                    r = ed.text_rect()
                    self.text_drag = ("tamanho", ed, QPointF(pos), ed.px, (r.width(), r.height()))
                    return
                if ed.text_rect().adjusted(-6, -6, 12, 6).contains(pos):
                    self.text_drag = ("mover", ed, QPointF(pos), QPointF(ed.pts[0]), None)
                    return
            hit = next((t for t in reversed(self.items) if t.tool == "texto" and t is not ed
                        and t.hit(pos, 4)), None)
            self.finish_text()
            if hit is not None:  # clicar num texto pronto volta a editar (e já dá para arrastar)
                self.begin_edit(hit)
                self.text_drag = ("mover", hit, QPointF(pos), QPointF(hit.pts[0]), None)
                self.touch()
                return
            slot = self.funnel_slot(pos) if self.snap_wanted() else None
            if slot is not None:
                self.open_slot(*slot)
                return
            it = Item("texto", ctl.color, ctl.width, pos, family=ctl.text_family(), px=ctl.text_px())
            it.pts[0] = QPointF(pos.x(), pos.y() - QFontMetricsF(it.font()).lineSpacing() / 2)
            self.items.append(it)
            self.editing, self.editing_new = it, True
            self.touch()
            return
        if tool in FUNNELS:
            if self.start_shape_drag(pos):
                return
            self.deselect()
        self.finish_text()
        if tool == "escrita":
            ctl.hw_timer.stop()
        self.cur = Item(tool, ctl.color, ctl.width, pos, stages=ctl.funnel_stages)
        self.brush = QPointF(pos)
        self.update(self.cur.bounds().toAlignedRect())

    def text_handle(self, it):
        """Quadradinho do canto de baixo à direita do texto em edição: puxar muda o tamanho."""
        r = it.text_rect()
        return QPointF(r.right() + 12, r.bottom() + 3)

    def drag_text(self, pos):
        kind, it, start, a, b = self.text_drag
        if it.anchor is not None and kind == "mover" and (pos - start).manhattanLength() > 3:
            it.anchor = None  # arrastou: o texto sai do encaixe e fica livre onde for solto
        if kind == "tamanho":
            w0, h0 = max(b[0], 8.0), max(b[1], 8.0)
            scale = ((w0 + pos.x() - start.x()) / w0 + (h0 + pos.y() - start.y()) / h0) / 2
            it.px = max(10.0, min(400.0, a * max(0.1, scale)))
            self.ctl.remember_text_px(it.px)
            self.remember_slot_px(it)
        else:
            it.pts[0] = a + (pos - start)
        it._path = None
        self.touch()

    def remember_slot_px(self, it):
        """Texto encaixado mudou de tamanho: os outros do mesmo tipo no funil (e os próximos, inclusive
        em funil novo) seguem o mesmo, para o funil não ficar com um texto maior que o outro."""
        if it.anchor is None:
            return
        f, band, kind, _ = it.anchor
        r = funnel_slot_rect(f, band, kind)
        if r is None or r.height() < 1:
            return
        it.anchor[3] = True
        f.slot_px[kind] = it.px / r.height()
        for t in self.items:
            if t.tool == "texto" and t.anchor is not None and t.anchor[0] is f and t.anchor[2] == kind:
                t.anchor[3], t._path = True, None
        self.ctl.remember_slot_px(kind, f.slot_px[kind])

    def wheel_text(self, step):
        """Roda do mouse com um texto em edição: muda o tamanho dele."""
        it = self.editing
        if it is None:
            return False
        it.px = max(10.0, min(400.0, it.px * (1.1 if step > 0 else 1 / 1.1)))
        it._path = None
        self.ctl.remember_text_px(it.px)
        self.remember_slot_px(it)
        QToolTip.showText(QCursor.pos(), f"Texto {round(it.px)} px", self)
        self.touch()
        return True

    def text_cursor(self, pos):
        """Cursor sobre o texto em edição: alça muda o tamanho, dentro move. None fora dele."""
        ed = self.editing
        if ed is None:
            return None
        h = self.text_handle(ed)
        if abs(pos.x() - h.x()) <= TEXT_GRAB and abs(pos.y() - h.y()) <= TEXT_GRAB:
            return Qt.SizeFDiagCursor
        if ed.text_rect().adjusted(-6, -6, 12, 6).contains(pos):
            return Qt.SizeAllCursor
        return None

    def move_draw(self, pos, mods):
        if self.shape_drag is not None:
            self.drag_shape(pos)
            return
        if self.text_drag:
            self.drag_text(pos)
            return
        if self.erasing is not None:
            self.erase_at(pos)
            return
        cur = self.cur
        if cur is None:
            return
        if cur.tool not in FREEHAND:
            before = cur.bounds()
            cur.shift = bool(mods & Qt.ShiftModifier)
            cur.add(pos)
            self.update(before.united(cur.bounds()).toAlignedRect())
            return
        if self.ctl.cfg.get("suavizar_traco", True):
            x, y = self.brush.x(), self.brush.y()
            dx, dy = pos.x() - x, pos.y() - y
            d = math.hypot(dx, dy)
            lazy = LAZY_RADIUS_WRITING if cur.tool == "escrita" else LAZY_RADIUS
            if d <= lazy:
                return
            self.brush = pos = QPointF(x + dx * (d - lazy) / d, y + dy * (d - lazy) / d)
        pts = cur.pts
        size = len(pts)
        cur.add(pos)
        if len(pts) == size:
            return
        # A ponta ocupa no máximo os três últimos pontos. Sem listas por amostra,
        # mantendo o arredondamento do Qt em coordenadas fracionárias e negativas.
        a, b = pts[-3] if size > 1 else pts[0], pts[-2]
        ax, ay, bx, by, x, y = a.x(), a.y(), b.x(), b.y(), pos.x(), pos.y()
        m = cur.pen_width() + 20
        left, top = min(ax, bx, x), min(ay, by, y)
        area = QRectF(left, top, max(ax, bx, x) - left, max(ay, by, y) - top)
        self.update(area.adjusted(-m, -m, m, m).toAlignedRect())

    def end_draw(self, pos):
        if self.shape_drag is not None:
            self.end_shape_drag()
            return None
        if self.text_drag:
            self.text_drag = None
            self.touch()
            return None
        if self.erasing is not None:
            if self.erasing:
                self.hist.push(("del", self.erasing))
            self.erasing = None
            return None
        it, self.cur = self.cur, None
        if it is None:
            return None
        if it.tool == "escrita" and self.word_menu(it):
            return None
        if it.tool in FREEHAND:
            it.add(pos)
            if self.ctl.cfg.get("suavizar_traco", True):
                it.smooth()
            it._prefix = None
        self.commit(it)
        return it

    def word_menu(self, stroke):
        """Com a letra bonita, um clique numa palavra já convertida abre as sugestões para corrigir."""
        r = stroke.path().controlPointRect()
        if r.width() + r.height() > 6:
            return False
        word = next((t for t in reversed(self.items)
                     if t.tool == "texto" and t.alts and t.hit(stroke.pts[0], 4)), None)
        if word is None:
            return False
        self.ctl.show_word_menu(self, word, self.mapToGlobal(stroke.pts[0].toPoint()))
        return True

    def set_word(self, word, text):
        before = word.text_state()
        word.text = text
        word._path = None
        if before.text != text:
            self.hist.push(("text", self, word, before, word.text_state()))
        self.ctl.vocab.learn(text)
        self.touch()

    def edit_word(self, word):
        """Corrigir digitando: a palavra vira texto em edição; Enter ou Esc termina."""
        self.finish_text()
        self.begin_edit(word)
        self.touch()

    def commit(self, it):
        self.items.append(it)
        self.hist.push(("add", self, it))
        if it.tool in FUNNELS:
            self.selected = it  # já sai selecionado: dá para ajustar o tamanho na hora
        self.touch()
        if it.tool == "escrita":
            self.ctl.queue_handwriting(self, it)

    def finish_text(self):
        it, self.editing = self.editing, None
        if it is None:
            return
        is_new = getattr(self, "editing_new", True)
        self.text_drag = None
        self.editing_new = True
        if not is_new:
            before, self.before_edit = self.before_edit, None
            if it.text.strip():
                # Mesmo se o texto foi solto, desfazer também restaura a escala da coluna.
                after = it.text_state(before.funnel)
                if before != after:
                    self.hist.push(("text", self, it, before, after))
                if it.alts and before.text != it.text:
                    self.ctl.vocab.learn(it.text.strip())
            elif it in self.items:
                it.restore_text(before)
                self.hist.push(("del", [(self, self.items.index(it), it)]))
                self.items.remove(it)
        elif it.text.strip():
            self.hist.push(("add", self, it))
        elif it in self.items:
            self.items.remove(it)
        self.touch()

    def text_key(self, e):
        """Digitação no texto em edição. Devolve True se a tecla foi usada."""
        it = self.editing
        if it is None:
            return False
        k, mods = e.key(), e.modifiers()
        if k == Qt.Key_Right and mods == Qt.NoModifier:
            rate = self.suggested_rate(it)
            if rate:
                it.text, it._path = rate, None
                self.touch()
                return True
        if it.anchor is not None and (k in (Qt.Key_Tab, Qt.Key_Backtab) or (
                k in (Qt.Key_Return, Qt.Key_Enter) and not mods & (Qt.ControlModifier | Qt.ShiftModifier))):
            self.jump_slot(it, k, mods)
            return True
        if k in (Qt.Key_Tab, Qt.Key_Backtab):
            return True
        correcting = not getattr(self, "editing_new", True) and not mods & Qt.ShiftModifier  # Shift+Enter quebra linha
        if k == Qt.Key_Escape or (k in (Qt.Key_Return, Qt.Key_Enter) and (mods & Qt.ControlModifier or correcting)):
            self.finish_text()
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            it.text += "\n"
        elif k == Qt.Key_Backspace:
            it.text = it.text[:-1]
        elif k == Qt.Key_V and mods & Qt.ControlModifier:
            it.text += QGuiApplication.clipboard().text()
        elif mods & Qt.ControlModifier:
            return False
        elif e.text() and e.text().isprintable():
            it.text += e.text()
        else:
            return True
        it._path = None
        self.touch()
        return True

    def paint_editing(self, p):
        it = self.editing
        if it is None:
            return
        r = it.text_rect()
        fm = QFontMetricsF(it.font())
        lines = it.text.split("\n")
        x = r.left() + it.line_width(lines[-1]) + 1
        y = r.top() + fm.lineSpacing() * (len(lines) - 1)
        p.setPen(QPen(it.color, 2))
        p.drawLine(QPointF(x, y + 2), QPointF(x, y + fm.lineSpacing() - 2))
        p.setPen(QPen(QColor(it.color), 1, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r.adjusted(-5, -3, 12, 3))
        h = self.text_handle(it)
        p.setPen(QPen(QColor("#FFFFFF"), 1.2))
        p.setBrush(QColor("#00ADEF"))
        p.drawRect(QRectF(h.x() - 5, h.y() - 5, 10, 10))
        rate = self.suggested_rate(it)
        if rate:
            # É uma dica do editor. Só a seta para a direita a transforma em texto do desenho.
            p.save()
            font = QFont("Segoe UI")
            font.setPixelSize(13)
            font.setWeight(QFont.DemiBold)
            p.setFont(font)
            hint = f"{rate} da etapa anterior   ·   Seta direita para inserir"
            width = p.fontMetrics().horizontalAdvance(hint) + 20
            x = max(4, min(r.left(), self.width() - width - 4))
            y = r.top() - 36 if r.top() >= 40 else r.bottom() + 16
            box = QRectF(x, y, width, 27)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#163C51"))
            p.drawRoundedRect(box, 6, 6)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(box, Qt.AlignCenter, hint)
            p.restore()


# ---------------------------------------------------------------- tela de desenho

class Overlay(QWidget, InkSurface):
    """Uma janela transparente por monitor. No modo mouse, os cliques atravessam."""

    def __init__(self, ctl, screen):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.init_surface(ctl, ctl.hist)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Caneta")
        self.setGeometry(screen.geometry())
        self.laser, self.laser_down = [], False
        self.cache, self.capturing = None, False
        self.setMouseTracking(True)  # cursor de redimensionar sobre a alça do texto

    def hwnd(self):
        return int(self.winId())

    def scr(self):
        """A tela deste monitor agora. Não se guarda o QScreen: o Windows o recria quando o monitor
        dorme e acorda, e o guardado vira objeto apagado (o PrtSc parava de funcionar)."""
        return QGuiApplication.screenAt(self.geometry().center()) or self.screen()

    def physical_origin(self):
        info = MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        monitor = user32.MonitorFromWindow(self.hwnd(), 2)
        if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return QPoint(info.rcMonitor.left, info.rcMonitor.top)
        return self.scr().geometry().topLeft()

    def showEvent(self, e):
        super().showEvent(e)
        self.apply_mode()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.ctl.keep_on_top()  # ativar a tela de desenho não pode cobrir a barra

    def transparent(self):
        return bool(user32.GetWindowLongPtrW(self.hwnd(), GWL_EXSTYLE) & WS_EX_TRANSPARENT)

    def focusNextPrevChild(self, nxt):
        return False  # o Tab é do texto encaixado no funil, não da troca de foco

    def apply_mode(self):
        h = self.hwnd()
        ex = user32.GetWindowLongPtrW(h, GWL_EXSTYLE)
        if self.ctl.draw:
            ex &= ~WS_EX_TRANSPARENT
        else:
            ex |= WS_EX_TRANSPARENT
        if self.ctl.draw and self.ctl.draw_focus:
            ex &= ~WS_EX_NOACTIVATE
        else:
            ex |= WS_EX_NOACTIVATE
        user32.SetWindowLongPtrW(h, GWL_EXSTYLE, ex)
        self.setCursor(self.ctl.tool_cursor())
        self.update()

    def busy(self):
        return self.cur is not None or self.erasing is not None or self.laser_down

    def commit(self, it):
        if self.ctl.fading and it.tool not in ("escrita", "texto"):
            it.expire = time.monotonic() + float(self.ctl.cfg["segundos_tinta_que_some"])
            self.items.append(it)
            self.ctl.ensure_anim()
            self.update()
            return
        super().commit(it)

    def rebuild(self):
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        for it in self.items:
            if it.expire is None:
                it.paint(p)
        p.end()
        self.cache, self.dirty = pm, False

    def paintEvent(self, e):
        ctl = self.ctl
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if ctl.board:
            p.fillRect(self.rect(), QColor("#FFFFFF" if ctl.board == "branco" else "#16181D"))
        elif ctl.draw and not self.capturing:
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))  # alfa 0 deixaria o clique atravessar
        if ctl.ink_visible:
            if self.dirty or self.cache is None:
                self.rebuild()
            p.drawPixmap(0, 0, self.cache)
            now = time.monotonic()
            for it in self.items:
                if it.expire is not None:
                    rem = it.expire - now
                    if rem > 0:
                        it.paint(p, min(1.0, rem / FADE_TAIL))
            if self.cur:
                self.cur.paint(p)
            if not self.capturing:
                self.paint_editing(p)
                self.paint_selection(p)
                if ctl.tool == "texto":
                    self.paint_slot_hint(p)
            self.paint_laser(p, now)
        if ctl.draw and ctl.cfg["moldura_no_modo_desenho"] and not ctl.board and not self.capturing:
            c = QColor(ctl.color)
            c.setAlpha(170)
            p.setPen(QPen(c, 4))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.rect()).adjusted(2, 2, -2, -2))

    def paint_laser(self, p, now):
        pts = self.laser
        for i in range(1, len(pts)):
            (a, _), (b, tb) = pts[i - 1], pts[i]
            al = 1 - (now - tb) / LASER_LIFE
            if al <= 0:
                continue
            p.setPen(QPen(QColor(255, 40, 40, int(60 * al)), 16, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(a, b)
            p.setPen(QPen(QColor(255, 110, 110, int(255 * al)), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(a, b)
        if self.laser_down and pts:
            head = pts[-1][0]
            p.setPen(Qt.NoPen)
            for r, a in ((13, 50), (8, 110), (4.5, 255)):
                p.setBrush(QColor(255, 60, 60, a))
                p.drawEllipse(head, r, r)

    # --- mouse e teclado (só chegam no modo desenho)

    def mousePressEvent(self, e):
        ctl, pos = self.ctl, e.position()
        ctl.keep_on_top()
        if e.button() == Qt.RightButton:
            self.start_erase(pos)
            return
        if e.button() != Qt.LeftButton:
            return
        if ctl.tool == "laser":
            self.finish_text()
            self.laser_down = True
            self.laser.append((QPointF(pos), time.monotonic()))
            ctl.ensure_anim()
            return
        self.start_draw(pos, ctl.tool)

    def mouseMoveEvent(self, e):
        if self.laser_down:
            self.laser.append((QPointF(e.position()), time.monotonic()))
        elif e.buttons() == Qt.NoButton:  # só passando: cursor certo sobre o texto em edição
            tool = self.ctl.tool
            if tool == "texto":
                self.update_hover_slot(e.position())
            shape = (self.text_cursor(e.position()) if tool == "texto"
                     else self.shape_cursor(e.position()) if tool in FUNNELS else None)
            self.setCursor(QCursor(shape) if shape is not None else self.ctl.tool_cursor())
        else:
            self.move_draw(e.position(), e.modifiers())

    def mouseReleaseEvent(self, e):
        if self.laser_down:
            self.laser_down = False
        else:
            self.end_draw(e.position())
        self.ctl.after_stroke()

    def delete_key(self):
        """Delete apaga o funil selecionado; sem seleção, limpa tudo."""
        if not self.delete_selected():
            self.ctl.clear()

    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        if self.wheel_text(step):
            return
        if self.cur is not None and self.cur.tool in FUNNELS:
            self.cur.stages = max(2, min(7, self.cur.stages + step))
            self.cur._path = None
            self.ctl.set_funnel_stages(self.cur.stages)
            QToolTip.showText(QCursor.pos(), f"Funil com {self.cur.stages} etapas", self)
            self.update()
            return
        if self.ctl.tool in FUNNELS and self.wheel_shape(step):
            return
        self.ctl.set_width(self.ctl.width + step)
        QToolTip.showText(QCursor.pos(), f"Espessura {self.ctl.width}", self)

    def keyPressEvent(self, e):
        if self.text_key(e):
            return
        ctl, k, mods = self.ctl, e.key(), e.modifiers()
        if mods & Qt.ControlModifier:
            if k == Qt.Key_Z and mods & Qt.ShiftModifier or k == Qt.Key_Y:
                ctl.redo()
            elif k == Qt.Key_Z:
                ctl.undo()
            return
        if k == Qt.Key_U:
            ctl.select_tool("funil_vazado" if mods & Qt.ShiftModifier else "funil")
            return
        tools = {
            Qt.Key_P: "caneta", Qt.Key_M: "marca", Qt.Key_E: "borracha", Qt.Key_L: "linha", Qt.Key_A: "seta",
            Qt.Key_R: "retangulo", Qt.Key_O: "elipse", Qt.Key_K: "laser", Qt.Key_T: "texto", Qt.Key_H: "escrita",
        }
        actions = {
            Qt.Key_F: ctl.toggle_fading, Qt.Key_W: lambda: ctl.toggle_board("branco"),
            Qt.Key_B: lambda: ctl.toggle_board("preto"), Qt.Key_Delete: self.delete_key,
            Qt.Key_Backspace: ctl.clear, Qt.Key_Escape: lambda: ctl.set_draw(False),
            Qt.Key_BracketLeft: lambda: ctl.set_width(ctl.width - 1), Qt.Key_Minus: lambda: ctl.set_width(ctl.width - 1),
            Qt.Key_BracketRight: lambda: ctl.set_width(ctl.width + 1), Qt.Key_Plus: lambda: ctl.set_width(ctl.width + 1),
            Qt.Key_Equal: lambda: ctl.set_width(ctl.width + 1),
        }
        if k in tools:
            ctl.select_tool(tools[k])
        elif k in actions:
            actions[k]()
        elif Qt.Key_1 <= k <= Qt.Key_9:
            ctl.set_color_index(k - Qt.Key_1)


# ---------------------------------------------------------------- peças de barra

class HoverTips(QObject):
    """Dica garantida: parou o mouse 0,6 s sobre o botão, a dica abre. A dica comum do Qt às vezes
    não abre na primeira passada por uma janela que não toma foco."""

    def __init__(self, parent):
        super().__init__(parent)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(600)
        self.timer.timeout.connect(self.show)
        self.widget = None

    def watch(self, widgets):
        for w in widgets:
            w.installEventFilter(self)

    @staticmethod
    def mouse_on(w):
        return w.isVisible() and w.rect().contains(w.mapFromGlobal(QCursor.pos()))

    def show(self):
        w = self.widget
        if w is not None and w.toolTip() and self.mouse_on(w):
            QToolTip.showText(QCursor.pos(), w.toolTip(), w)

    def eventFilter(self, obj, e):
        t = e.type()
        if t in (QEvent.Enter, QEvent.HoverEnter) or (t in (QEvent.HoverMove, QEvent.MouseMove)
                                                       and self.widget is not obj):
            self.widget = obj  # também pelo movimento: a primeira entrada às vezes não chega
            self.timer.start()
        elif t in (QEvent.Leave, QEvent.HoverLeave, QEvent.MouseButtonPress, QEvent.Hide):
            if self.widget is obj:
                self.timer.stop()
                self.widget = None
        return False


def tool_button(kind, tip, checkable=False, size=24):
    b = QToolButton()
    b.setIcon(make_icon(kind))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tip)
    b.setCheckable(checkable)
    b.setFocusPolicy(Qt.NoFocus)
    return b


def ink_contrast(color):
    """Contraste do número e do sinal de seleção com a tinta escolhida."""
    light = 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()
    return QColor("#101625" if light > 135 else "#FFFFFF")


class ColorButton(QToolButton):
    """Alvo fixo. O visto diferencia inclusive o branco selecionado do branco livre."""

    def __init__(self, c, tip):
        super().__init__()
        self.ink = QColor(c)
        self.setCheckable(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setToolTip(tip)
        self.setAccessibleName(f"Cor {self.ink.name()}")
        self.setFixedSize(28, 30)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(self.ink)
        p.setPen(QPen(QColor(255, 255, 255, 100), 1))
        p.drawEllipse(QPointF(14, 15), 9, 9)
        if self.isChecked() or self.underMouse():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#F5F8FC" if self.isChecked() else "#8898AC"), 1.6))
            p.drawEllipse(QPointF(14, 15), 12, 12)
        if self.isChecked():
            p.setPen(QPen(ink_contrast(self.ink), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(10, 15), QPointF(13, 18), QPointF(18, 12)]))
        p.end()


def separator():
    s = QFrame()
    s.setObjectName("sep")
    return s


BAR_STYLE = """
    #painel { background: rgba(21,27,38,249); border: 1px solid rgba(171,200,237,67); border-radius: 12px; }
    QToolButton { background: transparent; border: none; border-radius: 7px; padding: 3px; }
    QToolButton:hover { background: rgba(255,255,255,28); }
    QToolButton:checked { background: #126081; border: 1px solid #5AD9FF; padding: 2px; }
    QToolButton:pressed { background: #324359; }
    QToolButton#copiar { color: white; background: #0868B5; font: 600 13px 'Segoe UI'; padding: 3px 8px; }
    QToolButton#copiar:hover { background: #0978CC; }
    QToolButton#copiar:pressed { background: #085998; }
    QToolButton#fechar:hover { background: #B53251; }
    QToolButton[popupMode="1"] { padding-right: 13px; }
    QToolButton::menu-button { width: 13px; border: none; border-radius: 4px; }
    QToolButton::menu-button:hover { background: rgba(255,255,255,40); }
    QLabel#grip { color: rgba(255,255,255,110); font-size: 14px; padding: 0 4px 0 0; }
    QLabel#tam { color: #EDEDED; font: 600 12px 'Segoe UI'; min-width: 22px; qproperty-alignment: AlignCenter; }
    QToolButton#txt { color: #EDEDED; font: 600 16px 'Segoe UI'; min-width: 24px; }
    QToolButton#tutorial { color: #F5F6F9; font: 600 12px 'Segoe UI'; }
    QFrame#sep { background: rgba(255,255,255,40); min-width: 1px; max-width: 1px; margin: 5px 4px; }
    QFrame#seph { background: rgba(255,255,255,40); min-height: 1px; max-height: 1px; margin: 4px 3px; }
"""


def action_tip(cfg, key):
    name, desc, local = ACTIONS[key]
    lines = [f"<b>{name}</b>: {desc}"]
    hk = nice(cfg["atalhos"].get(key, ""))
    lines.append(f"Atalho: <b>{hk}</b>" if hk else "Atalho: nenhum (defina em Configurações)")
    if local:
        lines.append(f"Com a caneta ligada: <b>{local}</b>")
    return "<br>".join(lines)


# ---------------------------------------------------------------- recorte

class StepMarker(Item):
    """Um clique por passo. O número acompanha a ordem dos marcadores no recorte."""

    def add(self, pos):
        self.pts[0] = QPointF(pos)

    def radius(self):
        return max(15, min(40, 12 + self.width), 6 + 5 * len(self.text))

    def bounds(self):
        r = self.radius() + 3
        return QRectF(self.pts[0] - QPointF(r, r), QSize(2 * r, 2 * r))

    def hit(self, pt, radius):
        d = pt - self.pts[0]
        return math.hypot(d.x(), d.y()) <= self.radius() + radius

    def paint(self, p):
        center, r = self.pts[0], self.radius()
        p.save()
        p.setBrush(self.color)
        p.setPen(QPen(QColor(17, 24, 39, 150), 4))
        p.drawEllipse(center, r, r)
        p.setPen(QPen(QColor("#FFFFFF"), 2))
        p.drawEllipse(center, r, r)
        font = QFont("Segoe UI")
        font.setBold(True)
        font.setPixelSize(round(r * (1.15 if len(self.text) <= 2 else 0.85)))
        p.setFont(font)
        p.setPen(ink_contrast(self.color))
        p.drawText(self.bounds(), Qt.AlignCenter, self.text)
        p.restore()


class Redaction(Item):
    """A tarja é tinta sólida tanto na prévia quanto nos pixels exportados."""

    def bounds(self):
        return QRectF(self.pts[0], self.pts[-1]).normalized()

    def hit(self, pt, radius):
        return self.bounds().contains(pt)

    def paint(self, p):
        p.save()
        p.setRenderHint(QPainter.Antialiasing, False)
        p.fillRect(self.bounds(), QColor("#10141C"))
        p.restore()


class SnipBar(QFrame):
    """Barra do recorte: ferramentas de anotação, cores, desfazer, copiar, salvar e fechar."""

    TOOLS = [None, "caneta", "marca", "seta", "linha", "retangulo", "elipse", "funil", "funil_vazado", "texto",
             "escrita", "borracha", "passo", "tarja"]
    LOCAL = {None: "V", "caneta": "P", "marca": "M", "seta": "A", "linha": "L", "retangulo": "R", "elipse": "O",
             "funil": "U", "funil_vazado": "Shift+U", "texto": "T", "escrita": "H", "borracha": "E",
             "passo": "N", "tarja": "X"}
    SNIP_ONLY = {"passo": ("Numerar", "clique em cada passo na ordem desejada"),
                 "tarja": ("Ocultar dados", "arraste para cobrir com uma tarja opaca")}

    def __init__(self, win):
        super().__init__(win)
        self.setAttribute(Qt.WA_NoMousePropagation)
        self.win, ctl = win, win.ctl
        self.setObjectName("painel")
        self.setStyleSheet(BAR_STYLE)
        self.rows = QVBoxLayout(self)
        self.rows.setContentsMargins(6, 4, 6, 4)
        self.rows.setSpacing(2)
        lay = QHBoxLayout()
        self.rows.addLayout(lay)
        lay.setSpacing(1)
        self.named = {}
        self.group = QButtonGroup(self)
        for i, tool in enumerate(self.TOOLS):
            if tool is None:
                tip = ("<b>Ajustar</b>: arraste as bordas para mudar a seleção; arraste dentro para mover"
                       "<br>Tecla no recorte: <b>V</b>")
            else:
                name, desc = self.SNIP_ONLY[tool] if tool in self.SNIP_ONLY else ACTIONS[tool][:2]
                tip = f"<b>{name}</b>: {desc}<br>Tecla no recorte: <b>{self.LOCAL[tool]}</b>"
            b = tool_button(tool or "ajustar", tip, checkable=True, size=22)
            self.group.addButton(b, i)
            self.named[tool or "ajustar"] = b
            lay.addWidget(b)
            if tool in (None, "borracha"):
                lay.addWidget(separator())
        self.group.idClicked.connect(lambda i: win.set_tool(self.TOOLS[i]))
        for name in FUNNELS:
            ctl.attach_funnel_menu(self.named[name], name, select=win.set_tool)
        self.tips = HoverTips(self)
        lay.addWidget(separator())
        self.colors = QButtonGroup(self)
        for i, c in enumerate(ctl.cfg["cores"]):
            b = ColorButton(c, f"<b>Cor {i + 1}</b><br>Tecla no recorte: <b>{i + 1}</b>")
            self.colors.addButton(b, i)
            self.named[f"cor{i + 1}"] = b
            lay.addWidget(b)
        self.colors.idClicked.connect(win.set_color)
        lay.addWidget(separator())
        for kind, tip, fn in (
            ("desfazer", "<b>Desfazer</b><br>Atalho: <b>Ctrl+Z</b>", win.undo),
            ("refazer", "<b>Refazer</b><br>Atalho: <b>Ctrl+Y</b>", win.redo),
            ("salvar", "<b>Salvar</b> em Imagens\\Caneta\\recortes e copiar<br>Atalho: <b>Ctrl+S</b>", win.save),
            ("copiar", "<b>Copiar</b> e fechar<br>Ctrl+C ou Enter", win.copy),
            ("fechar", "<b>Fechar</b> sem copiar<br>Atalho: <b>Esc</b>", ctl.cancel_snip),
        ):
            b = tool_button(kind, tip, size=22)
            b.setObjectName(kind)
            if kind == "copiar":
                b.setText("Copiar")
                b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.clicked.connect(fn)
            self.named[kind] = b
            lay.addWidget(b)
        self.controls = [lay.itemAt(i).widget() for i in range(lay.count())]
        self.dividers = [w for w in self.controls if w.objectName() == "sep"]
        self.row_sizes = (len(self.controls),)
        self.tips.watch(self.named.values())
        self.sync()

    def fit_width(self, available):
        # Manter juntos os funis, a paleta e as ações de saída, mesmo em DPI alto.
        widths = {}
        for w in self.controls:
            w.ensurePolished()
            widths[w] = max(w.sizeHint().width(), w.minimumSizeHint().width(), w.minimumWidth(), 1) + 1
        tools = [self.named[name or "ajustar"] for name in self.TOOLS if name not in self.SNIP_ONLY]
        tools.insert(1, self.dividers[0])
        special = [self.named[name] for name in self.SNIP_ONLY]
        colors = [self.dividers[2], *self.colors.buttons()]
        actions = self.controls[self.controls.index(self.dividers[3]):]
        split = tools.index(self.named["texto"])
        layouts = ([self.controls],
                   [tools, special + colors + actions],
                   [tools[:split], tools[split:] + colors, special + actions])
        limit = available - 16
        for groups in layouts:
            if all(sum(widths[w] for w in row) <= limit for row in groups):
                break
        else:
            # Último recurso para janelas menores que a paleta ou cores extras.
            groups, used = [[]], 0
            for w in self.controls:
                if used and used + widths[w] > limit:
                    groups.append([])
                    used = 0
                groups[-1].append(w)
                used += widths[w]
        sizes = tuple(len(group) for group in groups)
        if self.row_sizes == sizes:
            return
        self.row_sizes = sizes
        for divider in self.dividers:
            divider.setVisible(any(divider in row for row in groups))
        while self.rows.count():
            row = self.rows.takeAt(0).layout()
            while row.count():
                row.takeAt(0)
            row.deleteLater()
        for group in groups:
            row = QHBoxLayout()
            row.setSpacing(1)
            row.setAlignment(Qt.AlignCenter)
            self.rows.addLayout(row)
            for widget in group:
                row.addWidget(widget)
        self.rows.activate()

    def sync(self):
        win, ctl = self.win, self.win.ctl
        self.named[win.tool or "ajustar"].setChecked(True)
        cores = [c.upper() for c in ctl.cfg["cores"]]
        if ctl.color.upper() in cores:
            self.colors.button(cores.index(ctl.color.upper())).setChecked(True)


class SnipWindow(QWidget, InkSurface):
    """Tela congelada de um monitor: selecione, ajuste as bordas, anote e copie (Ctrl+C)."""

    GRAB = 8  # raio, em pixels, para pegar uma alça da seleção

    def __init__(self, ctl, geometry, shot, physical_origin=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.init_surface(ctl, History())
        self.shot = shot
        self.native_rect = QRect(physical_origin, shot.size()) if physical_origin is not None else None
        self.cross_preview = self.content_bounds = None
        self.setWindowTitle("Caneta: recorte")
        self.setAttribute(Qt.WA_AlwaysShowToolTips)
        self.setGeometry(geometry)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.sel, self.mode, self.handle, self.press, self.sel0 = None, None, None, None, None
        self.tool, self.mouse = None, None
        self.bar = SnipBar(self)
        self.bar.hide()

    def focusNextPrevChild(self, nxt):
        return False

    # --- seleção

    def handles(self):
        r = self.sel
        cx, cy = r.center().x(), r.center().y()
        return {"tl": QPointF(r.left(), r.top()), "t": QPointF(cx, r.top()), "tr": QPointF(r.right(), r.top()),
                "r": QPointF(r.right(), cy), "br": QPointF(r.right(), r.bottom()), "b": QPointF(cx, r.bottom()),
                "bl": QPointF(r.left(), r.bottom()), "l": QPointF(r.left(), cy)}

    def handle_at(self, pos):
        if self.sel is None:
            return None
        for name, pt in self.handles().items():
            if abs(pos.x() - pt.x()) <= self.GRAB and abs(pos.y() - pt.y()) <= self.GRAB:
                return name
        r, g = self.sel, self.GRAB / 2  # a borda inteira também redimensiona
        inside_y = r.top() - g <= pos.y() <= r.bottom() + g
        inside_x = r.left() - g <= pos.x() <= r.right() + g
        if inside_y and abs(pos.x() - r.left()) <= g:
            return "l"
        if inside_y and abs(pos.x() - r.right()) <= g:
            return "r"
        if inside_x and abs(pos.y() - r.top()) <= g:
            return "t"
        if inside_x and abs(pos.y() - r.bottom()) <= g:
            return "b"
        return None

    def selection_bounds(self):
        return self.content_bounds if self.content_bounds is not None else QRectF(self.rect())

    def resize_sel(self, pos):
        r = QRectF(self.sel0)
        h = self.handle
        if "l" in h:
            r.setLeft(pos.x())
        if "r" in h:
            r.setRight(pos.x())
        if "t" in h:
            r.setTop(pos.y())
        if "b" in h:
            r.setBottom(pos.y())
        self.sel = r.normalized().intersected(self.selection_bounds())

    def place_bar(self):
        if self.sel is None or self.sel.width() < 4 or self.sel.height() < 4:
            self.bar.hide()
            return
        self.bar.fit_width(self.width())
        self.bar.adjustSize()
        bw, bh = self.bar.width(), self.bar.height()
        x = min(max(0.0, self.sel.right() - bw), self.width() - bw)
        # embaixo, em cima ou por dentro da seleção; nunca por cima do texto que está sendo editado
        spots = [self.sel.bottom() + 8, self.sel.top() - bh - 8, self.sel.bottom() - bh - 8, self.sel.top() + 8]
        spots = [y for y in spots if 0 <= y <= self.height() - bh] or [max(0.0, self.sel.bottom() - bh - 8)]
        y = spots[0]
        if self.editing is not None:
            busy = self.editing.text_rect().adjusted(-8, -8, 24, 16)
            y = next((s for s in spots if not QRectF(x, s, bw, bh).intersects(busy)), spots[0])
        self.bar.move(int(x), int(y))
        self.bar.show()
        self.bar.raise_()

    def touch(self):
        super().touch()
        n = 0
        for it in self.items:
            if it.tool == "passo":
                n += 1
                it.text = str(n)
        if self.editing is not None and self.sel is not None:
            self.place_bar()

    # --- ferramentas e ações

    def start_draw(self, pos, tool):
        if tool not in SnipBar.SNIP_ONLY:
            return super().start_draw(pos, tool)
        self.finish_text()
        if tool == "passo":
            number = 1 + sum(it.tool == "passo" for it in self.items)
            self.cur = StepMarker(tool, self.ctl.color, self.ctl.width, pos, text=str(number))
        else:
            self.cur = Redaction(tool, self.ctl.color, self.ctl.width, pos)
        self.update()

    def end_draw(self, pos):
        if self.cur is not None and self.cur.tool in SnipBar.SNIP_ONLY:
            self.cur.add(pos)
            if self.cur.bounds().isEmpty():
                self.cur = None
                self.update()
                return
        return super().end_draw(pos)

    def set_tool(self, tool):
        self.finish_text()
        if tool == "escrita":
            self.ctl.recognizer.start()
        if tool not in FUNNELS:
            self.deselect()
        self.tool = tool
        self.bar.sync()
        self.update_cursor(self.mouse or QPointF(-100, -100))

    def set_color(self, i):
        self.ctl.set_color_index(i)
        if self.editing is not None:
            self.editing.color = QColor(self.ctl.color)
            self.editing._path = None
        self.bar.sync()
        self.update()

    def undo(self):
        self.finish_text()
        if self.hist.undo():
            self.ctl.recognizer.discard_obsolete()
            if self.selected not in self.items:
                self.selected = None
            self.touch()

    def redo(self):
        self.finish_text()
        if self.hist.redo():
            self.touch()

    def copy(self):
        self.finish_text()
        if self.sel is not None and self.mode is None:
            self.ctl.finish_snip(self, save=False)

    def save(self):
        self.finish_text()
        if self.sel is not None and self.mode is None:
            self.ctl.finish_snip(self, save=True)

    def pixel_selection(self, sel):
        sx, sy = self.shot.width() / self.width(), self.shot.height() / self.height()
        left, top = round(sel.left() * sx), round(sel.top() * sy)
        return QRect(left, top, max(1, round(sel.right() * sx) - left),
                     max(1, round(sel.bottom() * sy) - top)).intersected(self.shot.rect())

    def export(self):
        region = self.pixel_selection(self.sel)
        out = QPixmap(region.size())
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.drawPixmap(out.rect(), self.shot, region)
        p.translate(-region.x(), -region.y())
        p.scale(self.shot.width() / self.width(), self.shot.height() / self.height())
        p.setRenderHint(QPainter.Antialiasing)
        for it in self.items:
            it.paint(p)
        p.end()
        return out

    def update_cursor(self, pos):
        text_shape = (self.text_cursor(pos) if self.tool == "texto"
                      else self.shape_cursor(pos) if self.tool in FUNNELS else None)
        if text_shape is not None:
            self.setCursor(text_shape)
            return
        h = self.handle_at(pos) if self.sel is not None else None
        if h:
            shapes = {"l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor, "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
                      "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor,
                      "bl": Qt.SizeBDiagCursor}
            self.setCursor(shapes[h])
        elif self.sel is not None and self.tool is None and self.sel.contains(pos):
            self.setCursor(Qt.SizeAllCursor)
        elif self.tool == "texto":
            self.setCursor(Qt.IBeamCursor)
        else:
            self.setCursor(Qt.CrossCursor)

    # --- pintura

    def paintEvent(self, e):
        p = QPainter(self)
        p.drawPixmap(QRectF(self.rect()), self.shot, QRectF(self.shot.rect()))
        p.setRenderHint(QPainter.Antialiasing)
        dim = QColor(0, 0, 0, 115)
        sel = self.cross_preview if self.cross_preview is not None else self.sel
        if sel is not None and sel.width() >= 1 and sel.height() >= 1:
            path = QPainterPath()
            path.setFillRule(Qt.OddEvenFill)
            path.addRect(QRectF(self.rect()))
            path.addRect(sel)
            for it in self.items:
                it.paint(p)
            if self.cur:
                self.cur.paint(p)
            # Tudo que ficar na sombra será cortado, inclusive a parte externa das anotações.
            p.fillPath(path, dim)
            self.paint_editing(p)
            self.paint_selection(p)
            if self.tool == "texto":
                self.paint_slot_hint(p)
            p.setPen(QPen(QColor("#00ADEF"), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRect(sel)
            if self.mode != "nova" and self.cross_preview is None:
                p.setPen(QPen(QColor("#FFFFFF"), 1))
                p.setBrush(QColor("#00ADEF"))
                for pt in self.handles().values():
                    p.drawRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8))
            pixels = self.ctl.cross_rect if self.cross_preview is not None else self.pixel_selection(sel)
            label = f"{pixels.width()} × {pixels.height()}"
            p.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
            w = p.fontMetrics().horizontalAdvance(label) + 12
            y = sel.top() - 24 if sel.top() > 30 else sel.top() + 4
            box = QRectF(sel.left(), y, w, 20)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 20, 24, 220))
            p.drawRoundedRect(box, 4, 4)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(box, Qt.AlignCenter, label)
        else:
            p.fillRect(self.rect(), dim)
            if self.mouse is not None:
                p.setPen(QPen(QColor(255, 255, 255, 90), 1))
                p.drawLine(QPointF(self.mouse.x(), 0), QPointF(self.mouse.x(), self.height()))
                p.drawLine(QPointF(0, self.mouse.y()), QPointF(self.width(), self.mouse.y()))
            hint = ("Arraste para selecionar; depois ajuste as bordas, anote e copie com Ctrl+C  ·  "
                    "Esc ou botão direito cancela")
            p.setFont(QFont("Segoe UI", 11, QFont.DemiBold))
            w = p.fontMetrics().horizontalAdvance(hint) + 28
            box = QRectF((self.width() - w) / 2, 24, w, 34)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 20, 24, 225))
            p.drawRoundedRect(box, 8, 8)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(box, Qt.AlignCenter, hint)

    # --- mouse e teclado

    def mousePressEvent(self, e):
        pos = e.position()
        if e.button() == Qt.RightButton:
            if self.sel is None:
                self.ctl.cancel_snip()
            else:
                self.mode = "desenho"
                self.start_erase(pos)
            return
        if e.button() != Qt.LeftButton:
            return
        self.press = pos
        handle = self.handle_at(pos) if self.sel is not None else None
        if self.tool == "texto" and self.text_cursor(pos) is not None:
            handle = None  # a alça do texto em edição ganha da borda da seleção
        if self.tool in FUNNELS and (self.shape_handle_at(pos) or self.funnel_at(pos) is not None):
            handle = None  # e a do funil selecionado também
        if handle:
            self.finish_text()
            self.mode, self.handle, self.sel0 = "redim", handle, QRectF(self.sel)
        elif self.sel is not None and self.tool is not None:
            self.mode = "desenho"
            self.start_draw(pos, self.tool)
        elif self.sel is not None and self.sel.contains(pos):
            self.mode, self.sel0 = "mover", QRectF(self.sel)
        else:
            self.finish_text()
            self.mode, self.sel = "nova", QRectF(pos, pos)
            self.bar.hide()
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        self.mouse = pos
        if self.mode == "nova":
            self.sel = QRectF(self.press, pos).normalized().intersected(self.selection_bounds())
            self.ctl.update_cross_selection(self, e)
        elif self.mode == "redim":
            self.resize_sel(pos)
            self.place_bar()
        elif self.mode == "mover":
            d = pos - self.press
            r = QRectF(self.sel0).translated(d)
            bounds = self.selection_bounds()
            r.moveLeft(max(bounds.left(), min(r.left(), bounds.right() - r.width())))
            r.moveTop(max(bounds.top(), min(r.top(), bounds.bottom() - r.height())))
            self.sel = r
            self.place_bar()
        elif self.mode == "desenho":
            self.move_draw(pos, e.modifiers())
            return
        else:
            self.update_cursor(pos)
            if self.tool == "texto":
                self.update_hover_slot(pos)
            if self.sel is not None:
                return
        self.update()

    def mouseReleaseEvent(self, e):
        mode, self.mode = self.mode, None
        if mode == "nova":
            self.ctl.update_cross_selection(self, e)
            if self.ctl.finish_cross_selection():
                return
        if mode == "desenho":
            self.end_draw(e.position())
        elif mode == "nova" and (self.sel is None or self.sel.width() < 4 or self.sel.height() < 4):
            self.sel = None
        self.place_bar()
        self.update_cursor(e.position())
        self.update()

    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        if self.wheel_text(step):
            return
        if self.cur is not None and self.cur.tool in FUNNELS:
            self.cur.stages = max(2, min(7, self.cur.stages + step))
            self.cur._path = None
            self.ctl.set_funnel_stages(self.cur.stages)
            self.update()
        elif self.tool in FUNNELS and self.wheel_shape(step):
            pass
        else:
            self.ctl.set_width(self.ctl.width + step)
            QToolTip.showText(QCursor.pos(), f"Espessura {self.ctl.width}", self)

    def keyPressEvent(self, e):
        if self.text_key(e):
            return
        k, mods = e.key(), e.modifiers()
        if k == Qt.Key_Escape:
            self.ctl.cancel_snip()
        elif mods & Qt.ControlModifier:
            if k == Qt.Key_C:
                self.copy()
            elif k == Qt.Key_S:
                self.save()
            elif k == Qt.Key_Y or (k == Qt.Key_Z and mods & Qt.ShiftModifier):
                self.redo()
            elif k == Qt.Key_Z:
                self.undo()
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            self.copy()
        elif k == Qt.Key_Delete:
            self.delete_selected()
        elif self.sel is not None:
            tools = {Qt.Key_P: "caneta", Qt.Key_M: "marca", Qt.Key_A: "seta", Qt.Key_L: "linha",
                     Qt.Key_R: "retangulo", Qt.Key_O: "elipse", Qt.Key_T: "texto", Qt.Key_H: "escrita",
                     Qt.Key_E: "borracha", Qt.Key_V: None, Qt.Key_N: "passo", Qt.Key_X: "tarja"}
            if k == Qt.Key_U:
                self.set_tool("funil_vazado" if mods & Qt.ShiftModifier else "funil")
            elif k in tools:
                self.set_tool(tools[k])
            elif k in (Qt.Key_BracketLeft, Qt.Key_Minus, Qt.Key_BracketRight, Qt.Key_Plus, Qt.Key_Equal):
                step = -1 if k in (Qt.Key_BracketLeft, Qt.Key_Minus) else 1
                self.ctl.set_width(self.ctl.width + step)
                QToolTip.showText(QCursor.pos(), f"Espessura {self.ctl.width}", self)
            elif Qt.Key_1 <= k <= Qt.Key_9:
                self.set_color(k - Qt.Key_1)


# ---------------------------------------------------------------- barra de ferramentas e bolinha

class Toolbar(QWidget):
    TOOLS = ["mouse", "caneta", "marca", "borracha", "laser", "escrita", "texto",
             "linha", "seta", "retangulo", "elipse", "funil", "funil_vazado"]

    def __init__(self, ctl):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowDoesNotAcceptFocus)
        self.ctl = ctl
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_AlwaysShowToolTips)  # sem isto a dica não aparece em janela sem foco
        self.setWindowTitle("Caneta: barra")
        self.drag = None
        self.named = {}
        self.orientation = "horizontal"
        self.frame = QFrame(self)
        self.frame.setObjectName("painel")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.frame)
        self.grid = QGridLayout(self.frame)
        self.grid.setContentsMargins(8, 5, 8, 5)
        self.grid.setSpacing(2)
        self.grip = QLabel("⋮⋮")
        self.grip.setObjectName("grip")
        self.grip.setAlignment(Qt.AlignCenter)
        self.grip.setToolTip("<b>Arraste para mover a barra</b><br>Encostada na lateral da tela, ela fica em pé"
                             "<br>Duplo clique: alterna deitada e em pé")
        self.named["grip"] = self.grip
        self.seps = []

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.tool_buttons = {}
        for i, name in enumerate(self.TOOLS):
            b = tool_button(name, "", checkable=True)
            self.group.addButton(b, i)
            self.tool_buttons[name] = b
        self.group.idClicked.connect(lambda i: ctl.select_tool(self.TOOLS[i]))
        for name in FUNNELS:
            ctl.attach_funnel_menu(self.tool_buttons[name], name, select=ctl.select_tool)

        self.colors = QButtonGroup(self)
        self.colors.setExclusive(True)
        color_widgets = []
        for i, c in enumerate(ctl.cfg["cores"]):
            b = ColorButton(c, f"<b>Cor {i + 1}</b><br>Com a caneta ligada: tecla <b>{i + 1}</b>")
            self.colors.addButton(b, i)
            self.named[f"cor{i + 1}"] = b
            color_widgets.append(b)
        self.colors.idClicked.connect(ctl.set_color_index)

        minus = self.text_button("−", "<b>Mais fina</b><br>Tecla <b>[</b> ou roda do mouse",
                                 lambda: ctl.set_width(ctl.width - 1))
        self.size_label = QLabel()
        self.size_label.setObjectName("tam")
        self.size_label.setToolTip("Espessura do traço")
        plus = self.text_button("+", "<b>Mais grossa</b><br>Tecla <b>]</b> ou roda do mouse",
                                lambda: ctl.set_width(ctl.width + 1))
        self.named["menos"], self.named["mais"] = minus, plus

        self.btn_fade = tool_button("some", "", checkable=True)
        self.btn_fade.clicked.connect(ctl.toggle_fading)
        self.btn_white = tool_button("branco", "", checkable=True)
        self.btn_white.clicked.connect(lambda: ctl.toggle_board("branco"))
        self.btn_black = tool_button("preto", "", checkable=True)
        self.btn_black.clicked.connect(lambda: ctl.toggle_board("preto"))
        for name, w in (("some", self.btn_fade), ("branco", self.btn_white), ("preto", self.btn_black)):
            self.named[name] = w

        self.action_keys = {"desfazer": "desfazer", "limpar": "limpar", "recorte": "recorte",
                            "captura": "captura", "config": "configuracoes", "minimizar": "barra"}
        action_widgets = []
        for kind, fn in (("desfazer", ctl.undo), ("refazer", ctl.redo), ("limpar", ctl.clear),
                         ("recorte", ctl.start_snip), ("captura", ctl.capture),
                         ("tutorial", ctl.gravar_tutorial), ("config", ctl.open_settings),
                         ("minimizar", ctl.collapse_toolbar)):
            b = tool_button(kind, "")
            b.clicked.connect(fn)
            self.named[kind] = b
            action_widgets.append(b)
        self.named.update(self.tool_buttons)
        self.named["tutorial"].setObjectName("tutorial")
        self.named["tutorial"].setText("Gravar tutorial")
        tb = self.tool_buttons
        self.groups = [
            [tb[n] for n in self.TOOLS[:7]],
            [tb[n] for n in self.TOOLS[7:]],
            color_widgets,
            [minus, self.size_label, plus],
            [self.btn_fade, self.btn_white, self.btn_black],
            action_widgets,
        ]
        self.setStyleSheet(BAR_STYLE)
        self.tips = HoverTips(self)
        self.tips.watch(list(self.named.values()) + [self.size_label])
        self.relayout(ctl.cfg.get("barra_orientacao", "horizontal"))
        self.update_tips()
        self.sync()

    def relayout(self, orientation):
        """Deitada: uma linha só. Em pé (encostada na lateral): duas colunas, para caber na altura."""
        self.orientation = "vertical" if orientation == "vertical" else "horizontal"
        while self.grid.count():
            self.grid.takeAt(0)
        for s in self.seps:
            s.deleteLater()
        self.seps = []
        vertical = self.orientation == "vertical"
        mostrar_nome = not vertical and min(t.availableGeometry().width() for t in self.ctl.app.screens()) >= 1400
        self.named["tutorial"].setToolButtonStyle(Qt.ToolButtonTextBesideIcon if mostrar_nome else Qt.ToolButtonIconOnly)
        self.grip.setText("⋯⋯" if vertical else "⋮⋮")
        if vertical:
            self.grid.addWidget(self.grip, 0, 0, 1, 2)
            row = 1
            for gi, group in enumerate(self.groups):
                if gi:
                    s = QFrame()
                    s.setObjectName("seph")
                    self.seps.append(s)
                    self.grid.addWidget(s, row, 0, 1, 2)
                    row += 1
                if self.size_label in group:  # − e + lado a lado, o número embaixo
                    self.grid.addWidget(group[0], row, 0, Qt.AlignCenter)
                    self.grid.addWidget(group[2], row, 1, Qt.AlignCenter)
                    self.grid.addWidget(group[1], row + 1, 0, 1, 2, Qt.AlignCenter)
                    row += 2
                    continue
                for i, w in enumerate(group):
                    self.grid.addWidget(w, row + i // 2, i % 2, Qt.AlignCenter)
                row += (len(group) + 1) // 2
        else:
            self.grid.addWidget(self.grip, 0, 0)
            col = 1
            for gi, group in enumerate(self.groups):
                if gi:
                    s = separator()
                    self.seps.append(s)
                    self.grid.addWidget(s, 0, col)
                    col += 1
                for w in group:
                    self.grid.addWidget(w, 0, col, Qt.AlignCenter)
                    col += 1
        for w in self.seps + [self.grip]:
            w.ensurePolished()  # margens do estilo valem já no cálculo do tamanho
        self.grid.activate()
        self.layout().activate()
        self.frame.adjustSize()
        self.resize(self.sizeHint())  # já com o tamanho novo, para a posição caber na tela

    def mouseDoubleClickEvent(self, e):
        if self.childAt(e.position().toPoint()) in (self.grip, self.frame, None):
            self.ctl.set_toolbar_orientation("horizontal" if self.orientation == "vertical" else "vertical")

    def update_tips(self):
        cfg = self.ctl.cfg
        for name, b in self.tool_buttons.items():
            if name == "mouse":
                hk = nice(cfg["atalhos"].get("alternar")) or "sem atalho"
                b.setToolTip("<b>Mouse</b>: volta a clicar nas janelas; os desenhos ficam<br>"
                             f"Liga e desliga a caneta: <b>{hk}</b><br>Com a caneta ligada: <b>Esc</b>")
            else:
                b.setToolTip(action_tip(cfg, name))
        self.btn_fade.setToolTip(action_tip(cfg, "tinta_que_some"))
        self.btn_white.setToolTip(action_tip(cfg, "quadro_branco"))
        self.btn_black.setToolTip(action_tip(cfg, "quadro_negro"))
        for kind, key in self.action_keys.items():
            self.named[kind].setToolTip(action_tip(cfg, key))
        self.named["tutorial"].setAccessibleName("Gravar tutorial")
        self.named["tutorial"].setToolTip("<b>Gravar tutorial</b><br>Escolher uma janela ou área no Mostra Aí")
        self.named["refazer"].setToolTip("<b>Refazer</b>: refaz o que foi desfeito<br>"
                                         "Com a caneta ligada: <b>Ctrl+Y</b>")

    def text_button(self, text, tip, fn):
        b = QToolButton()
        b.setObjectName("txt")
        b.setText(text)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(fn)
        return b

    def sync(self):
        ctl = self.ctl
        current = ctl.tool if ctl.draw else "mouse"
        self.tool_buttons[current].setChecked(True)
        cores = [c.upper() for c in ctl.cfg["cores"]]
        if ctl.color.upper() in cores:
            self.colors.button(cores.index(ctl.color.upper())).setChecked(True)
        else:
            self.colors.setExclusive(False)
            for b in self.colors.buttons():
                b.setChecked(False)
            self.colors.setExclusive(True)
        self.size_label.setText(str(ctl.width))
        self.btn_fade.setChecked(ctl.fading)
        self.btn_white.setChecked(ctl.board == "branco")
        self.btn_black.setChecked(ctl.board == "preto")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, e):
        if self.drag is not None:
            self.drag = None
            self.ctl.toolbar_dropped(e.globalPosition().toPoint())


class Bubble(QWidget):
    """A mesma janela sem foco serve de bolinha livre ou de aba presa à lateral."""

    SIZE = 46
    TAB_WIDTH, TAB_HEIGHT = 12, 40
    FREE_TIP = ("<b>Caneta</b><br>Clique para abrir a barra<br>Arraste para mover"
                "<br>Botão direito para minimizar no canto")

    def __init__(self, ctl):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowDoesNotAcceptFocus)
        self.ctl = ctl
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_AlwaysShowToolTips)
        self.setWindowTitle("Caneta: bolinha")
        self.resize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(self.FREE_TIP)
        self.press = None
        self.moved = False
        self.slide = QPropertyAnimation(self, b"geometry", self)
        self.slide.setDuration(140)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)

    @property
    def docked(self):
        return self.ctl.cfg["barra_recolhida"] == "aba"

    @staticmethod
    def tab_rect(area, corner, width):
        # Reserva os botões de janela no topo e o fim da barra de rolagem embaixo.
        height = min(Bubble.TAB_HEIGHT, area.height())
        width = min(width, area.width())
        left = area.left() if corner.endswith("esquerdo") else area.right() - width + 1
        last = area.bottom() - height + 1
        top = (min(area.top() + 52, last) if corner.startswith("superior")
               else max(area.top(), last - 24))
        return QRect(left, top, width, height)

    def tab_target(self, expanded=False):
        cfg = self.ctl.cfg
        screen = next((s for s in self.ctl.app.screens() if s.name() == cfg["aba_monitor"]), None)
        screen = screen or self.ctl.app.primaryScreen()
        return self.tab_rect(screen.availableGeometry(), cfg["aba_canto"],
                             self.SIZE if expanded else self.TAB_WIDTH)

    def place(self):
        self.slide.stop()
        self.press = None
        if self.docked:
            self.setToolTip("<b>Caneta</b><br>Clique para abrir a barra<br>Arraste até outro canto"
                            "<br>Botão direito para voltar à bolinha")
            self.setGeometry(self.tab_target())
        else:
            self.setToolTip(self.FREE_TIP)
            self.resize(self.SIZE, self.SIZE)
            self.move(self.ctl.bubble_home())
        self.update()

    def reveal(self, expanded):
        if not self.docked or self.press or not self.isVisible() or not self.isEnabled():
            return
        self.slide.stop()
        self.slide.setStartValue(self.geometry())
        self.slide.setEndValue(self.tab_target(expanded))
        self.slide.start()

    def enterEvent(self, e):
        self.reveal(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.reveal(False)
        super().leaveEvent(e)

    def hideEvent(self, e):
        self.slide.stop()
        self.press = None
        super().hideEvent(e)

    def paint_tab(self, p):
        ctl = self.ctl
        left = ctl.cfg["aba_canto"].endswith("esquerdo")
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(212, 224, 243, 175), 1))
        p.setBrush(QColor(21, 29, 43, 238 if w > self.TAB_WIDTH else 195))
        p.drawRoundedRect(QRectF(-9 if left else 0.5, 0.5, w + 8.5, h - 1), 8, 8)
        x = w - 6 if left else 6
        p.setPen(QPen(QColor(ctl.color if ctl.draw else "#99CFEC"), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, 11), QPointF(x, h - 11))
        if w > self.TAB_WIDTH:
            p.setClipRect(QRect(0 if left else self.TAB_WIDTH, 0, w - self.TAB_WIDTH, h))
            tool = ctl.tool if ctl.draw else "caneta"
            badge = ctl.funnel_stages if tool in FUNNELS else None
            p.drawPixmap(QRect(w - 43 if left else 15, (h - 28) // 2, 28, 28),
                         make_icon_pixmap(tool, 56, badge))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ctl = self.ctl
        if self.docked:
            self.paint_tab(p)
            p.end()
            return
        if not ctl.draw:
            p.drawPixmap(0, 0, make_icon_pixmap("app", self.SIZE))
            return
        # Duas bordas neutras mantêm o anel legível com tinta branca ou preta.
        center = QPointF(self.SIZE / 2, self.SIZE / 2)
        stroke = min(6.0, 2.0 + math.sqrt(ctl.width) / 1.5)
        radius = self.SIZE / 2 - 2 - stroke / 2
        p.setPen(QPen(QColor("#DCE9F5"), stroke + 2))
        p.setBrush(QColor("#151B26"))
        p.drawEllipse(center, radius, radius)
        p.setPen(QPen(QColor(ctl.color), stroke))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(center, radius, radius)
        badge = ctl.funnel_stages if ctl.tool in FUNNELS else None
        p.drawPixmap(QRect(9, 9, 28, 28), make_icon_pixmap(ctl.tool, 56, badge))
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.slide.stop()
            self.press = (e.globalPosition().toPoint(), self.pos())
            self.moved = False

    def mouseMoveEvent(self, e):
        if self.press:
            delta = e.globalPosition().toPoint() - self.press[0]
            if self.moved or abs(delta.x()) + abs(delta.y()) > 4:
                self.moved = True
                self.move(self.press[1] + delta)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self.press:
            return
        self.press = None
        if self.moved:
            if self.docked:
                self.ctl.dock_at(e.globalPosition().toPoint())
            else:
                self.ctl.remember_bubble_pos(self.pos())
        else:
            self.ctl.expand_toolbar()

    def contextMenuEvent(self, e):
        self.ctl.menu.popup(e.globalPos())


# ---------------------------------------------------------------- aviso de captura

NOTICE_FLAGS = (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)


class CaptureFlash(QWidget):
    """Piscada branca sobre a tela capturada, como o obturador de uma câmera. Não pega clique nem foco."""

    def __init__(self, geometry):
        super().__init__(None, NOTICE_FLAGS | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Caneta: piscada")
        self.setGeometry(geometry)
        self.anim = QPropertyAnimation(self, b"windowOpacity", self)
        self.anim.setDuration(380)
        self.anim.setStartValue(0.55)
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.finished.connect(self.close)

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), Qt.white)

    def run(self):
        self.setWindowOpacity(0.55)
        self.show()
        topmost_no_activate(int(self.winId()))
        self.anim.start()


class CaptureToast(QWidget):
    """Cartão no canto da tela com a miniatura do que foi capturado. Sobe, fica uns segundos e some;
    com o mouse em cima, espera. Clique abre a imagem salva; botão direito fecha."""

    W, H = 360, 100
    THUMB = QSize(136, 76)
    STAY_MS = 3200

    def __init__(self, shot, title, lines, path, screen):
        super().__init__(None, NOTICE_FLAGS)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Caneta: aviso de captura")
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor if path else Qt.ArrowCursor)
        self.title, self.lines, self.path = title, lines, path
        self.setScreen(screen)
        dpr = screen.devicePixelRatio()
        self.thumb = shot.scaled(self.THUMB * dpr, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.thumb.setDevicePixelRatio(dpr)
        area = screen.availableGeometry()
        self.home = QPoint(area.right() - self.W - 18, area.bottom() - self.H - 18)
        self.leaving = False
        self.stay = QTimer(self)
        self.stay.setSingleShot(True)
        self.stay.setInterval(self.STAY_MS)
        self.stay.timeout.connect(self.leave)
        self.slide = QPropertyAnimation(self, b"pos", self)
        self.slide.setDuration(280)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)
        self.fade = QPropertyAnimation(self, b"windowOpacity", self)

    def run(self):
        self.setWindowOpacity(0.0)
        self.move(self.home + QPoint(0, 28))
        self.show()
        topmost_no_activate(int(self.winId()))
        self.slide.setStartValue(self.pos())
        self.slide.setEndValue(self.home)
        self.slide.start()
        self.fade.setDuration(220)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.start()
        self.stay.start()

    def leave(self):
        if self.leaving:
            return
        self.leaving = True
        self.stay.stop()
        self.slide.stop()
        self.fade.stop()
        self.fade.setDuration(260)
        self.fade.setStartValue(self.windowOpacity())
        self.fade.setEndValue(0.0)
        self.fade.finished.connect(self.close)
        self.fade.start()

    def enterEvent(self, e):
        if not self.leaving:
            self.stay.stop()

    def leaveEvent(self, e):
        if not self.leaving:
            self.stay.start()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.path and Path(self.path).exists():
            os.startfile(self.path)
        self.leave()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(255, 255, 255, 38), 1))
        p.setBrush(QColor(26, 30, 38, 242))
        p.drawRoundedRect(card, 14, 14)
        # miniatura com cantos arredondados, centrada na sua caixa
        box = QRectF(12, (self.H - self.THUMB.height()) / 2, self.THUMB.width(), self.THUMB.height())
        tw, th = self.thumb.width() / self.thumb.devicePixelRatio(), self.thumb.height() / self.thumb.devicePixelRatio()
        img = QRectF(box.x() + (box.width() - tw) / 2, box.y() + (box.height() - th) / 2, tw, th)
        clip = QPainterPath()
        clip.addRoundedRect(img, 6, 6)
        p.save()
        p.setClipPath(clip)
        p.drawPixmap(img, self.thumb, QRectF(self.thumb.rect()))
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(img, 6, 6)
        # selo verde de "feito" e os textos
        x = box.right() + 16
        ok = QRectF(x, 18, 20, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#22c55e"))
        p.drawEllipse(ok)
        p.setPen(QPen(Qt.white, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(ok.x() + 5.5, ok.y() + 10.5), QPointF(ok.x() + 9, ok.y() + 14),
                                  QPointF(ok.x() + 15, ok.y() + 6.5)]))
        width = self.W - x - 14
        f = QFont("Segoe UI", 11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(Qt.white)
        p.drawText(QRectF(x + 28, 14, width - 28, 28), Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetricsF(f).elidedText(self.title, Qt.ElideRight, width - 28))
        f = QFont("Segoe UI", 9)
        p.setFont(f)
        p.setPen(QColor(190, 198, 210))
        fm = QFontMetricsF(f)
        for i, line in enumerate(self.lines):
            p.drawText(QRectF(x, 48 + 19 * i, width, 18), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(line, Qt.ElideRight, width))


# ---------------------------------------------------------------- configurações

HOLD_CHOICES = [("Ctrl direito", "rctrl"), ("Alt direito", "ralt"), ("Caps Lock", "capslock"), ("F8", "f8"),
                ("Botão lateral do mouse (voltar)", "xbutton1"), ("Botão lateral do mouse (avançar)", "xbutton2"),
                ("Nenhuma", "")]
# letras à mão: as do Windows e as livres do Google Fonts que vêm em fontes/ (OFL e Apache, com acentos;
# Shadows Into Light ficou de fora por não ter ã, ç, é; Gabriola por ser caligráfica). Segoe UI é a reta.
HANDWRITING_FONTS = ["Ink Free", "Caveat", "Patrick Hand", "Kalam", "Indie Flower", "Architects Daughter",
                     "Gochi Hand", "Permanent Marker", "Segoe Print", "Segoe Script", "Comic Sans MS", "Segoe UI"]
FONTS_DIR = Path(__file__).resolve().with_name("fontes")
FONT_SAMPLE = "Conversão 20% · reunião, já!"


def load_bundled_fonts():
    for f in sorted(FONTS_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))


def available_fonts():
    fams = set(QFontDatabase.families())
    return [f for f in HANDWRITING_FONTS if f in fams]


def font_combo(current):
    """Lista de fontes em que cada nome aparece escrito na própria fonte."""
    box = QComboBox()
    for fam in available_fonts():
        box.addItem(fam, fam)
        f = QFont(fam)
        f.setPixelSize(19)
        box.setItemData(box.count() - 1, f, Qt.FontRole)
    i = box.findData(current)
    box.setCurrentIndex(max(0, i))
    box.setMinimumHeight(34)
    return box


class HotkeyField(QPushButton):
    """Clique e aperte a combinação. Esc cancela; Delete apaga."""

    def __init__(self, dialog, value):
        super().__init__()
        self.dialog, self.value, self.capturing = dialog, value, False
        self.setMinimumWidth(170)
        self.setFocusPolicy(Qt.StrongFocus)
        self.clicked.connect(self.start)
        self.refresh()

    def refresh(self):
        self.setText("Aperte o atalho…" if self.capturing else (nice(self.value) or "nenhum"))
        self.setProperty("gravando", self.capturing)
        self.style().unpolish(self)
        self.style().polish(self)

    def start(self):
        if self.dialog.active and self.dialog.active is not self:
            self.dialog.active.stop()
        self.capturing = True
        self.dialog.active = self
        self.setFocus()
        self.refresh()

    def stop(self):
        self.capturing = False
        if self.dialog.active is self:
            self.dialog.active = None
        self.refresh()

    def set_value(self, value):
        self.value = value
        self.stop()
        self.dialog.check_conflicts()

    def keyPressEvent(self, e):
        if not self.capturing:
            super().keyPressEvent(e)
            return
        k, mods = e.key(), e.modifiers()
        if k in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr):
            return
        if k == Qt.Key_Escape and not mods:
            self.stop()
            return
        if k in (Qt.Key_Delete, Qt.Key_Backspace) and not mods:
            self.set_value("")
            return
        name = VK_NAME.get(e.nativeVirtualKey())
        if not name or name in ("lctrl", "rctrl", "lshift", "rshift", "lalt", "ralt"):
            return
        parts = [n for n, m in (("ctrl", Qt.ControlModifier), ("shift", Qt.ShiftModifier),
                                ("alt", Qt.AltModifier), ("win", Qt.MetaModifier)) if mods & m]
        self.set_value("+".join(parts + [name]))


class SettingsDialog(QWidget):
    def __init__(self, ctl):
        # sem o botão de minimizar: minimizada, ela sumia e a engrenagem parecia não abrir
        super().__init__(None, Qt.Window | Qt.WindowStaysOnTopHint | Qt.WindowTitleHint
                         | Qt.WindowCloseButtonHint | Qt.CustomizeWindowHint)
        self.ctl = ctl
        self.active = None
        self.setWindowTitle("Caneta: configurações")
        self.setWindowIcon(make_icon("app"))
        # no modo escuro do Windows, os tons do modo claro somem no fundo
        dark = self.palette().window().color().lightness() < 128
        hint_color, desc_color, alert_color = (("#B8B8B8", "#A8A8A8", "#FF8A80") if dark
                                               else ("#666", "#777", "#C62828"))
        self.setStyleSheet("""
            QWidget { font: 10pt 'Segoe UI'; }
            QLabel#titulo { font: 600 13pt 'Segoe UI'; }
            QLabel#dica { color: %s; }
            QLabel#conflito { color: %s; font-weight: 600; }
            QPushButton[gravando="true"] { color: #1F1F1F; background: #FFF3C4; border: 2px solid #F5B400; }
        """ % (hint_color, alert_color))
        cfg = ctl.cfg
        # duas abas: tudo numa página só passa da altura da tela e o Salvar some
        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        page1, page2 = QWidget(), QWidget()
        lay1, lay2 = QVBoxLayout(page1), QVBoxLayout(page2)
        self.tabs.addTab(page1, "Atalhos")
        options_scroll = QScrollArea()
        options_scroll.setWidgetResizable(True)
        options_scroll.setFrameShape(QFrame.NoFrame)
        options_scroll.setWidget(page2)
        self.tabs.addTab(options_scroll, "Opções")
        hint = QLabel("Clique num campo e aperte a combinação (ex.: Ctrl+Shift+2). Esc cancela, Delete apaga. "
                      "O segundo campo é um atalho alternativo para a mesma ação.")
        hint.setObjectName("dica")
        hint.setWordWrap(True)
        lay1.addWidget(hint)
        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 8, 0)
        grid.setVerticalSpacing(4)
        self.fields = {}
        for row, key in enumerate(SETTINGS_ORDER):
            name, desc, _ = ACTIONS[key]
            label = QLabel(f"<b>{name}</b><br><span style='color:{desc_color}'>{desc}</span>")
            label.setWordWrap(True)
            label.setMinimumWidth(300)
            parts = split_parts(cfg["atalhos"].get(key, ""))
            f1 = HotkeyField(self, parts[0] if parts else "")
            f2 = HotkeyField(self, ", ".join(parts[1:]))
            grid.addWidget(label, row, 0)
            grid.addWidget(f1, row, 1)
            grid.addWidget(f2, row, 2)
            self.fields[key] = (f1, f2)
        grid.setColumnStretch(0, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(grid_host)
        self.scroll.setMinimumHeight(100)
        lay1.addWidget(self.scroll, 1)
        self.conflict = QLabel("")
        self.conflict.setObjectName("conflito")
        self.conflict.setWordWrap(True)
        lay1.addWidget(self.conflict)

        opts = QGridLayout()
        opts.addWidget(QLabel("Segurar para desenhar:"), 0, 0)
        self.hold = QComboBox()
        values = [v for _, v in HOLD_CHOICES]
        for label, value in HOLD_CHOICES:
            self.hold.addItem(label, value)
        cur = cfg.get("segurar_para_desenhar") or ""
        self.hold.setCurrentIndex(values.index(cur) if cur in values else 0)
        opts.addWidget(self.hold, 0, 1)
        opts.addWidget(QLabel("Letra bonita, fonte:"), 1, 0)
        self.font_box = font_combo(cfg.get("letra_bonita_fonte") or "Ink Free")
        opts.addWidget(self.font_box, 1, 1)
        opts.addWidget(QLabel("Fonte da ferramenta Texto:"), 2, 0)
        self.text_font = font_combo(cfg.get("fonte_texto") or "Ink Free")
        opts.addWidget(self.text_font, 2, 1)
        self.preview = QLabel()
        self.preview.setObjectName("previa")
        self.preview.setMinimumHeight(52)
        opts.addWidget(QLabel("Prévia:"), 3, 0)
        opts.addWidget(self.preview, 3, 1)
        for box in (self.font_box, self.text_font):
            box.currentIndexChanged.connect(lambda _i, b=box: self.show_preview(b))
        self.show_preview(self.text_font)
        opts.addWidget(QLabel("Letra bonita, converter depois de parar por (s):"), 4, 0)
        self.pause = QDoubleSpinBox()
        self.pause.setRange(0.5, 5.0)
        self.pause.setSingleStep(0.1)
        self.pause.setValue(float(cfg.get("letra_bonita_pausa", 1.2)))
        opts.addWidget(self.pause, 4, 1)
        opts.addWidget(QLabel("Barra:"), 5, 0)
        self.bar_mode = QComboBox()
        for label, value in BAR_MODES:
            self.bar_mode.addItem(label, value)
        modes = [v for _, v in BAR_MODES]
        self.bar_mode.setCurrentIndex(modes.index(cfg.get("barra_modo")) if cfg.get("barra_modo") in modes else 0)
        opts.addWidget(self.bar_mode, 5, 1)
        opts.addWidget(QLabel("Ao recolher a barra"), 6, 0)
        self.collapsed = QComboBox()
        self.collapsed.addItem("Bolinha flutuante", "bolha")
        for corner, title in CORNERS.items():
            self.collapsed.addItem("Aba no canto " + title, corner)
        self.collapsed.setCurrentIndex(self.collapsed.findData(ctl.collapsed_choice()))
        self.collapsed.setToolTip("Arraste a aba para mudar de canto ou de monitor.")
        opts.addWidget(self.collapsed, 6, 1)
        opts.addWidget(QLabel("Etapas do funil:"), 7, 0)
        self.stages = QComboBox()
        for n in range(2, 8):
            self.stages.addItem(f"{n} etapas", n)
        self.stages.setCurrentIndex(ctl.funnel_stages - 2)
        opts.addWidget(self.stages, 7, 1)
        opts.addWidget(QLabel("Tela inteira (PrtSc):"), 8, 0)
        self.monitors = QComboBox()
        self.monitors.addItem("Só o monitor onde está o mouse", "mouse")
        self.monitors.addItem("Todos os monitores numa imagem só", "todos")
        self.monitors.setCurrentIndex(1 if cfg.get("tela_inteira_monitores") == "todos" else 0)
        opts.addWidget(self.monitors, 8, 1)
        opts.addWidget(QLabel("Palavras preferidas da letra bonita:"), 9, 0)
        words_btn = QPushButton(f"Abrir a lista ({len(ctl.vocab.learned)} aprendidas)")
        words_btn.clicked.connect(self.open_words)
        opts.addWidget(words_btn, 9, 1)
        lay2.addLayout(opts)
        self.checks = {}
        for key, label in (("suavizar_traco", "Suavizar o traço (letra e desenho mais limpos no mouse)"),
                           ("moldura_no_modo_desenho", "Moldura colorida quando a caneta está ligada"),
                           ("limpar_ao_voltar_ao_mouse", "Apagar os desenhos ao voltar para o mouse"),
                           ("encaixe_funil", "Texto encaixa nas faixas e nas colunas do funil "
                                             "(Alt ao clicar escreve livre)"),
                           ("tela_inteira_salvar", "Além de copiar, guardar a tela inteira em Imagens\\Caneta"),
                           ("salvar_recortes", "Guardar uma cópia de cada recorte em Imagens\\Caneta\\recortes")):
            c = QCheckBox(label)
            c.setChecked(bool(cfg.get(key)))
            self.checks[key] = c
            lay2.addWidget(c)
        self.autostart = QCheckBox("Abrir a Caneta junto com o Windows")
        self.autostart.setChecked(bool(cfg.get("iniciar_com_windows")))
        lay2.addWidget(self.autostart)
        lay2.addStretch(1)

        buttons = QHBoxLayout()
        self.btn_default = QPushButton("Restaurar atalhos padrão")
        self.btn_default.clicked.connect(self.restore_defaults)
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.clicked.connect(self.close)
        self.btn_save = QPushButton("Salvar")
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.save)
        buttons.addWidget(self.btn_default)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_cancel)
        buttons.addWidget(self.btn_save)
        root.addLayout(buttons)
        self.resize(800, 780)
        ctl.bridge.raw.connect(self.on_raw)

    def on_raw(self, combo):
        if self.active:
            self.active.set_value(combo)

    def show_preview(self, box):
        """Desenha a frase de amostra na fonte escolhida, com a mesma troca de símbolos da tela."""
        it = Item("texto", "#FF0B88", 4, QPointF(4, 4), text=FONT_SAMPLE, family=box.currentData(), px=34)
        r = it.text_rect()
        pm = QPixmap(int(r.width()) + 12, int(r.height()) + 8)
        pm.fill(QColor("#FFFFFF"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        it.paint(p)
        p.end()
        self.preview.setPixmap(pm)

    def open_words(self):
        path = self.ctl.vocab.path
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Palavras da letra bonita: as que estiverem aqui ganham das outras sugestões. "
                            "Uma por linha.\n", encoding="utf-8")
        os.startfile(path)

    def values(self):
        return {key: ", ".join(p for p in (f1.value, f2.value) if p) for key, (f1, f2) in self.fields.items()}

    def check_conflicts(self):
        seen, clashes = {}, []
        for key, text in self.values().items():
            for part in split_parts(text):
                norm = parse_hotkey(part) or part.casefold()
                if norm in seen and seen[norm] != key:
                    clashes.append(f"{nice(part)} ({ACTIONS[seen[norm]][0]} e {ACTIONS[key][0]})")
                seen[norm] = key
        self.conflict.setText(("Atalho repetido, troque um deles: " + "; ".join(clashes)) if clashes else "")
        return not clashes

    def restore_defaults(self):
        for key, (f1, f2) in self.fields.items():
            parts = split_parts(DEFAULT_HOTKEYS.get(key, ""))
            f1.value = parts[0] if parts else ""
            f2.value = ", ".join(parts[1:])
            f1.refresh()
            f2.refresh()
        self.check_conflicts()

    def save(self):
        if not self.check_conflicts():
            self.tabs.setCurrentIndex(0)  # mostra onde está o atalho repetido
            return
        new = {"atalhos": self.values(), "segurar_para_desenhar": self.hold.currentData(),
               "letra_bonita_fonte": self.font_box.currentText(), "letra_bonita_pausa": round(self.pause.value(), 2),
               "barra_modo": self.bar_mode.currentData(), "tela_inteira_monitores": self.monitors.currentData(),
               "fonte_texto": self.text_font.currentText()}
        new.update({k: c.isChecked() for k, c in self.checks.items()})
        self.ctl.set_funnel_stages(self.stages.currentData())
        self.ctl.apply_settings(new, self.autostart.isChecked())
        if self.collapsed.currentData() != self.ctl.collapsed_choice():
            self.ctl.set_collapsed_choice(self.collapsed.currentData())
        self.close()

    def closeEvent(self, e):
        try:
            self.ctl.bridge.raw.disconnect(self.on_raw)
        except (RuntimeError, TypeError):
            pass
        self.ctl.settings_closed()
        super().closeEvent(e)


# ---------------------------------------------------------------- controle

def compose_native(frames, area=None):
    """frames contém pares (origem física do monitor, pixmap nativo)."""
    if area is None:
        area = QRect()
        for origin, frame in frames:
            area = area.united(QRect(origin, frame.size()))
    image = QPixmap(area.size())
    image.fill(Qt.black)
    painter = QPainter(image)
    for origin, frame in frames:
        target = QRect(origin - area.topLeft(), frame.size())
        painter.drawPixmap(target, frame, frame.rect())
    painter.end()
    return image


def save_png(image, folder, prefix):
    """Publica o PNG completo. O destino só é oferecido quando o commit termina."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{prefix}-{datetime.now():%Y%m%d-%H%M%S-%f}.png"
        output = QSaveFile(str(path))
        if not output.open(QIODevice.WriteOnly):
            return None
        if not image.save(output, "PNG"):
            output.cancelWriting()
        return path if output.commit() else None
    except OSError:
        return None


class Controller(QObject):
    def __init__(self, app, state_path=None):
        super().__init__()
        self.app = app
        self.cfg, self.config_warning, self.config_writable = open_preferences()
        self.hist = History()
        self.draw, self.draw_focus = False, False
        self.tool, self.color = "caneta", self.cfg["cor"]
        self.width = int(self.cfg["espessura"])
        self.funnel_stages = max(2, min(7, int(self.cfg.get("etapas_funil", 3))))
        self.fading, self.board, self.ink_visible = False, None, True
        self.prev_fg = None
        self.snips, self.snip_prev = [], None
        self.cross_rect = self.cross_target = None
        self.last_snip = self.last_capture = None
        self.notices = []  # piscada e cartão do último print, fora da próxima captura
        self.settings = None
        self.events = deque(maxlen=80)
        self.word_menu_open = None
        self.funnel_buttons = []  # (botão, ferramenta), para atualizar o número de etapas no ícone
        self.t0 = time.monotonic()
        self.hw_pending, self.hw_warned = {}, False
        self.recognizer = Recognizer()
        self.vocab = Vocab(APP_DIR / "palavras.txt")
        self.hold_vk = VK.get(str(self.cfg.get("segurar_para_desenhar") or "").lower())
        self.hold_active = self.hold_release_pending = False

        self.hw_timer = QTimer(self)
        self.hw_timer.setSingleShot(True)
        self.hw_timer.timeout.connect(self.run_handwriting)
        self.text_px_timer = QTimer(self)  # grava o tamanho do texto quando a alça para de mexer
        self.text_px_timer.setSingleShot(True)
        self.text_px_timer.setInterval(800)
        self.text_px_timer.timeout.connect(self.save)

        self.overlays = [Overlay(self, s) for s in app.screens()]
        for ov in self.overlays:
            ov.show()
        self.screen_timer = QTimer(self)
        self.screen_timer.setSingleShot(True)
        self.screen_timer.setInterval(700)
        self.screen_timer.timeout.connect(self.sync_screens)
        app.screenAdded.connect(self.watch_screen)
        app.screenRemoved.connect(lambda _s: self.screen_timer.start())
        for s in app.screens():
            self.watch_screen(s, start=False)
        self.menu = self.build_menu()
        self.toolbar = Toolbar(self)
        self.bubble = Bubble(self)
        self.toolbar.adjustSize()
        self.toolbar.move(self.bar_home())
        if self.cfg.get("barra_estado") == "bolha":
            self.bubble.place()
            self.bubble.show()
        else:
            self.toolbar.show()

        self.anim = QTimer(self)
        self.anim.setInterval(16)
        self.anim.timeout.connect(self.tick)

        self.tray = QSystemTrayIcon(make_icon("app"), self)
        self.tray.setToolTip("Caneta: modo mouse")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.show()
        if self.config_warning:
            self.tray.showMessage("Caneta", self.config_warning.strip(), QSystemTrayIcon.Warning, 9000)

        self.bridge = Bridge()
        self.bridge.hotkey.connect(self.on_hotkey)
        self.hk = None
        self.start_hotkeys(warn=True)

        self.hold_timer = QTimer(self)
        self.hold_timer.setInterval(25)
        self.hold_timer.timeout.connect(self.poll_hold)
        if self.hold_vk and not private_test_desktop():
            self.hold_timer.start()

        self.state_path = state_path
        if state_path:
            self.state_timer = QTimer(self)
            self.state_timer.setInterval(120)
            self.state_timer.timeout.connect(self.dump_state)
            self.state_timer.start()

    # --- monitores que entram, saem ou mudam (monitor que dorme e acorda também)

    def watch_screen(self, screen, start=True):
        screen.geometryChanged.connect(lambda _g: self.screen_timer.start())
        screen.availableGeometryChanged.connect(self.fit_bubble)
        if start:
            self.screen_timer.start()

    def sync_screens(self):
        """Uma tela de desenho por monitor: mantém a de cada monitor que ficou (com os desenhos),
        cria a dos novos e fecha a dos que saíram."""
        if self.snips:
            self.cancel_snip()
        keep = []
        for s in self.app.screens():
            g = s.geometry()
            ov = next((o for o in self.overlays if o.geometry() == g and o not in keep), None)
            if ov is None:
                ov = Overlay(self, s)
                ov.show()
            keep.append(ov)
        gone = [o for o in self.overlays if o not in keep]
        for o in gone:
            self.hist.done = [a for a in self.hist.done if not self._mentions(a, o)]
            self.hist.undone = [a for a in self.hist.undone if not self._mentions(a, o)]
            self.hw_pending.pop(id(o), None)
            o.hide()
            o.deleteLater()
        self.overlays = keep
        self.recognizer.discard_obsolete()
        for ov in self.overlays:
            ov.apply_mode()
        self.ev(f"monitores: {len(keep)} telas, {len(gone)} fechadas")
        self.fit_toolbar()
        self.fit_bubble()
        self.keep_on_top()

    @staticmethod
    def _mentions(act, surf):
        if act[0] in ("del", "clear"):
            return any(entry[0] is surf for entry in act[1])
        return act[1] is surf

    def ev(self, msg):
        fg = root_of(user32.GetForegroundWindow())
        self.events.append(f"{time.monotonic() - self.t0:7.2f} {msg} | frente={fg} {title_of(fg)[:30]}")

    # --- atalhos globais

    def start_hotkeys(self, warn=False):
        if self.hk:
            self.hk.stop()
        self.hk = HotkeyThread(dict(self.cfg["atalhos"]), self.bridge)
        if private_test_desktop():
            return
        self.hk.start()
        self.hk.ready.wait(2)
        if self.hk.failed and warn:
            self.tray.showMessage("Caneta: atalho ocupado por outro programa",
                                  "Feche o outro programa ou troque o atalho; a Caneta tenta de novo sozinha. "
                                  "Ocupados: " + ", ".join(self.hk.failed), QSystemTrayIcon.Warning, 10000)

    # --- menu, posição e janelas

    def build_menu(self):
        menu = QMenu()
        hk = self.cfg["atalhos"]
        with_key = lambda label, key: f"{label}  ({nice(hk.get(key))})" if hk.get(key) else label
        menu.addAction("Mostrar a barra", self.expand_toolbar)
        self.act_corner = menu.addAction(self.corner_action_text(), self.toggle_corner)
        self.act_draw = QAction(with_key("Desenhar", "alternar"), menu, checkable=True)
        self.act_draw.setChecked(self.draw)
        self.act_draw.triggered.connect(lambda on: self.set_draw(on))
        menu.addAction(self.act_draw)
        menu.addAction(with_key("Recortar a tela", "recorte"), self.start_snip)
        menu.addAction(with_key("Capturar a tela inteira", "captura"), self.capture)
        menu.addAction("Gravar tutorial", self.gravar_tutorial)
        menu.addAction("Limpar tudo", self.clear)
        menu.addSeparator()
        menu.addAction("Configurações (atalhos e opções)", self.open_settings)
        menu.addAction("Abrir pasta das capturas", self.open_captures)
        menu.addAction("Sair", self.app.quit)
        return menu

    def default_pos(self):
        g = self.app.primaryScreen().availableGeometry()
        return QPoint(g.center().x() - self.toolbar.width() // 2, g.top() + 12)

    def clamp(self, pos, size):
        """Mantém a janela inteira dentro de algum monitor."""
        screen = self.app.screenAt(pos + QPoint(10, 10)) or self.app.primaryScreen()
        g = screen.availableGeometry()
        x = max(g.left(), min(pos.x(), g.right() - size.width() + 1))
        y = max(g.top(), min(pos.y(), g.bottom() - size.height() + 1))
        return QPoint(x, y)

    # A barra e a bolinha têm cada uma o seu lugar: mover a bolinha não muda onde a barra reabre
    # (se a barra abrisse onde a bolinha está, com a bolinha na lateral ela iria parar no meio da tela).

    def remember_pos(self, pos):
        """Lugar da barra aberta."""
        self.cfg["barra_pos"] = [pos.x(), pos.y()]
        self.save()

    def remember_bubble_pos(self, pos):
        self.cfg["bolha_pos"] = [pos.x(), pos.y()]
        self.save()

    def bar_home(self):
        start = self.cfg.get("barra_pos")
        self.toolbar.adjustSize()
        return self.clamp(QPoint(*start) if start else self.default_pos(), self.toolbar.size())

    def bubble_home(self):
        start = self.cfg.get("bolha_pos")
        if start:
            pos = QPoint(*start)
        else:  # primeira vez: na ponta direita da barra, onde fica o botão de recolher
            tb = self.toolbar.geometry()
            pos = QPoint(tb.right() - self.bubble.width(), tb.top())
        return self.clamp(pos, self.bubble.size())

    def toolbar_dropped(self, cursor):
        """Soltou a barra: encostada na lateral, fica em pé; no meio da tela, deitada (modo automático)."""
        tb = self.toolbar
        g = (self.app.screenAt(cursor) or self.app.primaryScreen()).availableGeometry()
        side = None
        if cursor.x() - g.left() <= SNAP_DISTANCE:
            side = "esquerda"
        elif g.right() - cursor.x() <= SNAP_DISTANCE:
            side = "direita"
        mode = self.cfg.get("barra_modo", "automatica")
        target = mode if mode in ("horizontal", "vertical") else ("vertical" if side else "horizontal")
        self.set_toolbar_orientation(target, cursor=cursor, side=side)

    def set_toolbar_orientation(self, orientation, cursor=None, side=None):
        tb = self.toolbar
        changed = orientation != tb.orientation
        if changed:
            tb.relayout(orientation)
        self.cfg["barra_orientacao"] = tb.orientation
        pos = tb.pos()
        if cursor is not None and changed:
            pos = cursor - tb.grip.geometry().center() - tb.frame.pos()  # a alça fica embaixo do mouse
        g = (self.app.screenAt(cursor or tb.geometry().center()) or self.app.primaryScreen()).availableGeometry()
        if tb.orientation == "vertical" and side:
            pos = QPoint(g.left() + 4 if side == "esquerda" else g.right() - tb.width() - 3, pos.y())
        tb.move(self.clamp(pos, tb.size()))
        self.remember_pos(tb.pos())
        self.keep_on_top()
        QTimer.singleShot(60, self.fit_toolbar)  # o tamanho final só fecha depois de pintar

    def fit_toolbar(self):
        tb = self.toolbar
        tb.adjustSize()
        pos = self.clamp(tb.pos(), tb.size())
        if pos != tb.pos():
            tb.move(pos)
            self.remember_pos(pos)

    def fit_bubble(self):
        if self.bubble.isVisible() and not self.bubble.press:
            self.bubble.place()

    def collapsed_choice(self):
        return self.cfg["aba_canto"] if self.cfg["barra_recolhida"] == "aba" else "bolha"

    def corner_action_text(self):
        return "Voltar à bolinha flutuante" if self.collapsed_choice() != "bolha" else "Minimizar no canto"

    def toggle_corner(self):
        self.set_collapsed_choice(self.cfg["aba_canto"] if not self.bubble.docked else "bolha")

    def set_collapsed_choice(self, choice, screen=None):
        if choice in CORNERS:
            self.cfg["aba_canto"] = choice
            if screen is None and not self.cfg["aba_monitor"]:
                # Na primeira escolha, acompanhe o monitor da bolinha, mesmo com a barra aberta.
                screen = (self.app.screenAt(self.bubble_home() + QPoint(10, 10))
                          or self.app.primaryScreen())
            if screen is not None:
                self.cfg["aba_monitor"] = screen.name()
        self.cfg["barra_recolhida"] = "aba" if choice in CORNERS else "bolha"
        self.act_corner.setText(self.corner_action_text())
        if self.settings:
            box = self.settings.collapsed
            box.setCurrentIndex(box.findData(self.collapsed_choice()))
        self.collapse_toolbar()

    def dock_at(self, cursor):
        screen = self.app.screenAt(cursor) or self.app.primaryScreen()
        center = screen.availableGeometry().center()
        vertical = "superior" if cursor.y() <= center.y() else "inferior"
        side = "esquerdo" if cursor.x() <= center.x() else "direito"
        self.set_collapsed_choice(f"{vertical}_{side}", screen)

    def collapse_toolbar(self):
        if self.toolbar.isVisible():
            self.remember_pos(self.toolbar.pos())
        self.bubble.place()
        self.toolbar.hide()
        self.bubble.show()
        self.cfg["barra_estado"] = "bolha"
        self.save()
        self.keep_on_top()

    def expand_toolbar(self):
        self.bubble.hide()
        self.toolbar.move(self.bar_home())  # volta para onde a barra estava, não para onde a bolinha está
        self.toolbar.show()
        self.cfg["barra_estado"] = "aberta"
        self.save()
        self.keep_on_top()

    def toggle_toolbar(self):
        if self.toolbar.isVisible():
            self.collapse_toolbar()
        else:
            self.expand_toolbar()

    def keep_on_top(self):
        if self.snips:
            return
        for w in (self.toolbar, self.bubble):
            if w.isVisible():
                topmost_no_activate(int(w.winId()))

    def save(self):
        self.cfg["cor"], self.cfg["espessura"] = self.color, self.width
        self.cfg["etapas_funil"] = self.funnel_stages
        if not self.config_writable:
            return
        try:
            save_config(self.cfg)
        except OSError:
            pass

    def overlay_under_cursor(self):
        pos = QCursor.pos()
        for ov in self.overlays:
            if ov.geometry().contains(pos):
                return ov
        return self.overlays[0]

    def our_hwnds(self):
        hs = {ov.hwnd() for ov in self.overlays}
        hs |= {int(self.toolbar.winId()), int(self.bubble.winId())}
        hs |= {int(w.winId()) for w in self.snips}
        if self.settings:
            hs.add(int(self.settings.winId()))
        return hs

    def outside_foreground(self):
        fg = root_of(user32.GetForegroundWindow())
        return fg if fg and fg not in self.our_hwnds() else None

    def set_autostart(self, on):
        self.cfg["iniciar_com_windows"] = bool(on)
        self.save()
        if os.environ.get("CANETA_DIR"):
            return  # teste: não mexe na inicialização do Windows
        if on and not STARTUP_LNK.exists():
            make_shortcut(STARTUP_LNK, self.icon_file())
        elif not on and STARTUP_LNK.exists():
            STARTUP_LNK.unlink()

    def ensure_shortcuts(self):
        """Menu Iniciar sempre; abrir com o Windows só se a opção estiver ligada."""
        if not MENU_LNK.exists():
            make_shortcut(MENU_LNK, self.icon_file())
        if self.cfg.get("iniciar_com_windows") and not STARTUP_LNK.exists():
            make_shortcut(STARTUP_LNK, self.icon_file())

    def icon_file(self):
        ico = APP_DIR / "caneta.ico"
        if not ico.exists():
            make_icon_pixmap("app", 64).save(str(ico), "ICO")
        return ico

    def open_captures(self):
        out = captures_dir(self.cfg["pasta_capturas"])
        out.mkdir(parents=True, exist_ok=True)
        os.startfile(out)

    # --- configurações

    def open_settings(self):
        if self.draw:
            self.set_draw(False)
        if self.settings is not None:
            try:  # já existe: traz de volta mesmo se o Windows a minimizou (Win+D) ou ela ficou atrás
                self.settings.setWindowState(self.settings.windowState() & ~Qt.WindowMinimized)
                self.settings.showNormal()
            except RuntimeError:  # o objeto morreu sem avisar: cria de novo
                self.settings = None
        if self.settings is None:
            self.hk.paused = True  # atalhos apertados agora só preenchem o campo
            self.settings = SettingsDialog(self)
            screen = self.app.screenAt(QCursor.pos()) or self.app.primaryScreen()
            g = screen.availableGeometry()
            self.settings.resize(min(self.settings.width(), g.width() - 24),
                                 min(self.settings.height(), g.height() - 48))
            self.settings.move(g.center().x() - self.settings.width() // 2,
                               max(g.top(), g.center().y() - self.settings.height() // 2))
            self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()
        force_foreground(int(self.settings.winId()))
        self.ev("configurações abertas")

    def settings_closed(self):
        self.settings = None
        if self.hk:
            self.hk.paused = False

    def apply_settings(self, new, autostart):
        self.cfg.update(new)
        self.save()
        self.set_autostart(autostart)
        self.hold_vk = VK.get(str(self.cfg.get("segurar_para_desenhar") or "").lower())
        if self.hold_vk and not private_test_desktop():
            self.hold_timer.start()
        else:
            self.hold_timer.stop()
        self.start_hotkeys(warn=True)
        self.hk.paused = True  # a tela ainda está aberta até o close() logo depois
        self.toolbar.update_tips()
        if self.cfg.get("barra_modo") in ("horizontal", "vertical"):
            self.set_toolbar_orientation(self.cfg["barra_modo"])
        self.menu = self.build_menu()
        self.tray.setContextMenu(self.menu)
        self.ev("configurações salvas")

    # --- modo desenho

    def finish_texts(self):
        for ov in self.overlays:
            ov.finish_text()

    def gravar_tutorial(self):
        """O gravador vive em outro processo e só começa após a escolha explícita."""
        if self.snips:
            return
        script = Path(__file__).resolve().parent / "mostra-ai" / "mostra_ai.py"
        python = Path(sys.executable).with_name("pythonw.exe")
        if not script.is_file() or not python.is_file():
            self.tray.showMessage("Mostra Aí", "Extraia o ZIP inteiro e execute Instalar.cmd novamente.", QSystemTrayIcon.Warning)
            return
        try:
            subprocess.Popen([str(python), "-B", "-E", "-s", str(script), "--gravar"],
                             cwd=script.parent, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError as erro:
            self.tray.showMessage("Mostra Aí", str(erro), QSystemTrayIcon.Warning)
            return
        self.set_draw(False, preservar=True)

    def set_draw(self, on, focus=True, *, preservar=False):
        if on == self.draw and (not on or focus == self.draw_focus):
            return
        if on:
            self.ink_visible = True
            fg = self.outside_foreground()
            if fg:
                self.prev_fg = fg
        else:
            self.finish_texts()
            for ov in self.overlays:
                ov.cur, ov.erasing, ov.laser_down = None, None, False
                if ov.shape_drag is not None:
                    ov.end_shape_drag()
                ov.deselect()
            self.board = None
            if self.hw_pending:
                self.run_handwriting()
            if not preservar and self.cfg["limpar_ao_voltar_ao_mouse"]:
                self.clear()
        self.ev(f"set_draw on={on} focus={focus} prev={self.prev_fg}")
        self.draw, self.draw_focus = on, (on and focus)
        for ov in self.overlays:
            ov.apply_mode()
        if on:
            for ov in self.overlays:
                ov.raise_()
            if focus:
                ov = self.overlay_under_cursor()
                ov.activateWindow()
                force_foreground(ov.hwnd())
            self.keep_on_top()
            QTimer.singleShot(80, self.keep_on_top)
        else:
            fg = root_of(user32.GetForegroundWindow())
            if self.prev_fg and user32.IsWindow(self.prev_fg) and (not fg or fg in self.our_hwnds()):
                self.ev(f"devolve foco {self.prev_fg}: {force_foreground(self.prev_fg)}")
            self.prev_fg = None
        self.act_draw.setChecked(on)
        self.tray.setIcon(make_icon("app_on" if on else "app"))
        self.tray.setToolTip("Caneta: desenhando" if on else "Caneta: modo mouse")
        self.toolbar.sync()
        self.bubble.update()

    def select_tool(self, name):
        if name == "mouse":
            self.set_draw(False)
            return
        if name != "texto":
            self.finish_texts()
        if name == "escrita":
            self.recognizer.start()  # deixa o reconhecedor pronto antes da primeira palavra
        if name not in FUNNELS:
            for ov in self.overlays:
                ov.deselect()
        self.tool = name
        if not self.draw:
            self.set_draw(True)
        self.refresh_cursor()
        self.toolbar.sync()

    def tool_hotkey(self, name):
        if self.draw and self.tool == name:
            self.set_draw(False)
        else:
            self.select_tool(name)
            if not self.draw_focus:
                self.set_draw(True, focus=True)

    def set_color_index(self, i):
        cores = self.cfg["cores"]
        if 0 <= i < len(cores):
            self.color = cores[i]
            if self.tool in ("borracha", "laser"):
                self.tool = "caneta"
            for ov in self.overlays:
                if ov.editing is not None:
                    ov.editing.color = QColor(self.color)
                    ov.editing._path = None
                    ov.touch()
            self.refresh_cursor()
            for ov in self.overlays:
                ov.update()
            self.toolbar.sync()

    def set_width(self, w):
        self.width = max(1, min(60, int(w)))
        self.refresh_cursor()
        self.toolbar.sync()

    def toggle_fading(self):
        self.fading = not self.fading
        self.toolbar.sync()

    def toggle_board(self, kind):
        self.board = None if self.board == kind else kind
        if self.board and not self.draw:
            self.set_draw(True)
        for ov in self.overlays:
            ov.update()
        self.toolbar.sync()

    def toggle_ink(self):
        self.ink_visible = not self.ink_visible
        if not self.ink_visible:
            self.set_draw(False)
        for ov in self.overlays:
            ov.update()

    def refresh_cursor(self):
        self.bubble.update()
        cur = self.tool_cursor()
        for ov in self.overlays:
            ov.setCursor(cur)

    def tool_cursor(self):
        t = self.tool
        if t in SHAPES:
            return QCursor(Qt.CrossCursor)
        if t == "texto":
            return QCursor(Qt.IBeamCursor)
        if t == "laser":
            d, color, fill = 12, QColor(255, 60, 60), True
        elif t == "borracha":
            d, color, fill = int(max(8.0, self.width * 2.5) * 2), QColor("#FFFFFF"), False
        else:
            d = max(4, (self.width * 4) if t == "marca" else self.width)
            color, fill = QColor(self.color), True
            if t == "marca":
                color.setAlpha(110)
        d = min(d, 120)
        size = d + 6
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(3, 3, d, d)
        p.setPen(QPen(QColor(0, 0, 0, 160), 1.2))
        p.setBrush(color if fill else Qt.NoBrush)
        p.drawEllipse(r)
        if not fill:
            p.setPen(QPen(QColor(255, 255, 255, 220), 1.2))
            p.drawEllipse(r.adjusted(1.2, 1.2, -1.2, -1.2))
        p.end()
        return QCursor(pm, size // 2, size // 2)

    # --- histórico

    def refresh(self):
        for ov in self.overlays:
            if ov.selected is not None and ov.selected not in ov.items:
                ov.selected = None
            ov.touch()

    def undo(self):
        self.finish_texts()
        if self.hist.undo():
            self.recognizer.discard_obsolete()
            self.refresh()

    def redo(self):
        self.finish_texts()
        if self.hist.redo():
            self.refresh()

    def clear(self):
        self.finish_texts()
        snap = []
        for ov in self.overlays:
            keep = [it for it in ov.items if it.expire is None]
            if keep:
                snap.append((ov, keep))
            ov.items, ov.laser = [], []
        if snap:
            self.hist.push(("clear", snap))
        self.hw_pending = {}
        self.recognizer.discard_obsolete()
        self.refresh()

    # --- letra bonita

    def queue_handwriting(self, surf, it):
        self.hw_pending.setdefault(id(surf), (surf, []))[1].append(it)
        self.resume_handwriting_timer()

    def resume_handwriting_timer(self):
        if self.hw_pending:
            self.hw_timer.start(int(float(self.cfg.get("letra_bonita_pausa", 1.2)) * 1000))

    def text_family(self):
        fam = self.cfg.get("fonte_texto") or "Ink Free"
        return fam if fam in QFontDatabase.families() else self.handwriting_family()

    def text_px(self):
        """Tamanho do texto novo: o último ajustado na alça; senão, pela espessura."""
        px = self.cfg.get("tamanho_texto")
        return float(px) if px else 16.0 + self.width * 4

    def remember_text_px(self, px):
        self.cfg["tamanho_texto"] = round(px, 1)
        self.text_px_timer.start()

    def slot_px(self, kind):
        """Último tamanho ajustado para o texto encaixado no funil (fração da altura da faixa)."""
        val = (self.cfg.get("tamanho_texto_funil") or {}).get(kind)
        return float(val) if isinstance(val, (int, float)) and 0.05 <= val <= 3 else None

    def remember_slot_px(self, kind, ratio):
        self.cfg["tamanho_texto_funil"] = {**(self.cfg.get("tamanho_texto_funil") or {}), kind: round(ratio, 3)}
        self.text_px_timer.start()

    def handwriting_family(self):
        fam = self.cfg.get("letra_bonita_fonte") or "Ink Free"
        return fam if fam in QFontDatabase.families() else "Segoe Print"

    # --- etapas do funil

    def attach_funnel_menu(self, button, tool, select):
        """Setinha no botão do funil: escolhe o número de etapas (2 a 7) e já pega a ferramenta."""
        menu = QMenu(button)
        title = menu.addAction("Etapas do funil:")
        title.setEnabled(False)
        for n in range(2, 8):
            act = menu.addAction(f"&{n} etapas")
            act.setCheckable(True)
            act.triggered.connect(lambda _=False, n=n: (self.set_funnel_stages(n), select(tool)))
        menu.aboutToShow.connect(lambda m=menu: [a.setChecked(a.text().startswith(f"&{self.funnel_stages} "))
                                                 for a in m.actions()])
        button.setMenu(menu)
        button.setPopupMode(QToolButton.MenuButtonPopup)
        self.funnel_buttons.append((button, tool))
        button.setIcon(make_icon(tool, badge=self.funnel_stages))

    def set_funnel_stages(self, n):
        self.funnel_stages = max(2, min(7, int(n)))
        self.bubble.update()
        alive = []
        for button, tool in self.funnel_buttons:
            try:
                button.setIcon(make_icon(tool, badge=self.funnel_stages))
                alive.append((button, tool))
            except RuntimeError:  # botão de um recorte já fechado
                pass
        self.funnel_buttons = alive
        self.save()

    def show_word_menu(self, surf, word, global_pos):
        """Sugestões para corrigir a palavra: as do Windows, digitar a certa ou voltar ao traço."""
        menu = QMenu()
        menu.setToolTipsVisible(True)
        title = menu.addAction("Trocar por:")
        title.setEnabled(False)
        for i, cand in enumerate(word.alts[:6], 1):
            act = menu.addAction(f"&{i}  {cand}")
            act.setCheckable(True)
            act.setChecked(cand == word.text)
            act.triggered.connect(lambda _=False, c=cand: surf.set_word(word, c))
        menu.addSeparator()
        menu.addAction("&Digitar a palavra certa…", lambda: surf.edit_word(word))
        olds = self.strokes_of(surf, word)
        if olds:
            menu.addAction("&Voltar ao traço escrito", lambda: self.restore_strokes(surf, word))
        # a referência fica até o próximo menu: soltá-la ao esconder apagava o menu antes da escolha valer
        self.word_menu_open = menu
        menu.popup(global_pos)

    @staticmethod
    def strokes_of(surf, word):
        for act in reversed(surf.hist.done):
            if act[0] == "replace" and act[1] is surf and word in act[3]:
                return act[2]
        return None

    def restore_strokes(self, surf, word):
        olds = self.strokes_of(surf, word)
        if not olds:
            return
        siblings = next(act[3] for act in reversed(surf.hist.done)
                        if act[0] == "replace" and act[1] is surf and word in act[3])
        news = [it for it in siblings if it in surf.items]
        surf.items = [it for it in surf.items if it not in news] + olds
        surf.hist.push(("replace", surf, news, olds))
        surf.touch()

    def run_handwriting(self):
        self.hw_timer.stop()
        pending, self.hw_pending = self.hw_pending, {}
        for surf, items in pending.values():
            items = [it for it in items if it in surf.items]
            if not items:
                continue
            if surf.cur is not None and surf.cur.tool == "escrita":
                self.hw_pending[id(surf)] = (surf, items)  # ainda escrevendo: espera a próxima pausa
                continue
            strokes = [[(p.x(), p.y()) for p in it.pts] for it in items]

            def valid(surf=surf, items=items):
                return (surf in self.overlays or surf in self.snips) and all(it in surf.items for it in items)

            self.recognizer.submit(strokes, valid, lambda words, surf=surf, items=items:
                                   self.apply_handwriting(surf, items, words))

    def apply_handwriting(self, surf, items, words):
        if not words:
            if words is None and not self.hw_warned:
                self.hw_warned = True
                self.tray.showMessage("Caneta: letra bonita indisponível",
                                      "Os traços foram mantidos na tela.", QSystemTrayIcon.Warning, 6000)
            return
        family = self.handwriting_family()
        near = [it for it in surf.items if it.tool == "texto" and it.alts and it.anchor is None
                and it.family == family and "\n" not in it.text]
        area = getattr(surf, "sel", None) or surf.rect()  # no recorte, a borda é a da seleção
        news = text_items_for_words([(self.vocab.pick(cands), rect) for _, rect, cands in words],
                                    items[0].color, family, near, area.right())
        for it, (_, _, cands) in zip(news, words):
            it.alts = cands
        surf.items = [it for it in surf.items if it not in items] + news
        surf.hist.push(("replace", surf, items, news))
        surf.touch()

    # --- animação (tinta que some e laser)

    def ensure_anim(self):
        if not self.anim.isActive():
            self.anim.start()

    def tick(self):
        now, busy = time.monotonic(), False
        for ov in self.overlays:
            changed = False
            if any(it.expire is not None for it in ov.items):
                ov.items = [it for it in ov.items if it.expire is None or it.expire > now]
                busy = changed = True
            if ov.laser:
                ov.laser = [pt for pt in ov.laser if now - pt[1] < LASER_LIFE]
                busy = changed = True
            if ov.laser_down:
                busy = changed = True
            if changed:
                ov.update()
        if not busy:
            self.anim.stop()

    # --- atalhos

    def on_hotkey(self, name):
        self.ev(f"atalho {name}")
        if self.settings:
            return
        if self.snips:
            win = self.app.activeWindow()
            if win not in self.snips:
                win = next((s for s in self.snips if s.sel is not None), None)
            if win is not None and win.sel is not None:
                if name == "desfazer":
                    win.undo()
                elif name in SnipBar.TOOLS:
                    win.set_tool(name)
            return
        if name in TOOL_NAMES:
            self.tool_hotkey(name)
            return
        actions = {
            "alternar": lambda: self.set_draw(not self.draw),
            "mostrar_tinta": self.toggle_ink,
            "tinta_que_some": self.toggle_fading,
            "desfazer": self.undo,
            "limpar": self.clear,
            "quadro_branco": lambda: self.toggle_board("branco"),
            "quadro_negro": lambda: self.toggle_board("preto"),
            "captura": self.capture,
            "recorte": self.start_snip,
            "barra": self.toggle_toolbar,
            "configuracoes": self.open_settings,
        }
        if name in actions:
            actions[name]()

    def poll_hold(self):
        if self.snips:
            return
        down = bool(user32.GetAsyncKeyState(self.hold_vk) & 0x8000)
        if down and not self.hold_active and not self.draw and not self.snips and not self.settings:
            self.hold_active = True
            self.set_draw(True, focus=False)
        elif not down and self.hold_active:
            self.hold_active = False
            if any(ov.busy() for ov in self.overlays):
                self.hold_release_pending = True
            else:
                self.set_draw(False)

    def after_stroke(self):
        if self.hold_release_pending and not any(ov.busy() for ov in self.overlays):
            self.hold_release_pending = False
            self.set_draw(False)

    def on_tray(self, reason):
        if self.snips:
            return
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.expand_toolbar()

    # --- telas capturadas (com a tinta, sem a barra)

    def grab_screens(self):
        own = [ov.hwnd() for ov in self.overlays]
        extra = [int(w.winId()) for w in (self.toolbar, self.bubble, *self.live_notices())]
        excluded = all(user32.SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE) for h in own)
        for h in extra:
            user32.SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE)
        shots = {ov: ov.scr().grabWindow(0) for ov in self.overlays}
        for h in own + extra:
            user32.SetWindowDisplayAffinity(h, WDA_NONE)
        if excluded:
            for ov, shot in shots.items():
                ov.capturing = True
                ink = ov.grab()
                ov.capturing = False
                p = QPainter(shot)
                dpr = shot.devicePixelRatio()
                p.drawPixmap(QRectF(0, 0, shot.width() / dpr, shot.height() / dpr), ink,
                             QRectF(0, 0, ink.width(), ink.height()))
                p.end()
        return shots

    def capture(self, folder=None, ov=None):
        self.finish_texts()
        shots = self.grab_screens()
        if self.cfg.get("tela_inteira_monitores") == "todos" and len(shots) > 1:
            shot = compose_native([(o.physical_origin(), frame) for o, frame in shots.items()])
        else:
            shot = shots[ov or self.overlay_under_cursor()]
            shot.setDevicePixelRatio(1.0)
        QGuiApplication.clipboard().setPixmap(shot)  # sempre vai para a área de transferência
        requested = bool(folder or self.cfg.get("tela_inteira_salvar", True))
        out = captures_dir(folder or self.cfg["pasta_capturas"])
        path = save_png(shot, out, "caneta") if requested else None
        self.last_capture = {"arquivo": str(path) if path else None, "largura": shot.width(), "altura": shot.height()}
        # o balão da bandeja não aparece quando o Windows silencia notificações, e o PrtSc parecia não fazer
        # nada; por isso o aviso é da própria Caneta: piscada na tela e cartão com a miniatura
        every = self.cfg.get("tela_inteira_monitores") == "todos"
        screens = list(shots) if every else [ov or self.overlay_under_cursor()]
        self.notify_capture(shot, "Print copiado", path, [o.geometry() for o in screens],
                            save_failed=requested and path is None)
        return path

    def live_notices(self):
        self.notices = [w for w in self.notices if self.alive_visible(w)]
        return self.notices

    def notify_capture(self, shot, title, path, flash_areas=(), save_failed=False):
        for w in self.live_notices():
            w.close()
        lines = ["Cole com Ctrl+V"]
        if save_failed:
            lines.append("Falha ao salvar o PNG")
        elif path:
            lines.append("Salvo também · clique para abrir")
        self.notices = [CaptureFlash(g) for g in flash_areas]
        self.notices.append(CaptureToast(shot, title, lines, str(path) if path else None,
                                         self.overlay_under_cursor().scr()))
        for w in self.notices:
            w.run()
        self.ev(f"aviso de captura: {title}")

    # --- recorte

    def enable_overlay_controls(self, enabled):
        self.toolbar.setEnabled(enabled)
        if not enabled and self.bubble.isVisible() and self.bubble.docked:
            self.bubble.place()  # não deixa a aba aberta se o mouse sair durante o recorte
        self.bubble.setEnabled(enabled)
        for action in self.menu.actions():
            action.setEnabled(enabled)

    def start_snip(self):
        if self.snips or self.settings:
            return
        self.finish_texts()
        for ov in self.overlays:
            ov.cur, ov.erasing, ov.laser_down = None, None, False
        t = time.monotonic()
        self.snip_prev = root_of(user32.GetForegroundWindow()) or self.prev_fg
        shots = self.grab_screens()
        self.ev(f"recorte: telas capturadas em {1000 * (time.monotonic() - t):.0f} ms")
        self.snips = [SnipWindow(self, ov.geometry(), shots[ov], ov.physical_origin()) for ov in self.overlays]
        self.enable_overlay_controls(False)
        pos = QCursor.pos()
        target = next((w for w in self.snips if w.geometry().contains(pos)), self.snips[0])
        for w in self.snips:
            w.show()
        target.raise_()
        target.activateWindow()
        self.ev(f"recorte aberto, foco: {force_foreground(int(target.winId()))}")

    def update_cross_selection(self, source, event):
        if source.native_rect is None or len(self.snips) < 2:
            return
        scale = source.shot.devicePixelRatio()
        origin = source.native_rect.topLeft()
        start = origin + (source.press * scale).toPoint()
        end = origin + (event.position() * scale).toPoint()
        if event.spontaneous():
            cursor = wintypes.POINT()
            if user32.GetCursorPos(ctypes.byref(cursor)):
                end = QPoint(cursor.x, cursor.y)
        target = next((s for s in self.snips if s.native_rect.contains(end)), None)
        area = QRectF(QPointF(start), QPointF(end)).normalized().toRect()
        if target is source or target is None or area.width() < 4 or area.height() < 4:
            area = None
        elif any(s.items for s in self.snips):
            area = None  # uma seleção que já tem anotações conserva os objetos e o histórico
        else:
            missing = QRegion(area)
            for s in self.snips:
                missing = missing.subtracted(QRegion(s.native_rect))
            if not missing.isEmpty():
                area = None
        if area == self.cross_rect:
            return
        self.cross_rect, self.cross_target = area, target
        for s in self.snips:
            s.cross_preview = None
            if area is not None:
                part = area.intersected(s.native_rect).translated(-s.native_rect.topLeft())
                ratio = s.shot.devicePixelRatio()
                s.cross_preview = QRectF(part.x()/ratio, part.y()/ratio, part.width()/ratio, part.height()/ratio)
                s.bar.hide()
            s.update()

    def finish_cross_selection(self):
        if self.cross_rect is None:
            return False
        target = self.cross_target
        screen = target.screen()
        img = compose_native([(s.native_rect.topLeft(), s.shot) for s in self.snips], self.cross_rect)
        area = screen.availableGeometry().adjusted(8, 8, -8, -8)
        natural = 1 / screen.devicePixelRatio()
        width = min(area.width(), max(round(img.width() * natural) + 24, target.bar.sizeHint().width() + 32))
        target.bar.fit_width(width)
        target.bar.adjustSize()
        tools_height = target.bar.height() + 32
        factor = min(natural, max(1, width - 24) / img.width(),
                     max(1, area.height() - tools_height) / img.height())
        size = QSize(width, min(area.height(), round(img.height() * factor) + tools_height))
        self.close_snips()
        canvas = QPixmap(max(img.width(), round(size.width() / factor)),
                         max(img.height(), round(size.height() / factor)))
        canvas.fill(QColor("#273039"))
        # O conteúdo começa no alto; a faixa reservada abaixo recebe a barra com sua altura real.
        offset = QPoint((canvas.width() - img.width()) // 2, round(8 / factor))
        painter = QPainter(canvas)
        painter.drawPixmap(offset, img)
        painter.end()
        geometry = QRect(QPoint(), size)
        geometry.moveCenter(area.center())
        win = SnipWindow(self, geometry, canvas)
        self.snips = [win]
        self.enable_overlay_controls(False)
        win.setScreen(screen)
        win.setGeometry(geometry)
        sx, sy = win.width() / canvas.width(), win.height() / canvas.height()
        win.content_bounds = QRectF(offset.x() * sx, offset.y() * sy, img.width() * sx, img.height() * sy)
        win.sel = QRectF(win.content_bounds)
        win.show()
        win.place_bar()
        win.raise_()
        win.activateWindow()
        force_foreground(int(win.winId()))
        return True

    def close_snips(self):
        self.cross_rect = self.cross_target = None
        restore = self.outside_foreground() is None
        for w in self.snips:
            self.hw_pending.pop(id(w), None)
            w.hide()
            w.deleteLater()
        self.snips = []
        self.enable_overlay_controls(True)
        self.recognizer.discard_obsolete()
        self.keep_on_top()
        return restore

    def restore_after_snip(self, restore):
        prev, self.snip_prev = self.snip_prev, None
        if not restore:
            return
        if prev and user32.IsWindow(prev):
            self.ev(f"devolve foco pós-recorte {prev}: {force_foreground(prev)}")
        elif self.draw and self.draw_focus:
            force_foreground(self.overlay_under_cursor().hwnd())

    def cancel_snip(self):
        self.restore_after_snip(self.close_snips())

    def finish_snip(self, win, save=False):
        img = win.export()
        try:
            QGuiApplication.clipboard().setPixmap(img)
        finally:
            self.restore_after_snip(self.close_snips())
        requested = save or self.cfg.get("salvar_recortes")
        path = None
        if requested:
            out = captures_dir(self.cfg["pasta_capturas"]) / "recortes"
            path = save_png(img, out, "recorte")
        self.last_snip = {"largura": img.width(), "altura": img.height(),
                          "arquivo": str(path) if path else None}
        self.notify_capture(img, "Recorte copiado",
                            path, save_failed=bool(requested and path is None))

    # --- estado para os testes

    def phys(self, w, local=None):
        """Centro (ou ponto local) do widget em pixels físicos da tela."""
        screen = w.screen()
        g, d = screen.geometry(), screen.devicePixelRatio()
        p = w.mapToGlobal(local if local is not None else w.rect().center())
        return [round(g.x() + (p.x() - g.x()) * d), round(g.y() + (p.y() - g.y()) * d)]

    def state(self):
        tb = self.toolbar
        snip = next((w for w in self.snips if w.sel is not None), self.snips[0] if self.snips else None)
        snip_state = None
        if snip is not None:
            sel = snip.sel
            snip_state = {
                "selecao": [round(sel.x()), round(sel.y()), round(sel.width()), round(sel.height())] if sel else None,
                "origem": [snip.geometry().x(), snip.geometry().y()],
                "ferramenta": snip.tool, "itens": [it.tool for it in snip.items],
                "textos": [it.text for it in snip.items if it.tool == "texto"],
                "edicao": self.editing_state(snip),
                "botoes": {n: self.phys(b) for n, b in snip.bar.named.items()} if snip.bar.isVisible() else {},
            }
        settings_state = None
        if self.settings:
            s = self.settings
            vis = lambda f: f.isVisible() and not f.visibleRegion().isEmpty()
            settings_state = {
                "campos": {f"{k}:{i}": self.phys(f) for k, pair in s.fields.items()
                           for i, f in enumerate(pair) if vis(f)},
                "valores": s.values(), "conflito": s.conflict.text(),
                "botoes": {"salvar": self.phys(s.btn_save), "cancelar": self.phys(s.btn_cancel)},
            }
        return {
            "pid": os.getpid(),
            "desenho": self.draw, "foco": self.draw_focus, "ferramenta": self.tool, "cor": self.color,
            "espessura": self.width, "quadro": self.board, "tinta_visivel": self.ink_visible,
            "etapas_funil": self.funnel_stages,
            "atalhos": dict(self.cfg["atalhos"]),
            "atalhos_falharam": list(self.hk.failed) if self.hk else [],
            "primeiro_plano": root_of(user32.GetForegroundWindow()) or 0,
            "dica": QToolTip.text() if QToolTip.isVisible() else "",
            "barra": {"visivel": tb.isVisible(), "hwnd": int(tb.winId()), "orientacao": tb.orientation,
                      "retangulo": [tb.x(), tb.y(), tb.width(), tb.height()],
                      "botoes": {n: self.phys(b) for n, b in tb.named.items()} if tb.isVisible() else {}},
            "bolha": {"visivel": self.bubble.isVisible(), "hwnd": int(self.bubble.winId()),
                      "modo": self.collapsed_choice(), "retangulo": list(self.bubble.geometry().getRect()),
                      "centro": self.phys(self.bubble) if self.bubble.isVisible() else None},
            "telas": [{"hwnd": ov.hwnd(), "transparente": ov.transparent(),
                       "itens": [it.tool for it in ov.items],
                       "textos": [it.text for it in ov.items if it.tool == "texto"],
                       "palavras": [[it.text, it.alts] + self.phys(ov, it.text_rect().center().toPoint())
                                    for it in ov.items if it.tool == "texto" and it.alts],
                       "edicao": self.editing_state(ov),
                       "funil_sel": self.selection_state(ov),
                       "encaixados": [[it.text, it.anchor[2], it.anchor[1]]
                                      + self.phys(ov, it.text_rect().center().toPoint()) + [round(it.px, 1)]
                                      for it in ov.items if it.anchor is not None and not it.hidden_label()],
                       "dica_lugar": list(ov.hover_slot[1:]) if ov.hover_slot else None,
                       "etapas": [it.stages for it in ov.items if it.tool in FUNNELS]} for ov in self.overlays],
            "recorte_aberto": bool(self.snips),
            "recorte": snip_state,
            "configuracoes": settings_state,
            "ultimo_recorte": self.last_snip, "ultima_captura": self.last_capture,
            "aviso": [{"tipo": "cartao" if isinstance(w, CaptureToast) else "piscada",
                       "titulo": getattr(w, "title", ""), "hwnd": int(w.winId()),
                       "fisico": self.phys(w, QPoint(0, 0)) + self.phys(w, QPoint(w.width(), w.height())),
                       "opacidade": round(w.windowOpacity(), 2)}
                      for w in self.live_notices()],
            "menu": self.popup_state(),
            "funil_setas": {t: self.phys(b, QPoint(b.width() - 6, b.height() // 2))
                            for b, t in self.funnel_buttons if self.alive_visible(b)},
            "palavras_aprendidas": list(self.vocab.learned),
            "fontes": available_fonts(),
            "historico": len(self.hist.done),
            "eventos": list(self.events),
        }

    def selection_state(self, surf):
        it = surf.selected
        if it is None or it not in surf.items:
            return None
        r = surf.shape_rect(it)
        return {"ferramenta": it.tool, "etapas": it.stages,
                "ret": self.phys(surf, r.topLeft().toPoint()) + [round(r.width()), round(r.height())],
                "meio": self.phys(surf, r.center().toPoint()),
                "alcas": {n: self.phys(surf, pt.toPoint()) for n, pt in surf.shape_handles(it).items()}}

    def editing_state(self, surf):
        it = surf.editing
        if it is None:
            return None
        r = it.text_rect()
        return {"texto": it.text, "fonte": it.family, "px": round(it.px, 1),
                "ret": self.phys(surf, r.topLeft().toPoint()) + [round(r.width()), round(r.height())],
                "alca": self.phys(surf, surf.text_handle(it).toPoint()),
                "meio": self.phys(surf, r.center().toPoint())}

    @staticmethod
    def alive_visible(w):
        try:
            return w.isVisible()
        except RuntimeError:
            return False

    def popup_state(self):
        menu = QApplication.activePopupWidget()
        if not isinstance(menu, QMenu):
            return None
        return [[a.text(), *self.phys(menu, menu.actionGeometry(a).center())]
                for a in menu.actions() if a.isVisible() and not a.isSeparator()]

    def dump_state(self):
        try:
            tmp = Path(self.state_path + ".tmp")
            tmp.write_text(json.dumps(self.state(), ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.state_path)
        except OSError:
            pass

    def shutdown(self):
        self.save()
        self.recognizer.stop()
        if self.hk:
            self.hk.stop()
        self.tray.hide()


# ---------------------------------------------------------------- autoteste de desenho

def autoteste(ctl, pasta):
    """Desenha cada ferramenta por código, grava imagens e um relatório, e fecha."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    rel = {"atalhos_falharam": ctl.hk.failed, "telas": len(ctl.overlays)}
    ov = ctl.overlays[0]
    ctl.set_draw(True, focus=False)
    g = ov.rect()
    x0, y0 = g.width() * 0.04, g.height() * 0.3
    tools = ["caneta", "marca", "linha", "seta", "retangulo", "elipse", "funil", "funil_vazado"]
    for n, tool in enumerate(tools):
        ctl.tool = tool
        ctl.set_color_index(n % 6 if n % 6 != 4 else 2)
        it = Item(tool, ctl.color, ctl.width, QPointF(x0 + n * 220, y0), stages=4 if tool in FUNNELS else 3)
        for k in range(1, 30):
            t = k / 29
            if tool in FUNNELS:
                it.add(QPointF(x0 + n * 220 + 190 * t, y0 + 220 * t))
            else:
                it.add(QPointF(x0 + n * 220 + 120 * t, y0 + 90 * math.sin(t * 3) + 60 * t))
        ov.items.append(it)
        ctl.hist.push(("add", ov, it))
    ov.items.append(Item("texto", "#FF0B88", 4, QPointF(x0, y0 + 300), text="20% de conversão\n10% ctr, contato@site",
                         family=ctl.text_family(), px=48))
    ov.items += text_items_for_words([("Topo do funil", QRectF(x0 + 6 * 220, y0 - 60, 200, 44))],
                                     QColor("#FF0B88"), ctl.handwriting_family())
    big = Item("funil", "#00ADEF", 4, QPointF(x0 + 40, y0 + 380), stages=5)
    big.add(QPointF(x0 + 460, y0 + 700))
    ov.items.append(big)
    for band, (label, num) in enumerate(zip(["IMP", "CLIQUES", "LEADS", "AGEN", "COMP"],
                                            ["1000", "100", "20", "10", "8"])):
        for kind, text, color in (("faixa", label, "#FEF200"), ("num", num, "#FF0B88")):
            t = Item("texto", color, 4, QPointF(0, 0), text=text, family=ctl.text_family())
            t.anchor = [big, band, kind, True]
            ov.items.append(t)
    for band, text in ((1, "10% ctr"), (2, "20%")):
        t = Item("texto", "#FF0B88", 4, QPointF(0, 0), text=text, family=ctl.text_family())
        t.anchor = [big, band, "pct", True]
        ov.items.append(t)
    ov.dirty = True
    rel["itens"] = len(ov.items)
    ov.update()

    def fase2():
        ov.grab().save(str(pasta / "tinta.png"))
        ctl.expand_toolbar()
        ctl.toolbar.grab().save(str(pasta / "barra.png"))
        ctl.set_toolbar_orientation("vertical")
        ctl.toolbar.grab().save(str(pasta / "barra-vertical.png"))
        ctl.set_toolbar_orientation("horizontal")
        ctl.collapse_toolbar()
        ctl.bubble.grab().save(str(pasta / "bolinha.png"))
        ctl.expand_toolbar()
        ctl.start_snip()
        w = ctl.snips[0]
        w.sel = QRectF(200, 200, 700, 400)
        w.place_bar()
        arrow = Item("seta", "#FF0B88", 4, QPointF(260, 260))
        arrow.add(QPointF(600, 450))
        w.items.append(arrow)
        w.grab().save(str(pasta / "recorte.png"))
        ctl.cancel_snip()
        ctl.open_settings()
        QTimer.singleShot(400, fase3)

    def fase3():
        ctl.settings.grab().save(str(pasta / "configuracoes.png"))
        ctl.settings.tabs.setCurrentIndex(1)
        ctl.settings.grab().save(str(pasta / "configuracoes-opcoes.png"))
        ctl.settings.close()
        ctl.clear()
        ctl.set_draw(False)
        (pasta / "relatorio.json").write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
        ctl.app.quit()

    QTimer.singleShot(700, fase2)


ERRORS = {"ctl": None, "avisado": False}


def install_error_log():
    """Aberta pelo pythonw não há console: todo erro vai para caneta.log (e um aviso na bandeja)."""
    import traceback

    def hook(kind, value, tb):
        text = "".join(traceback.format_exception(kind, value, tb))
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            log = APP_DIR / "caneta.log"
            if log.exists() and log.stat().st_size > 512 * 1024:
                log.replace(APP_DIR / "caneta.log.1")
            with log.open("a", encoding="utf-8") as f:
                f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
        except OSError:
            pass
        if sys.stderr:
            sys.stderr.write(text)
        ctl = ERRORS["ctl"]
        if ctl is not None and not ERRORS["avisado"]:
            ERRORS["avisado"] = True
            try:
                ctl.tray.showMessage("Caneta: algo deu errado", f"{kind.__name__}: {value}. Detalhes em "
                                     f"{APP_DIR / 'caneta.log'}", QSystemTrayIcon.Warning, 8000)
            except RuntimeError:
                pass

    sys.excepthook = hook


def main():
    teste = state_path = None
    if "--autoteste" in sys.argv:
        teste = sys.argv[sys.argv.index("--autoteste") + 1]
    if "--estado" in sys.argv:
        state_path = sys.argv[sys.argv.index("--estado") + 1]
    if not teste:
        desk = private_test_desktop()
        mutex = "Local\\CanetaTela.instancia" + ("." + desk if desk else "")
        kernel32.CreateMutexW(None, False, mutex)
        if ctypes.get_last_error() == 183:
            user32.MessageBoxW(None, "A Caneta já está aberta. Use a barra, a bolinha, a aba no canto "
                                     "ou o ícone na bandeja.", "Caneta", 0x40)
            return 0
    install_error_log()
    app = QApplication(sys.argv)
    load_bundled_fonts()
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Caneta")
    app.setWindowIcon(make_icon("app"))
    ctl = Controller(app, state_path)
    ERRORS["ctl"] = ctl
    if not teste and not os.environ.get("CANETA_DIR"):
        QTimer.singleShot(1500, ctl.ensure_shortcuts)
    if teste:
        autoteste(ctl, teste)
    rc = app.exec()
    if teste:
        ctl.hk.stop()
        ctl.tray.hide()
    else:
        ctl.shutdown()
    return rc


if __name__ == "__main__":
    sys.exit(main())
