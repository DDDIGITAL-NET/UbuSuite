# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 DDDIGITAL
"""Col tema Vetro (alpha .905 su ogni fondo) la barra del titolo dei dialoghi deve restare opaca e uguale al corpo."""
import os
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Graphene, Gtk  # noqa: E402

from ubusuite import stile  # noqa: E402

GLASS = b"window.background, window.background.csd, .background, headerbar { background-color: alpha(#00ff00, 0.905); }"


@unittest.skipUnless(os.environ.get("GDK_BACKEND") == "broadway", "serve uno schermo broadway privato")
class Opaca(unittest.TestCase):
    def test_barra_del_titolo_con_il_vetro(self):
        Adw.init()
        Gtk.Settings.get_default().set_property("gtk-xft-dpi", 96 * 1024)
        glass = Gtk.CssProvider()
        glass.load_from_data(GLASS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), glass, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(Adw.HeaderBar(decoration_layout="close:"))
        box.append(Gtk.Label(label="x", vexpand=True))
        win = Adw.Window(default_width=300, default_height=200, content=box)
        stile.installa(win)
        win.add_css_class("scuro")
        win.present()
        for _ in range(2):
            end = time.time() + 1.5
            while time.time() < end:
                GLib.MainContext.default().iteration(False)
        sn = Gtk.Snapshot()
        Gtk.WidgetPaintable.new(win).snapshot(sn, 300, 200)
        png = win.get_renderer().render_texture(sn.to_node(), Graphene.Rect().init(0, 0, 300, 200)).save_to_png_bytes()
        pix = GdkPixbuf.Pixbuf.new_from_stream(Gio.MemoryInputStream.new_from_bytes(png), None)

        def px(x, y):
            return tuple(pix.get_pixels()[y * pix.get_rowstride() + x * pix.get_n_channels():][:4])

        testa = px(250, 8)
        self.assertEqual(testa[3], 255)
        self.assertGreater(testa[2], testa[1] + 8, f"barra verdina (fondo di sistema): {testa}")  # il corpo è viola


if __name__ == "__main__":
    unittest.main()
