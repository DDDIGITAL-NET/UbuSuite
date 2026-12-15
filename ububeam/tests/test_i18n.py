# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Traduzioni: ogni testo marcato è tradotto in tutte le lingue (segnaposto e forme plurali giusti), nessun testo
italiano fuori dai cataloghi, la lingua segue quella di sistema (inglese di ripiego), il .desktop è tradotto. Senza display."""
import ast, glob, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "ububeam"
LANGS = {"it", "fr", "de", "nl", "pl", "ru", "zh_CN", "ja"}
LOC = tempfile.mkdtemp()
IT = re.compile(r"\b(il|gli|della|dei|che|non|per|con|una|sono|questo|questa|nessun[ao]?|apri|chiudi|annulla|salva|"
                r"impostazioni|errore|scegli|rimuovi|copia|collegat[oi]|spento|finestr[ae]|impronta|consenti|più|già|può)\b|[àèìòù]", re.I)
# avviso «non affiliato» fisso in italiano e inglese nella finestra Informazioni: volutamente non tradotto
FIXED = ("Progetto indipendente",)

# 1. cataloghi completi, segnaposto uguali, plurali con il numero di forme della lingua; .mo in una cartella temporanea
out = subprocess.run([sys.executable, os.path.join(ROOT, "po", "build-mo.py"), DOMAIN, "--out", LOC], capture_output=True, text=True)
print(out.stdout)
assert out.returncode == 0, out.stdout + out.stderr
assert "non più usati" not in out.stdout, out.stdout
assert {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "po", "*.po"))} == LANGS

# 2. nessun testo italiano nel codice fuori da _(): né stringhe Python (escluse docstring)
bad = []
for f in glob.glob(os.path.join(ROOT, DOMAIN, "*.py")):
    t = ast.parse(open(f, encoding="utf-8").read())
    docs = {id(n.body[0].value) for n in ast.walk(t) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
            and n.body and isinstance(n.body[0], ast.Expr)}
    for n in ast.walk(t):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and IT.search(n.value) \
                and not n.value.startswith(FIXED) and not re.search(r"[一-鿿]", n.value):  # regex del core in cinese
            bad.append(f"{os.path.relpath(f, ROOT)}:{n.lineno}: {n.value[:60]!r}")
assert not bad, "testi italiani non marcati:\n" + "\n".join(bad)

# 3. la lingua di sistema sceglie il catalogo; inglese per le altre; plurali; stati del core
code = ("import sys; sys.path.insert(0, %r); import ububeam.i18n as I; I.LOCALEDIR=%r; import gettext;"
        "t=gettext.translation(I.DOMAIN, I.LOCALEDIR, fallback=True); I._=t.gettext; I.ngettext=t.ngettext;"
        "print(t.gettext('Wrong PIN')); print(t.ngettext('{n} window','{n} windows',5).format(n=5));"
        "print(t.ngettext('{n} window','{n} windows',1).format(n=1))") % (ROOT, LOC)
want = {"it_IT.UTF-8": ("PIN errato", "5 finestre", "1 finestra"), "de_DE.UTF-8": ("Falsche PIN", "5 Fenster", "1 Fenster"),
        "ru_RU.UTF-8": ("Неверный PIN", "5 окон", "1 окно"), "pl_PL.UTF-8": ("Błędny PIN", "5 okien", "1 okno"),
        "ja_JP.UTF-8": ("PIN が違います", "5 個のウィンドウ", "1 個のウィンドウ"),
        "zh_CN.UTF-8": ("PIN 错误", "5 个窗口", "1 个窗口"),
        "pt_BR.UTF-8": ("Wrong PIN", "5 windows", "1 window"), "C.UTF-8": ("Wrong PIN", "5 windows", "1 window")}
for loc, exp in want.items():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LANG", "LC_"))}
    env["LANGUAGE"] = loc
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and tuple(r.stdout.splitlines()) == exp, (loc, r.stdout, r.stderr)

# 4. il .desktop ha Comment e Keywords in tutte le lingue
d = open(os.path.join(ROOT, "io.github.ubuthemes.UbuBeam.desktop.in"), encoding="utf-8").read()
for key in ("Comment", "Keywords"):
    assert {m for m in re.findall(rf"^{key}\[(\w+)\]=", d, re.M)} == LANGS, key
print("ok")
