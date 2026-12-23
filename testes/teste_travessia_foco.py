"""Seleciona, desenha e desfaz na emenda de telas de escalas diferentes."""
import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace


def run(source, scratch):
    os.environ.update(QT_QPA_PLATFORM="offscreen", CANETA_DIR=str(scratch))
    sys.path.insert(0, str(source))
    import caneta as c
    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QMouseEvent, QPixmap
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    assert app.platformName() == "offscreen"
    app.setQuitOnLastWindowClosed(False)
    foreground = [9001]
    forced = []
    hold_reads = []
    timeline = []

    def force_foreground(hwnd):
        forced.append(hwnd)
        foreground[0] = hwnd
        timeline.append(("focus", hwnd))
        return True

    class User32Fixture:
        def GetForegroundWindow(self):
            return foreground[0]

        def IsWindow(self, hwnd):
            return bool(hwnd)

        def GetAsyncKeyState(self, key):
            hold_reads.append(key)
            return 0

        def __getattr__(self, _name):
            return lambda *args: 0

    c.user32 = User32Fixture()
    c.root_of = lambda hwnd: hwnd
    c.force_foreground = force_foreground
    c.topmost_no_activate = lambda hwnd: None
    c.Controller.start_hotkeys = lambda self, warn=False: setattr(
        self, "hk", SimpleNamespace(paused=False, stop=lambda: None)
    )
    ctl = c.Controller(app)
    ctl.hold_timer.stop()

    def reject_real_capture():
        raise AssertionError("Captura da tela de uso desabilitada neste teste")

    ctl.grab_screens = reject_real_capture
    ctl.notify_capture = lambda *args, **kwargs: None
    c.QGuiApplication = SimpleNamespace(
        clipboard=lambda: SimpleNamespace(setPixmap=lambda image: timeline.append(("clipboard", image.width())))
    )
    actual_screen = app.primaryScreen()

    class FixtureSnip(c.SnipWindow):
        def setScreen(self, _ignored):
            super().setScreen(actual_screen)

    c.SnipWindow = FixtureSnip

    def patterned_frame(width, height, dpr, seed):
        pixels = QImage(width, height, QImage.Format_RGB32)
        for y in range(height):
            for x in range(width):
                color = QColor((x + seed) % 256, (y + seed * 7) % 256, (x + y + seed * 31) % 256)
                pixels.setPixelColor(x, y, color)
        frame = QPixmap.fromImage(pixels)
        frame.setDevicePixelRatio(dpr)
        return frame, pixels

    left, expected_left = patterned_frame(600, 300, 1.5, 19)
    right, expected_right = patterned_frame(400, 300, 1.0, 111)

    def mouse_event(win, kind, position, button, buttons):
        assert win.childAt(position.toPoint()) is None, ("ponteiro bloqueado", position)
        global_pos = QPointF(win.mapToGlobal(position.toPoint()))
        event = QMouseEvent(kind, position, global_pos, button, buttons, Qt.NoModifier)
        app.sendEvent(win, event)

    for width, height in [(1920, 1080), (800, 800), (760, 500), (640, 360), (480, 270), (360, 240)]:
        source = c.SnipWindow(ctl, QRect(-600, 0, 400, 200), left, QPoint(-600, 0))
        target = c.SnipWindow(ctl, QRect(0, 0, 400, 300), right, QPoint(0, 0))
        ctl.snips = [source, target]
        target.screen = lambda: SimpleNamespace(
            availableGeometry=lambda: QRect(0, 0, width, height),
            devicePixelRatio=lambda: 1.0,
        )
        source.press = QPointF(536 / 1.5, 40 / 1.5)
        drag = SimpleNamespace(position=lambda: QPointF(664 / 1.5, 67 / 1.5), spontaneous=lambda: False)
        ctl.update_cross_selection(source, drag)
        assert ctl.cross_rect == QRect(-64, 40, 128, 27), ctl.cross_rect
        assert ctl.finish_cross_selection()
        win = ctl.snips[0]
        app.processEvents()

        visible = [
            button.isVisible() and win.rect().contains(button.geometry().translated(win.bar.pos()))
            for button in win.bar.named.values()
        ]
        assert all(visible), (width, height, visible)
        assert win.sel.intersected(QRectF(win.bar.geometry())).isEmpty(), (width, height, win.sel, win.bar.geometry())
        output = win.export().toImage()
        assert (output.width(), output.height()) == (128, 27)
        assert all(
            output.pixel(x, y)
            == (expected_left.pixel(x + 536, y + 40) if x < 64 else expected_right.pixel(x - 64, y + 40))
            for y in range(27)
            for x in range(128)
        )

        win.bar.named["caneta"].click()
        assert win.tool == "caneta"
        center = win.sel.center()
        start, stop = center - QPointF(12, 0), center + QPointF(12, 0)
        mouse_event(win, QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
        mouse_event(win, QEvent.MouseMove, center, Qt.NoButton, Qt.LeftButton)
        mouse_event(win, QEvent.MouseButtonRelease, stop, Qt.LeftButton, Qt.NoButton)
        assert len(win.items) == 1 and win.items[0].tool == "caneta", (width, height, win.items)
        ctl.on_hotkey("desfazer")
        assert not win.items
        assert not ctl.toolbar.isEnabled() and not ctl.bubble.isEnabled()
        assert not any(action.isEnabled() for action in ctl.menu.actions())
        ctl.hold_active = True
        ctl.poll_hold()
        assert not hold_reads and ctl.hold_active
        ctl.cancel_snip()
        assert ctl.toolbar.isEnabled() and ctl.bubble.isEnabled()
        assert all(action.isEnabled() for action in ctl.menu.actions())
        print(f"{width}x{height}: {sum(visible)}/{len(visible)} controles e 0/3456 pixels diferentes, "
              f"área de desenho livre, caneta e desfazer aprovados ({len(win.bar.row_sizes)} linhas de botões)")

    def recorte_ficticio():
        win = c.SnipWindow(ctl, QRect(0, 0, 400, 300), right)
        win.sel = QRectF(20, 20, 128, 27)
        ctl.snips = [win]
        return win

    for paint, prev, changed in [(True, 9001, False), (True, 9000, False), (True, 9001, True), (False, 9001, False)]:
        win = recorte_ficticio()
        ctl.snip_prev = prev
        ctl.draw = ctl.draw_focus = paint
        foreground[0] = 9002 if changed else int(win.winId())
        forced.clear()
        ctl.cancel_snip()
        assert forced == ([] if changed else [prev]), (prev, changed, forced)
    print("Cancelamento aprovado nos quatro cenários de foco")

    def simulated_save(*args):
        foreground[0] = 9002
        timeline.append(("save", foreground[0]))
        return None

    c.save_png = simulated_save
    win = recorte_ficticio()
    ctl.snip_prev = 9001
    foreground[0] = int(win.winId())
    timeline.clear()
    ctl.finish_snip(win, save=True)
    assert timeline == [("clipboard", 128), ("focus", 9001), ("save", 9002)], timeline
    assert foreground[0] == 9002
    print("Ao salvar, a cópia devolveu o foco e a gravação respeitou a nova janela")
    ctl.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    with TemporaryDirectory(prefix="caneta-travessia-") as directory:
        run(args.source.resolve(), Path(directory))
