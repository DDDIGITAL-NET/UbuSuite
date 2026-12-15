# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Logica di UbuFlow, senza systemd né socket veri."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam import flow as fl

d = tempfile.mkdtemp()
p = os.path.join(d, 'm.json')
assert fl.load_mode(p) == 'off'
fl.save_mode('mouse', p); assert fl.load_mode(p) == 'mouse'
assert fl.transition('apps', 'mouse') == ['close_beam', 'start_mouse']
assert fl.transition('mouse', 'apps') == ['stop_mouse', 'wait_mouse_stopped']
assert 'Restart=no' in fl.unit_text('/x') and 'StandardOutput=null' in fl.unit_text('/x')
assert fl.firewall_args('192.0.2.1') == 'allow from 192.0.2.1 to any port 4242 proto udp'.split()
assert fl.firewall_args('a; rm -rf') == ['allow', '4242/udp']
seen = []


def finto(argv, **_k):
    seen.append(argv)
    return type('R', (), {'returncode': 126})()


assert fl.firewall_allow('192.0.2.1', run=finto) == 126   # mai pkexec vero nei test
assert seen == [['pkexec', '/usr/sbin/ufw', *fl.firewall_args('192.0.2.1')]]
assert fl.normalize_fp('AB' * 32) == ':'.join(['ab'] * 32) and fl.normalize_fp('no') is None
st = fl.new_state()
fl.apply(st, fl.parse_line('{"Enumerate":[[0,{"hostname":"h","pos":"right"},{"active":true,"alive":true}]]}'))
assert fl.connection(st, 'h') == 'connected' and fl.mac_position(st, 'h') == 'right'
assert fl.parse_line('{rotto') is None
print('flow ok')
