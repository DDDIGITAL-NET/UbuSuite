#!/usr/bin/env python3
# Traduzioni: testi sorgente in inglese marcati _("..."), N_("...") e ngettext("uno", "molti", n) (Python).
# po/<lingua>.po -> locale/<lingua>/LC_MESSAGES/<dominio>.mo, senza gettext-tools (stesso spirito di UbuWidgets build-mo.py).
# Uso: po/build-mo.py DOMINIO [--check] [--pot] [--out CARTELLA]
#   --check  verifica soltanto: ogni testo marcato tradotto in ogni lingua, segnaposto {..}/%s uguali
#   --pot    riscrive po/DOMINIO.pot (modello per nuove lingue) e aggiunge a ogni .po i testi nuovi, vuoti
# Plurali: msgid_plural / msgstr[N] con la riga Plural-Forms di ogni lingua (PLURALS qui sotto).
# Esce con 1 se manca una traduzione o i segnaposto non coincidono. Vedi ubuos/docs/traduzioni.md
import ast, glob, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ("tests/", "dist/", "po/", "locale/", "presets/")
PH = re.compile(r"\{[^{}]*\}|%[sd]")
EXTRA = ("run.py",)
# regole dei plurali gettext per lingua (indice della forma da usare)
PLURALS = {"it": "nplurals=2; plural=(n != 1);", "fr": "nplurals=2; plural=(n > 1);", "de": "nplurals=2; plural=(n != 1);",
           "nl": "nplurals=2; plural=(n != 1);", "pl": "nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);",
           "ru": "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);",
           "zh_CN": "nplurals=1; plural=0;", "ja": "nplurals=1; plural=0;"}


def files(ext):
    for f in sorted(glob.glob("**/*" + ext, root_dir=ROOT, recursive=True)):
        if not f.startswith(SKIP):
            yield f
    if ext == ".py":
        yield from (f for f in EXTRA if os.path.isfile(os.path.join(ROOT, f)))


def msgids():
    ids, plurals = {}, {}
    for f in files(".py"):
        for n in ast.walk(ast.parse(open(os.path.join(ROOT, f), encoding="utf-8").read())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "ngettext" and len(n.args) >= 2:
                a, b = n.args[0], n.args[1]
                if not all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in (a, b)):
                    sys.exit(f"{f}:{n.lineno}: ngettext() vuole due testi fissi")
                ids.setdefault(a.value, f"{f}:{n.lineno}")
                plurals[a.value] = b.value
                continue
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_", "N_") and n.args:
                a = n.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    ids.setdefault(a.value, f"{f}:{n.lineno}")
                elif isinstance(a, (ast.JoinedStr, ast.BinOp)):
                    sys.exit(f"{f}:{n.lineno}: _() vuole un testo fisso, non {ast.unparse(a)}")
                # _(variabile): testo marcato altrove con _() o N_(), si traduce a runtime
    return ids, plurals


def po_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def load_po(path):
    """{msgid: msgstr} da un .po semplice (niente contesti); i plurali sono msgstr[0..n] uniti da \\0."""
    tr, cur, key = {}, {}, None
    def flush():
        if "msgid" in cur and cur["msgid"]:
            forms = [v for k, v in sorted(cur.items()) if k.startswith("msgstr[")]
            tr[cur["msgid"]] = "\0".join(forms) if forms else cur.get("msgstr", "")
        cur.clear()
    for line in open(path, encoding="utf-8").read().splitlines() + [""]:
        line = line.strip()
        if line.startswith("msgid "):
            flush(); key = "msgid"; cur[key] = ast.literal_eval(line[6:])
        elif line.startswith("msgid_plural "):
            key = "msgid_plural"; cur[key] = ast.literal_eval(line[13:])
        elif line.startswith("msgstr["):
            key = line[:line.index("]") + 1]; cur[key] = ast.literal_eval(line[line.index("]") + 2:])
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


def nplurals(lang):
    return int(re.match(r"nplurals=(\d)", PLURALS[lang]).group(1))


def entry(i, src, plurals, n):
    """Voce vuota di un .po (con le forme plurali se il testo ne ha)."""
    if i in plurals:
        return (f"#: {src}\nmsgid {po_str(i)}\nmsgid_plural {po_str(plurals[i])}\n"
                + "".join(f'msgstr[{k}] ""\n' for k in range(n)))
    return f"#: {src}\nmsgid {po_str(i)}\nmsgstr \"\"\n"


def main():
    args = sys.argv[1:]
    domain = args[0]
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(ROOT, "locale")
    ids, plurals = msgids()
    pos = sorted(glob.glob(os.path.join(ROOT, "po", "*.po")))
    if "--pot" in args:
        with open(os.path.join(ROOT, "po", domain + ".pot"), "w", encoding="utf-8") as fh:
            fh.write('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n')
            for i, src in ids.items():
                fh.write(entry(i, src, plurals, 2) + "\n")
        for p in pos:
            have = load_po(p)
            new = [i for i in ids if i not in have]
            if new:
                with open(p, "a", encoding="utf-8") as fh:
                    for i in new:
                        fh.write("\n" + entry(i, ids[i], plurals, nplurals(os.path.basename(p)[:-3])))
    ok = True
    for p in pos:
        lang = os.path.basename(p)[:-3]
        tr = load_po(p)
        n = nplurals(lang)
        missing = [f"{ids[i]}: {i!r}" for i in ids
                   if not tr.get(i) or (i in plurals and (len(tr[i].split("\0")) != n or not all(tr[i].split("\0"))))]
        bad = [repr(k) for k, v in tr.items() if v and any(sorted(PH.findall(k)) != sorted(PH.findall(f)) for f in v.split("\0"))]
        unused = [repr(k) for k in tr if k not in ids]
        for title, lst in (("mancanti", missing), ("segnaposto diversi", bad)):
            if lst:
                ok = False
                print(f"{lang}: {title} ({len(lst)}):\n  " + "\n  ".join(lst))
        if unused:
            print(f"{lang}: non più usati ({len(unused)}), da togliere:\n  " + "\n  ".join(unused))
        if "--check" not in args:
            cat = {"": f"Content-Type: text/plain; charset=UTF-8\nLanguage: {lang}\nPlural-Forms: {PLURALS[lang]}\n"}
            cat.update({(k + "\0" + plurals[k] if k in plurals else k): v for k, v in tr.items() if k in ids and v})
            write_mo(os.path.join(out, lang, "LC_MESSAGES", f"{domain}.mo"), cat)
        print(f"{lang}: {len(ids) - len(missing)}/{len(ids)} tradotti")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
