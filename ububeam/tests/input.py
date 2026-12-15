# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prova input su un TextEdit vuoto del Mac: click, testo, Invio, frecce, Cmd+A/Cmd+C. PIN da UBUBEAM_PIN.
Uso: UBUBEAM_PIN=... input.py HOST PORT [BUNDLE]"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam.core import Core
from ububeam.keys import EVDEV_TO_CG

host, port = sys.argv[1], int(sys.argv[2])
bundle = sys.argv[3] if len(sys.argv) > 3 else 'com.apple.TextEdit'
pin = os.environ['UBUBEAM_PIN']
ROWS = {'qwertyuiop': 16, 'asdfghjkl': 30, 'zxcvbnm': 44}     # evdev della prima lettera di ogni riga
CHAR = {c: EVDEV_TO_CG[b + i] for row, b in ROWS.items() for i, c in enumerate(row)}
CHAR.update({d: EVDEV_TO_CG[2 + i] for i, d in enumerate('1234567890')}); CHAR[' '] = EVDEV_TO_CG[57]
SHIFT, CMD, ENTER, LEFT, BACK = 56, 55, 36, 123, 51

st, apps, topo, frames = [], [], {}, [0]
c = Core(os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ububeam-input'), 'UbuBeam-input')
def ctrl(e):
    if e.get('type') == 'list_apps_resp': apps[:] = e['apps']
    elif e.get('type') == 'window_topology':
        for w in e['windows']: topo[w['window_id']] = (w['width'], w['height'], w['title'])
c.connect(host, port, pin, ctrl, lambda *a: frames.__setitem__(0, frames[0] + 1), lambda s: st.append(s))
time.sleep(4); c.apps(False); time.sleep(2)
app = next((a for a in apps if a['bundle_id'] == bundle), None)
print('connesso:', any('connected' in s for s in st), '| app trovata:', bool(app), '| finestre:', [(w['window_id'], w['title']) for w in (app or {}).get('windows', [])])
if not app or not app['windows']:
    c.close(); sys.exit('TextEdit non aperto o non trovato')
win = app['windows'][0]['window_id']
c.start(bundle, win); time.sleep(3)
w, h, title = topo.get(win, (800, 600, '?'))
print('sessione: finestra', win, title, w, 'x', h, '| frame', frames[0])
def key(code, mods=0, wait=.05):
    c.key(win, code, True, False, mods); time.sleep(.03); c.key(win, code, False, False, 0); time.sleep(wait)
def typ(s):
    for ch in s:
        up = ch.isupper(); key(CHAR[ch.lower()], 1 if up else 0, .06)
c.mouse(win, w / 2, h / 2, 0); time.sleep(.2)
c.mouse(win, w / 2, h / 2, 1, 0, 1, 0); time.sleep(.05); c.mouse(win, w / 2, h / 2, 2, 0, 1, 0); time.sleep(.4)
typ('Ciao Mac prova UbuBeam 123'); key(ENTER); typ('riga due')
for _ in range(3): key(LEFT)
typ('x')                      # 3 frecce a sinistra da "riga due": cursore prima di "due" -> "riga xdue"
key(CHAR['a'], 8)             # Cmd+A (modificatore 8)
time.sleep(1)
print('ATTESO nel documento: "Ciao Mac prova UbuBeam 123" / "riga xdue" (poi tutto selezionato). Inviati: click, testo, Invio, 3x freccia sinistra, x, Cmd+A')
c.stop(win); time.sleep(1); c.close()
