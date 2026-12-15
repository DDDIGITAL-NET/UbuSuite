# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""«Usa nel terminale di UbuRemote»: il file dei colori che UbuRemote passa a xterm.js. HOME finta, niente dconf vero."""
import importlib.machinery
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest

RADICE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "terminali")
CASA = tempfile.mkdtemp(prefix="ubutest-colori-")
os.environ.update(HOME=CASA, XDG_DATA_HOME=CASA + "/dati", XDG_CONFIG_HOME=CASA + "/config", GSETTINGS_BACKEND="memory",
                  UBU_TERMINALI_MOTORE=os.path.join(RADICE, "ubu-terminali-colori"))
sys.dont_write_bytecode = True


def carica(nome):
    lettore = importlib.machinery.SourceFileLoader("x", os.path.join(RADICE, nome))
    modulo = importlib.util.module_from_spec(importlib.util.spec_from_loader("x", lettore))
    lettore.exec_module(modulo)
    return modulo


class Colori(unittest.TestCase):
    def test_il_tema_scelto_diventa_un_profilo_di_xterm(self):
        app = carica("terminale-a-colori")
        m = app.motore()
        m.SISTEMA = os.path.join(RADICE, "colori.json")
        prima = m.scelta
        app.per_uburemote(m, "oceano", "scuro")
        with open(CASA + "/dati/ubu-terminali-colori.uburemote") as f:
            t = json.load(f)
        self.assertEqual((t["background"], t["foreground"]), ("#1a2332", "#f1faee"))
        self.assertEqual(len(t), 19)
        self.assertTrue(all(re.fullmatch("#[0-9a-fA-F]{6}", v) for v in t.values()))
        self.assertIs(m.scelta, prima)  # non cambia la scelta del terminale del desktop
        self.assertFalse(os.path.exists(CASA + "/dati/ubu-terminali-colori.tema"))


if __name__ == "__main__":
    unittest.main()
