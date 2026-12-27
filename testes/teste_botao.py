"""Caneta e Mostra Aí em outra área de trabalho Win32, sem trocar a tela do usuário."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import tempfile
import os
from pathlib import Path
import subprocess as sp
import sys
from uuid import uuid4

u = c.WinDLL("user32", use_last_error=True)
k = c.WinDLL("kernel32", use_last_error=True)


def privada(pasta, fonte):
    class Inicial(c.Structure):
        _fields_ = [("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR),
                    ("title", w.LPWSTR), ("campos", w.DWORD * 8), ("mostrar", w.WORD),
                    ("extra", w.WORD), ("buf", w.LPVOID), ("entrada", w.HANDLE),
                    ("saida", w.HANDLE), ("erro", w.HANDLE)]

    class Processo(c.Structure):
        _fields_ = [("processo", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]

    u.CreateDesktopW.restype = w.HANDLE
    u.CreateDesktopW.argtypes = [w.LPCWSTR, w.LPVOID, w.LPVOID, w.DWORD, w.DWORD, w.LPVOID]
    nome = "CanetaTesteMostra" + uuid4().hex[:10]
    mesa = u.CreateDesktopW(nome, None, None, 0, 0x1ff, None)
    if not mesa:
        raise c.WinError(c.get_last_error())
    try:
        si, pi = Inicial(), Processo()
        si.cb = c.sizeof(si)
        si.desktop = nome
        linha = sp.list2cmdline([sys.executable, "-B", "-X", "utf8", __file__, "--mesa", nome,
                                 "--pasta", str(pasta), "--fonte", str(fonte)])
        if not k.CreateProcessW(None, c.create_unicode_buffer(linha), None, None, False,
                                sp.CREATE_NO_WINDOW, None, None, c.byref(si), c.byref(pi)):
            raise c.WinError(c.get_last_error())
        k.CloseHandle(w.HANDLE(pi.thread))
        assert k.WaitForSingleObject(w.HANDLE(pi.processo), 45000) == 0
        k.CloseHandle(w.HANDLE(pi.processo))
        print((pasta / "caneta.txt").read_text(encoding="utf-8"))
        assert (pasta / "caneta.txt").read_text(encoding="utf-8").rstrip().endswith("OK")
    finally:
        u.CloseDesktop(w.HANDLE(mesa))


def testar(mesa, pasta, fonte):
    os.environ.update(CANETA_DIR=str(pasta / "perfil"), CANETA_DESKTOP_TESTE=mesa)
    sys.path.insert(0, str(fonte))
    import caneta as cta
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QPixmap, QColor
    from PySide6.QtTest import QTest

    assert cta.private_test_desktop() == mesa
    app = QApplication([])
    assert app.platformName() == "windows"
    cta.load_bundled_fonts()
    cfg = cta.load_config()
    cfg["limpar_ao_voltar_ao_mouse"] = True
    cta.save_config(cfg)
    ctl = cta.Controller(app)
    assert ctl.cfg["atalhos"] == cfg["atalhos"] and not ctl.hk.is_alive()
    print("Área de trabalho isolada, sem registro de atalhos globais.")
    ctl.expand_toolbar()
    QTest.qWait(200)
    tb = ctl.toolbar
    assert tb.named["tutorial"].isVisible() and tb.named["tutorial"].accessibleName() == "Gravar tutorial"
    for orientacao in ("vertical", "horizontal"):
        ctl.set_toolbar_orientation(orientacao)
        QTest.qWait(160)
        # A área de trabalho virtual do CI pode ser menor do que a barra.
        if tb.screen().availableGeometry().width() >= 1400:
            assert tb.width() <= tb.screen().availableGeometry().width()
        if tb.screen().availableGeometry().height() >= 720:
            assert tb.height() <= tb.screen().availableGeometry().height()
        assert tb.named["tutorial"].isVisible()
        assert tb.named["tutorial"].geometry().intersects(tb.named["config"].geometry()) is False
        print(orientacao, tb.width(), tb.height())

    def falsa():
        imagens = {}
        for ov in ctl.overlays:
            pix = QPixmap(ov.size())
            pix.fill(QColor("#ffffff"))
            imagens[ov] = pix
        return imagens

    ctl.grab_screens = falsa
    assert "ctrl+q" in ctl.cfg["atalhos"]["recorte"]
    assert "printscreen" in ctl.cfg["atalhos"]["captura"]
    for nome, tecla in ctl.cfg["atalhos"].items():
        for combinacao in cta.split_parts(tecla):
            assert cta.parse_hotkey(combinacao), (nome, tecla)
    ctl.bridge.hotkey.emit("recorte")
    QTest.qWait(120)
    assert ctl.snips
    recorte = ctl.snips[0]
    recorte.sel = QRectF(55, 55, 450, 360)
    recorte.place_bar()
    ctl.cancel_snip()
    assert not ctl.snips
    ctl.bridge.hotkey.emit("alternar")
    assert ctl.draw
    ov = ctl.overlays[0]
    ov.items.append(cta.Item("caneta", "#00ADEF", 5, cta.QPointF(12, 14)))
    ctl.hist.push(("add", ov, ov.items[-1]))
    print("Recorte pelo evento de Ctrl+Q com fundo fictício e alternância aprovados.")
    # Abre o gravador real pelo botão. Nunca pressiona Iniciar.
    janelas = []
    enum = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
    u.IsWindowVisible.argtypes = [w.HWND]
    u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]

    @enum
    def coletar(h, _):
        titulo = c.create_unicode_buffer(128)
        if u.IsWindowVisible(h) and u.GetWindowTextW(h, titulo, len(titulo)) and titulo.value == "Mostra Aí":
            janelas.append(h)
        return True

    def achar():
        janelas.clear()
        u.EnumWindows(coletar, 0)
        return janelas[:]

    assert not achar()
    QTest.mouseClick(tb.named["tutorial"], Qt.LeftButton)
    assert not ctl.draw and len(ov.items) == 1 and len(ctl.hist.done) == 1
    try:
        anterior = []
        for _ in range(120):
            QTest.qWait(150)
            visiveis = achar()
            if visiveis and visiveis == anterior:
                break
            anterior = visiveis
        else:
            raise AssertionError("Não abriu o Mostra Aí")
        print("Botão abriu Mostra Aí. Tinta e desfazer mantidos.")
    finally:
        for _ in range(5):
            for h in achar():
                u.PostMessageW(h, 0x10, 0, 0)
            QTest.qWait(320)
    assert not achar()
    ctl.bridge.hotkey.emit("desfazer")
    assert not ov.items
    ctl.shutdown()
    print("OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mesa")
    ap.add_argument("--pasta", type=Path)
    ap.add_argument("--fonte", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args()
    if args.pasta is None:
        with tempfile.TemporaryDirectory(prefix="botao-") as local:
            privada(Path(local), args.fonte.resolve())
        sys.exit(0)
    args.pasta.mkdir(parents=True, exist_ok=True)
    if args.mesa:
        import traceback
        with (args.pasta / "caneta.txt").open("w", encoding="utf-8") as log:
            sys.stdout = sys.stderr = log
            try:
                testar(args.mesa, args.pasta, args.fonte)
            except Exception:
                traceback.print_exc()
                sys.exit(1)
    else:
        privada(args.pasta.resolve(), args.fonte.resolve())
