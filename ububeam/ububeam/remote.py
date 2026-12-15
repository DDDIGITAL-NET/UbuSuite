# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Finestra GTK che mostra una finestra del Mac e gli manda mouse, scroll e tastiera."""
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gdk, Gtk  # noqa: E402

from . import stile  # noqa: E402
from .keys import key_to_cg, mods_of  # noqa: E402
from .player import Player  # noqa: E402

BUTTON = {1: 0, 2: 2, 3: 1}   # GTK sinistro/centrale/destro -> Mac 0/2/1


def _mods(state, cmd_as_ctrl):
    return mods_of(bool(state & Gdk.ModifierType.SHIFT_MASK), bool(state & Gdk.ModifierType.CONTROL_MASK),
                   bool(state & Gdk.ModifierType.ALT_MASK), bool(state & Gdk.ModifierType.SUPER_MASK), cmd_as_ctrl)


class RemoteWindow(Gtk.Window):
    def __init__(self, app, core, win_id, title, cmd_as_ctrl, on_closed):
        super().__init__(application=app, title=title, default_width=900, default_height=600)
        stile.remember(self, 'ububeam', 'remote.json')
        self.core, self.win_id, self.cmd, self.on_closed = core, win_id, cmd_as_ctrl, on_closed
        self.logical = None      # (w, h) in punti dalla topologia
        self.scale = None        # scale_factor del Mac dalla topologia, se c'è
        self.on_resized = None   # callback senza argomenti: la finestra è cambiata di dimensione
        self.frame = (1, 1)      # dimensione decodificata (vale se manca la topologia)
        self.player, self.down, self.last = None, False, (0.0, 0.0)
        self.pressed = set()    # evdev dei tasti premuti: per `repeat` e per rilasciarli se la finestra perde il focus
        self.pic = Gtk.Picture(content_fit=Gtk.ContentFit.FILL, hexpand=True, vexpand=True, focusable=True)
        self.set_child(self.pic)
        mv = Gtk.EventControllerMotion(); mv.connect('motion', self._motion); self.pic.add_controller(mv)
        ck = Gtk.GestureClick(button=0); ck.connect('pressed', self._press); ck.connect('released', self._release)
        self.pic.add_controller(ck)
        sc = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.BOTH_AXES); sc.connect('scroll', self._scroll)
        self.pic.add_controller(sc)
        kc = Gtk.EventControllerKey(); kc.connect('key-pressed', self._key, True); kc.connect('key-released', self._key, False)
        self.add_controller(kc)
        self.connect('close-request', self._close)
        self.connect('notify::is-active', self._focus)
        for n in ('notify::default-width', 'notify::default-height'):
            self.connect(n, lambda *_: self.on_resized and self.on_resized())

    def size_px(self):
        """Pixel fisici della Picture (dimensione x scala GDK), o (0, 0) se non ancora mappata."""
        k = self.get_scale_factor()
        return (self.pic.get_width() * k, self.pic.get_height() * k)

    def _pos(self, x, y):
        lw, lh = self.logical if self.logical and all(self.logical) else self.frame
        self.last = (x / max(self.pic.get_width(), 1) * lw, y / max(self.pic.get_height(), 1) * lh)
        return self.last

    def frame_in(self, codec, data):
        if not self.player:
            self.player = Player(codec, self._texture)
        self.player.push(data)

    def _texture(self, tex):
        self.frame = (tex.get_width(), tex.get_height())   # l'header video dichiara 2x: per le coordinate vale la texture
        self.pic.set_paintable(tex)
        return False

    def _motion(self, _c, x, y):
        self.core.mouse(self.win_id, *self._pos(x, y), 3 if self.down else 0)

    def _press(self, g, n, x, y):
        self.pic.grab_focus(); self.down = True
        self.core.mouse(self.win_id, *self._pos(x, y), 1, BUTTON.get(g.get_current_button(), 0), n,
                        _mods(g.get_current_event_state(), self.cmd))

    def _release(self, g, n, x, y):
        self.down = False
        self.core.mouse(self.win_id, *self._pos(x, y), 2, BUTTON.get(g.get_current_button(), 0), n,
                        _mods(g.get_current_event_state(), self.cmd))

    def _scroll(self, c, dx, dy):
        self.core.scroll(self.win_id, *self.last, -dx * 40, -dy * 40, _mods(c.get_current_event_state(), self.cmd))
        return True

    def _key(self, c, keyval, keycode, state, down):
        cg = key_to_cg(keycode - 8, self.cmd)
        if cg is None:
            return False
        repeat = down and keycode in self.pressed
        (self.pressed.add if down else self.pressed.discard)(keycode)
        self.core.key(self.win_id, cg, down, repeat, _mods(state, self.cmd))
        return True

    def _focus(self, *_):
        if not self.is_active():   # finestra persa (Alt+Tab): rilascia i tasti, o sul Mac Cmd resta premuto
            for kc in list(self.pressed):
                cg = key_to_cg(kc - 8, self.cmd)
                if cg is not None:
                    self.core.key(self.win_id, cg, False, False, 0)
            self.pressed.clear()

    def _close(self, *_):
        self.core.stop(self.win_id)
        if self.player:
            self.player.stop()
            self.player = None
        self.on_closed(self.win_id)
        return False
