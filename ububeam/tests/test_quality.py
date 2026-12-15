# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam.quality import plan

MAC = (5120, 2880)
p = plan(0, (1400, 900), MAC)
assert p['long_edge'] == 1408 and p['long_edge'] % 16 == 0 and p['fps'] == 60, p
assert plan(0, (1400, 900), MAC, rtt_ms=80)['fps'] == 30
assert plan(0, (1400, 900), MAC, rtt_ms=45)['fps'] == 45
assert plan(0, (1400, 900), MAC, rtt_ms=30)['fps'] == 60
assert plan(0, (8000, 4500), None)['long_edge'] == 3840           # tetto
assert plan(0, (3000, 2000), (2560, 1440))['long_edge'] == 2560   # non oltre il nativo
a = plan(1, (1400, 900), MAC)
assert a['long_edge'] == 3840 and a['fps'] == 60 and a['kbps'] == 52254, a
assert plan(1, (1400, 900), (2560, 1440))['long_edge'] == 2560
assert plan(1, (1400, 900), None)['long_edge'] == 1408
assert plan(2, (3000, 2000), MAC)['long_edge'] == 1920
f, e = plan(3, (3000, 2000), MAC), plan(2, (3000, 2000), MAC)
assert f['long_edge'] == 1920 and abs(f['kbps'] - e['kbps'] * 0.7) <= 1
b = plan(4, (3000, 2000), MAC)
assert b['long_edge'] == 1280 and b['fps'] == 30 and b['kbps'] >= 1000, b
assert plan(0, (0, 0), None)['long_edge'] == 1920
assert plan(0, None, None)['long_edge'] == 1920
assert plan(0, (0, 0), (1920, 1080))['long_edge'] == 1920
assert plan(0, (320, 200), None)['kbps'] == 1500                  # minimo
assert plan(0, (3840, 2880), None)['kbps'] == 40000               # massimo
assert plan(4, (1280, 100), None)['kbps'] == 1000
print('quality ok')
