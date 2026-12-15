# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam import settings

d = tempfile.mkdtemp()
def load(text):
    p = os.path.join(d, 'x.json')
    open(p, 'w').write(text)
    return settings.load(p)

assert load('[]') == settings.DEFAULTS                      # JSON valido ma non un oggetto
assert load('null') == settings.DEFAULTS
assert load('{rotto') == settings.DEFAULTS                  # JSON rovinato
assert load('{"quality": "a"}')['quality'] == 0             # tipo sbagliato
assert load('{"quality": 99}')['quality'] == 0              # fuori intervallo
assert load('{"quality": 3, "host": "h", "x": 1}') == dict(settings.DEFAULTS, quality=3, host='h')
assert settings.load(os.path.join(d, 'manca.json')) == settings.DEFAULTS
p = os.path.join(d, 's.json'); settings.save({'host': 'a', 'port': 1, 'quality': 2, 'cmd_as_ctrl': False}, p)
assert settings.load(p) == {'host': 'a', 'port': 1, 'quality': 2, 'cmd_as_ctrl': False, 'schema': 2}

# porta di serie allineata a UbuBeam Host; il vecchio 39481 salvato in automatico passa a 39581, una volta sola
assert settings.DEFAULTS['port'] == 39581
assert load('{"port": 39481}')['port'] == 39581
assert load('{"port": 5000}')['port'] == 5000                          # scelta personale: resta
assert load('{"port": 39481, "schema": 2}')['port'] == 39481           # rimessa a mano dopo: resta
p = os.path.join(d, 'm.json'); settings.save(load('{"port": 39481}'), p); assert settings.load(p)['port'] == 39581
print('settings ok')
