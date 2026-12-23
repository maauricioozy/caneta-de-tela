"""Abre a Caneta como o atalho do Menu Iniciar abre e confere se a barra aparece.

    python testes/abrir.py [pythonw.exe caneta.py]

Sem os dois caminhos, abre o código desta pasta. O teste do instalador passa os da cópia instalada.
Tudo acontece em uma área de trabalho separada do Windows, que ninguém vê, com dados em pasta temporária.
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

AREA = "CanetaTesteAbrir"
ESPERA = 60  # segundos: na primeira vez, o Qt inteiro é lido do disco
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
VISITA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.CreateDesktopW.restype = wintypes.HANDLE
user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                                  wintypes.DWORD, ctypes.c_void_p]
user32.EnumDesktopWindows.argtypes = [wintypes.HANDLE, VISITA, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class STARTUPINFO(ctypes.Structure):  # o subprocess do Python não deixa escolher a área de trabalho
    _fields_ = [("cb", wintypes.DWORD), ("reservado", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR), ("numeros", wintypes.DWORD * 8), ("curtos", wintypes.WORD * 2),
                ("ponteiros", ctypes.c_void_p * 4)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]


def medir_barra(area):
    """Largura e altura da barra, ou None enquanto ela não está na tela."""
    medidas = []

    def visita(janela, _):
        titulo, caixa = ctypes.create_unicode_buffer(64), wintypes.RECT()
        user32.GetWindowTextW(janela, titulo, 64)
        if titulo.value == "Caneta: barra" and user32.IsWindowVisible(janela):
            user32.GetWindowRect(janela, ctypes.byref(caixa))
            medidas.append((caixa.right - caixa.left, caixa.bottom - caixa.top))
        return True

    user32.EnumDesktopWindows(area, VISITA(visita), 0)
    return medidas[0] if medidas else None


def main():
    if len(sys.argv) == 3:
        python, caneta = Path(sys.argv[1]), Path(sys.argv[2])
    else:
        python, caneta = Path(sys.executable).with_name("pythonw.exe"), Path(__file__).resolve().parent.parent / "caneta.py"
    area = user32.CreateDesktopW(AREA, None, None, 0, 0x10000000, None)
    if not area:
        raise ctypes.WinError(ctypes.get_last_error())
    with tempfile.TemporaryDirectory(prefix="caneta-abrir-", ignore_cleanup_errors=True) as dados:
        os.environ.update(CANETA_DIR=dados, CANETA_DESKTOP_TESTE=AREA)
        inicio, aberta = STARTUPINFO(cb=ctypes.sizeof(STARTUPINFO), lpDesktop=AREA), PROCESS_INFORMATION()
        linha = ctypes.create_unicode_buffer(f'"{python}" "{caneta}"')
        if not kernel32.CreateProcessW(None, linha, None, None, False, 0, None, str(caneta.parent),
                                       ctypes.byref(inicio), ctypes.byref(aberta)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            comeco = time.monotonic()
            while not medir_barra(area) and time.monotonic() - comeco < ESPERA:
                if kernel32.WaitForSingleObject(aberta.hProcess, 100) == 0:
                    raise SystemExit("A Caneta fechou antes de mostrar a barra")
            demora = time.monotonic() - comeco
            time.sleep(1.5)  # tempo para um erro logo depois de abrir chegar ao registro
            registro, barra = Path(dados, "caneta.log"), medir_barra(area)
            if registro.exists():
                raise SystemExit("A Caneta registrou um erro ao abrir:\n" + registro.read_text(encoding="utf-8"))
            if not barra:
                raise SystemExit(f"A barra não ficou na tela em {demora:.0f} s")
            print(f"Barra de {barra[0]} x {barra[1]} na tela em {demora:.1f} s, sem erro no registro")
        finally:
            subprocess.run(["taskkill", "/PID", str(aberta.dwProcessId), "/T", "/F"], capture_output=True)


if __name__ == "__main__":
    main()
