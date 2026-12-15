# SPDX-License-Identifier: GPL-3.0-or-later
"""Testi del codice in italiano; po/<lingua>.po compilati in .mo (po/build-mo.py). Altre lingue: inglese; locale C: italiano."""
import gettext
import os

_here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "locale")
_lingue = next((os.environ[v] for v in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), "C").split(":")
if _lingue[0].split(".")[0] not in ("C", "POSIX"):
    _lingue.append("en")  # chi parla una lingua che non abbiamo legge l'inglese
_ = gettext.translation("ubusuite", _here if os.path.isdir(_here) else None, languages=_lingue, fallback=True).gettext


def N_(s):
    return s
