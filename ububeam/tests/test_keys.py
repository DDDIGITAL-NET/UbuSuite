# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
import os, sys
os.environ['LANGUAGE'] = 'C'   # i testi in inglese, qualunque sia la lingua del sistema
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam.keys import key_to_cg, mods_of, status_it

assert key_to_cg(30) == 0                      # tasto A: CGKeyCode 0 non deve sparire
assert key_to_cg(29, True) == 55 and key_to_cg(29, False) == 59     # Ctrl -> Cmd (o Control)
assert key_to_cg(125, True) == 59 and key_to_cg(125, False) == 55   # Super -> Control (o Cmd)
assert key_to_cg(9999) is None
assert mods_of(True, True, True, True, True) == 1 | 8 | 4 | 2
assert mods_of(False, True, False, False, True) == 8      # Ctrl locale = Cmd remoto
assert mods_of(False, True, False, False, False) == 2     # senza scambio resta Ctrl
assert status_it('设备代码不存在或访问密码错误') == 'Wrong PIN'
assert status_it('boh') == 'boh'
# il core antepone «connect failed: »: il testo mostrato non deve contenerlo
assert status_it('connect failed: 设备代码不存在或访问密码错误') == 'Wrong PIN'
assert status_it('connect failed: QUIC connection error: timed out') == 'Connection timed out: the Mac is not responding'
assert status_it('connect failed: WAN / P2P error: DNS resolve failed for mac.local:39581: x') == 'Address not found: check the Mac’s address'
assert status_it('connect failed: WAN / P2P error: no IP addresses resolved for mac.local') == 'Address not found: check the Mac’s address'
assert status_it('connect failed: altro') == 'altro'
print('keys ok')
