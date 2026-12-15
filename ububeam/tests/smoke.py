# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collaudo headless: connette al host (mock) e conta app e frame video. Uso: smoke.py HOST PORT PIN"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from core import Core

host, port, pin = sys.argv[1], int(sys.argv[2]), sys.argv[3]
ev = {'status': [], 'apps': None, 'frames': 0, 'topo': None, 'first': None}

c = Core(os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ububeam-smoke'), 'UbuBeam-smoke')
def on_ctrl(e):
    if e.get('type') == 'list_apps_resp': ev['apps'] = [(a['bundle_id'], a['name']) for a in e['apps']]
    elif e.get('type') == 'window_topology': ev['topo'] = e
def on_video(codec, flags, win, ts, w, h, data):
    ev['frames'] += 1
    if ev['first'] is None: ev['first'] = (codec, flags, win, w, h, len(data), data[:8].hex())
rc = c.connect(host, port, pin, on_ctrl, on_video, lambda s: ev['status'].append(s))
print('connect rc', rc)
time.sleep(3); c.apps(False); time.sleep(2)
print('status', ev['status'][:4]); print('apps', ev['apps'])
if ev['apps']:
    c.start(ev['apps'][0][0], 0); time.sleep(4)
print('frames', ev['frames'], 'first', ev['first']); print('topology', ev['topo'])
c.close()
