# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collaudo contro host reale. Uso: live.py HOST PORT PIN [BUNDLE_ID]  (senza BUNDLE_ID solo handshake + lista app)."""
import collections, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from core import Core

host, port, pin = sys.argv[1], int(sys.argv[2]), sys.argv[3]
bundle = sys.argv[4] if len(sys.argv) > 4 else None
types, status, apps, frames, hdrs = collections.Counter(), [], [], [0], []
c = Core(os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ububeam-live'), 'UbuBeam-test')
def on_ctrl(e):
    t = e.get('type'); types[t] += 1
    if t == 'list_apps_resp':
        apps[:] = [(a['bundle_id'], a['name'], a['window_count'], [(w['window_id'], w['title'][:30]) for w in a['windows']]) for a in e['apps']]
    elif t in ('window_topology', 'link_quality', 'start_session_resp') and types[t] <= 2:
        e = dict(e); e.pop('windows', None) if t == 'window_topology' and False else None
        print('EV', t, {k: v for k, v in e.items() if k != 'icon_png_b64'})
def on_video(codec, flags, win, ts, w, h, data):
    frames[0] += 1
    if len(hdrs) < 6: hdrs.append((codec, flags, win, ts, w, h, len(data), data[:12].hex()))
c.connect(host, port, pin, on_ctrl, on_video, lambda s: status.append(s))
time.sleep(4)
print('STATUS', status)
if not apps: c.apps(False); time.sleep(2)
print('APPS'); [print(' ', a) for a in apps]
if bundle:
    c.start(bundle, 0); time.sleep(6)
    print('FRAMES', frames[0]); [print(' H', h) for h in hdrs]
print('EVENT TYPES', dict(types))
c.close()
