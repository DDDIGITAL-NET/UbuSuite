#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Traduzioni: testi sorgente in italiano marcati _("...") (Python), T("...") (JS) o testo/title/aria-label/placeholder (HTML).
# po/<lingua>.po -> locale/<lingua>/LC_MESSAGES/<dominio>.mo, senza gettext-tools (stesso spirito di UbuWidgets build-mo.py.
# Uso: po/build-mo.py DOMINIO [--check] [--pot] [--out CARTELLA]
#   --check  verifica soltanto: ogni testo marcato tradotto in ogni lingua, segnaposto {..}/%s uguali
#   --pot    riscrive po/DOMINIO.pot (modello per nuove lingue) e aggiunge a ogni .po i testi nuovi, vuoti
# Esce con 1 se manca una traduzione o i segnaposto non coincidono. Vedi ubuos/docs/traduzioni.md
import ast, glob, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ("tests/", "dist/", "po/", "locale/", "presets/", "ububeam/")   # ububeam ha le sue traduzioni
PH = re.compile(r"\{[^{}]*\}|%[sd]")
EXTRA = ("ubusuite-app", "terminali/terminale-a-colori")


def files(ext):
    for f in sorted(glob.glob("**/*" + ext, root_dir=ROOT, recursive=True)):
        if not f.startswith(SKIP):
            yield f
    if ext == ".py":
        yield from (f for f in EXTRA if os.path.isfile(os.path.join(ROOT, f)))


def msgids():
    ids = {}
    for f in files(".py"):
        for n in ast.walk(ast.parse(open(os.path.join(ROOT, f), encoding="utf-8").read())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_", "N_") and n.args:
                a = n.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    ids.setdefault(a.value, f"{f}:{n.lineno}")
                elif isinstance(a, (ast.JoinedStr, ast.BinOp)):
                    sys.exit(f"{f}:{n.lineno}: _() vuole un testo fisso, non {ast.unparse(a)}")
                # _(variabile): testo marcato altrove con _() o N_(), si traduce a runtime
    js = re.compile(r"""\bT\(\s*(["'`])((?:\\.|(?!\1).)*)\1""")
    for f in files(".js"):
        for m in js.finditer(open(os.path.join(ROOT, f), encoding="utf-8").read()):
            ids.setdefault(ast.literal_eval('"' + m.group(2).replace('"', '\\"') + '"'), f)
    for f in files(".html"):
        h = re.sub(r"<(script|style)\b.*?</\1>", "", open(os.path.join(ROOT, f), encoding="utf-8").read(), flags=re.S)
        for m in re.finditer(r'\b(?:title|aria-label|placeholder)="([^"]+)"|>([^<>]*[A-Za-z][^<>]*)<', h):
            s = (m.group(1) or m.group(2)).strip()
            if s and s not in ("OK"):
                ids.setdefault(s, f)
    return ids


def po_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def load_po(path):
    """{msgid: msgstr} da un .po semplice (niente plurali né contesti)."""
    tr, cur, key = {}, {}, None
    def flush():
        if "msgid" in cur and cur["msgid"]:
            tr[cur["msgid"]] = cur.get("msgstr", "")
        cur.clear()
    for line in open(path, encoding="utf-8").read().splitlines() + [""]:
        line = line.strip()
        if line.startswith("msgid "):
            flush(); key = "msgid"; cur[key] = ast.literal_eval(line[6:])
        elif line.startswith("msgstr "):
            key = "msgstr"; cur[key] = ast.literal_eval(line[7:])
        elif line.startswith('"') and key:
            cur[key] += ast.literal_eval(line)
        elif not line:
            flush(); key = None
    return tr


def write_mo(path, cat):
    keys = sorted(cat)
    kb = [k.encode() for k in keys]
    vb = [cat[k].encode() for k in keys]
    n = len(keys)
    so = 28 + n * 16
    tk, tv, data = [], [], b""
    for b in kb:
        tk.append((len(b), so + len(data))); data += b + b"\0"
    for b in vb:
        tv.append((len(b), so + len(data))); data += b + b"\0"
    out = struct.pack("<7I", 0x950412de, 0, n, 28, 28 + n * 8, 0, 0)
    out += b"".join(struct.pack("<2I", *e) for e in tk + tv)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(out + data)


def main():
    args = sys.argv[1:]
    domain = args[0]
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(ROOT, "locale")
    ids = msgids()
    pos = sorted(glob.glob(os.path.join(ROOT, "po", "*.po")))
    if "--pot" in args:
        with open(os.path.join(ROOT, "po", domain + ".pot"), "w", encoding="utf-8") as fh:
            fh.write('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n')
            for i, src in ids.items():
                fh.write(f"#: {src}\nmsgid {po_str(i)}\nmsgstr \"\"\n\n")
        for p in pos:
            have = load_po(p)
            new = [i for i in ids if i not in have]
            if new:
                with open(p, "a", encoding="utf-8") as fh:
                    for i in new:
                        fh.write(f"\n#: {ids[i]}\nmsgid {po_str(i)}\nmsgstr \"\"\n")
    ok = True
    for p in pos:
        lang = os.path.basename(p)[:-3]
        tr = load_po(p)
        missing = [f"{ids[i]}: {i!r}" for i in ids if not tr.get(i)]
        bad = [repr(k) for k, v in tr.items() if v and sorted(PH.findall(k)) != sorted(PH.findall(v))]
        unused = [repr(k) for k in tr if k not in ids]
        for title, lst in (("mancanti", missing), ("segnaposto diversi", bad)):
            if lst:
                ok = False
                print(f"{lang}: {title} ({len(lst)}):\n  " + "\n  ".join(lst))
        if unused:
            print(f"{lang}: non più usati ({len(unused)}), da togliere:\n  " + "\n  ".join(unused))
        if "--check" not in args:
            cat = {"": f"Content-Type: text/plain; charset=UTF-8\nLanguage: {lang}\n"}
            cat.update({k: v for k, v in tr.items() if k in ids and v})
            write_mo(os.path.join(out, lang, "LC_MESSAGES", f"{domain}.mo"), cat)
        print(f"{lang}: {len(ids) - len(missing)}/{len(ids)} tradotti")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
