"""Panel icon through XApp.StatusIcon (Cinnamon, MATE, Xfce with the XApp applet).

Optional: if PyGObject, Gtk 3 or XApp are missing, make_tray() returns None and the
app works as a plain window.
"""

import os
import sys


def _use_system_gi():
    """The frozen build does not bundle GTK: load the system PyGObject (python3-gi),
    so the menu follows the desktop theme and the binary stays small."""
    if not getattr(sys, "frozen", False):
        return
    for path in ("/usr/lib/python3/dist-packages",
                 f"/usr/lib/python3.{sys.version_info.minor}/dist-packages"):
        if os.path.isdir(path) and path not in sys.path:
            sys.path.append(path)


def make_tray(app, icon_path: str):
    _use_system_gi()
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("XApp", "1.0")
        from gi.repository import GLib, Gtk, XApp
    except Exception as e:
        print(f"worktimer: no panel icon ({e})", file=sys.stderr)
        return None
    try:
        if not XApp.StatusIcon.any_monitors():
            return None
    except Exception:
        return None
    return Tray(app, icon_path, GLib, Gtk, XApp)


class Tray:
    def __init__(self, app, icon_path, GLib, Gtk, XApp):
        self.app = app
        self.ctx = GLib.MainContext.default()
        self.icon = XApp.StatusIcon()
        self.icon.set_name("worktimer")
        self.icon.set_icon_name(icon_path)
        self.icon.set_visible(True)
        self.icon.connect("activate", self._on_activate)

        self.menu = Gtk.Menu()
        self.items = {}
        for key, cb in (("show_hide", app.toggle_window), ("start", app.toggle),
                        ("next", app.skip), ("reset", app.reset), (None, None),
                        ("quit", app.quit)):
            if key is None:
                self.menu.append(Gtk.SeparatorMenuItem())
                continue
            item = Gtk.MenuItem(label="")
            item.connect("activate", lambda _w, cb=cb: app.root.after(0, cb))
            self.menu.append(item)
            self.items[key] = item
        self.menu.show_all()
        self.icon.set_secondary_menu(self.menu)
        self._state = {}

    def _on_activate(self, _icon, button, _time):
        if button == 1:
            self.app.root.after(0, self.app.toggle_window)

    def pump(self):
        while self.ctx.pending():
            self.ctx.iteration(False)

    def update(self, label: str, tooltip: str, texts: dict, sensitive: dict):
        state = (label, tooltip, tuple(texts.items()), tuple(sensitive.items()))
        if state == self._state:
            return
        self._state = state
        self.icon.set_label(label)
        self.icon.set_tooltip_text(tooltip)
        for key, text in texts.items():
            self.items[key].set_label(text)
        for key, on in sensitive.items():
            self.items[key].set_sensitive(on)

    def destroy(self):
        self.icon.set_visible(False)
        self.pump()
