# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""identity.json contiene le chiavi private del dispositivo: cartella 0700 e file 0600, anche se esistevano già larghi."""
import os, stat, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ububeam import core

if not any(p and os.path.exists(p) for p in core.LIB_PATHS):
    print('SALTATO  test_core_perms: manca la libreria (compilala con packaging/build-ffi.sh o imposta UBUBEAM_LIB)'); sys.exit(0)
os.umask(0o002)
d = os.path.join(tempfile.mkdtemp(), 'ububeam')
for _giro in (1, 2):   # 1: creazione; 2: file già presente con permessi larghi
    c = core.Core(d, 'prova')
    c.close()
    f = os.path.join(d, 'identity.json')
    assert stat.S_IMODE(os.stat(d).st_mode) == 0o700, oct(os.stat(d).st_mode)
    assert stat.S_IMODE(os.stat(f).st_mode) == 0o600, oct(os.stat(f).st_mode)
    os.chmod(d, 0o775); os.chmod(f, 0o664)
print('core perms ok')
