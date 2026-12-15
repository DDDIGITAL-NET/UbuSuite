# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Traduzioni: testi del codice in inglese, cataloghi po/<lingua>.po compilati in .mo (come UbuScale e UbuShift).
La lingua è quella di sistema (LANGUAGE, LC_ALL, LC_MESSAGES, LANG); senza catalogo resta l'inglese."""
import gettext
import os

DOMAIN = "ububeam"
_here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "locale")
LOCALEDIR = _here if os.path.isdir(_here) else None  # dai sorgenti: ./locale; installata: /usr/share/locale
_t = gettext.translation(DOMAIN, LOCALEDIR, fallback=True)
_ = _t.gettext
ngettext = _t.ngettext


def N_(s):
    """Marca un testo da tradurre più tardi (con _() al momento dell'uso) senza tradurlo qui."""
    return s
