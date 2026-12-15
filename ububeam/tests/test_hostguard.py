# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam.core import Core

c = Core.__new__(Core)   # senza libreria: il controllo scatta prima di toccarla
for bad in ('123456789', '123-456-789', ' 123 456 789 ', 'openuu://abc', 'OpenUU://x'):
    try:
        c.connect(bad, 1, 'p', None, None, None)
    except ValueError:
        continue
    raise AssertionError(bad)
print('hostguard ok')
