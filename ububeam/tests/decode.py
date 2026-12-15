# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collaudo decodifica: frame video dal mock host -> Player (GStreamer) -> texture. Uso: decode.py HOST PORT PIN"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import GLib
import ububeam as U
from core import Core

host, port, pin = sys.argv[1], int(sys.argv[2]), sys.argv[3]
n = {'tex': 0, 'size': None}
loop = GLib.MainLoop()
def tex(t):
    n['tex'] += 1; n['size'] = (t.get_width(), t.get_height()); return False
player = {}
def vid(codec, flags, win, ts, w, h, data):
    if 'p' not in player: player['p'] = U.Player(codec, tex)
    player['p'].push(data)
c = Core(os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ububeam-dec'), 'UbuBeam-dec')
c.connect(host, port, pin, lambda e: None, vid, lambda s: None)
def go():
    c.apps(False); c.start(sys.argv[4] if len(sys.argv) > 4 else 'com.apple.Safari', 0)
    GLib.timeout_add(5000, loop.quit)
GLib.timeout_add(3000, go)
loop.run()
print('texture', n['tex'], n['size']); c.close()
