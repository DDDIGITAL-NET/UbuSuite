# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
import sys

import gi
gi.require_version('Adw', '1')
from gi.repository import Adw, GLib  # noqa: E402

from .window import MainWindow

APP_ID = 'io.github.ubuthemes.UbuBeam'


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self):
        (self.props.active_window or MainWindow(self)).present()


def main():
    GLib.set_prgname(APP_ID)   # avviato con «python3 -Ic»: il nome non deve diventare «-c»
    return App().run(sys.argv)
