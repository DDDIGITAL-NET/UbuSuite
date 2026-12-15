#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""ubu-terminali-colori con dpkg, dconf e gli schemi veri dei terminali. Solo nella radice usa e getta."""
import ast
import glob
import os
import shlex
import subprocess
import sys

# Fuori dalla radice usa e getta (tests/run.sh) gira in sola-unità: HOME/XDG temporanei, dconf e bus isolati,
# lo script dai sorgenti; si salta quello che richiede root (apt/dpkg, programma installato, UbuSuite, traduzioni).
UNIT = not os.path.exists("/PROVA-USA-E-GETTA")
if UNIT and "UBU_UNIT_HOME" not in os.environ:
    import shutil
    import tempfile
    h = tempfile.mkdtemp(prefix="ubutest-terminali-")
    os.makedirs(h + "/run", mode=0o700)
    env = dict(os.environ, UBU_UNIT_HOME=h, HOME=h, XDG_CONFIG_HOME=h + "/.config", XDG_DATA_HOME=h + "/.local/share",
               XDG_CACHE_HOME=h + "/.cache", XDG_RUNTIME_DIR=h + "/run")  # HOME prima: dbus e dconf partono dopo
    for k in ("DBUS_SESSION_BUS_ADDRESS", "LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        env.pop(k, None)  # la lingua della prova è LANG=de_DE, non quella dell'host
    try:
        rc = subprocess.run(["dbus-run-session", "--", sys.executable, os.path.abspath(__file__)], env=env, timeout=300).returncode
    except subprocess.TimeoutExpired:
        rc = "timeout: la prova non è terminata in 300 s"
    shutil.rmtree(h, ignore_errors=True)
    sys.exit(rc)
if not UNIT and "DBUS_SESSION_BUS_ADDRESS" not in os.environ:  # dconf vero, non quello in memoria
    os.execvp("dbus-run-session", ["dbus-run-session", "--", sys.executable, os.path.abspath(__file__)])
os.environ.update(UBU_TERMINALI_PROVA="1", LANG="de_DE.UTF-8")
if not UNIT:
    os.environ["XDG_RUNTIME_DIR"] = "/tmp"

CMD = "/usr/libexec/ubu-terminali-colori"
SORGENTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "terminali")
HOME = os.environ["HOME"] if UNIT else "/root"
AVVIO = HOME + "/.config/autostart/ubu-terminali-colori-pulizia.desktop"
PALETTE = HOME + "/.local/share/org.gnome.Ptyxis/palettes"
errori = []


def prova(nome, ok, extra=""):
    print(("ok   " if ok else "NO   ") + nome + ("" if ok else f"  {extra}"))
    if not ok:
        errori.append(nome)


def run(*c):
    p = subprocess.run(c, capture_output=True, text=True)
    if p.returncode:  # senza, un fallimento del comando non dice perché
        sys.stderr.write(p.stderr)
        p.check_returncode()
    return p.stdout.strip()


CARICA = ("import importlib.machinery as M, importlib.util as U, sys\n"
          "l = M.SourceFileLoader('ubutc', sys.argv[1]); m = U.module_from_spec(U.spec_from_loader('ubutc', l)); l.exec_module(m)\n"
          "m.SISTEMA = sys.argv[2]; m.main(sys.argv[3:])\n")


def cmd(*a, pacchetto=True):
    """Lo script: quello installato nella radice; in sola-unità quello dei sorgenti, col pacchetto finto presente o no."""
    if not UNIT:
        return run(CMD, *a)
    colori = os.path.join(SORGENTE, "colori.json") if pacchetto else "/nessun-pacchetto/colori.json"
    return run(sys.executable, "-I", "-c", CARICA, os.path.join(SORGENTE, "ubu-terminali-colori"), colori, *a)


def leggi(*a):
    v = run("gsettings", "get", *a)
    return ast.literal_eval(v.removeprefix("@as "))


GT = ("org.gnome.Terminal.ProfilesList", "list", "default", "org.gnome.Terminal.Legacy.Profile",
      "/org/gnome/terminal/legacy/profiles:/:", "visible-name", "org.gnome.Terminal.desktop")
PT = ("org.gnome.Ptyxis", "profile-uuids", "default-profile-uuid", "org.gnome.Ptyxis.Profile",
      "/org/gnome/Ptyxis/Profiles/", "label", "org.gnome.Ptyxis.desktop")
schemi = run("gsettings", "list-schemas").split()
terminali = [t for t in (GT, PT) if t[0] in schemi]
prova("c'è almeno un terminale", terminali)
if not UNIT:
    sys.path.insert(0, "/src")
    from ubusuite import VERSION  # noqa: E402  in dist/ possono restare i .deb di prima

    deb = f"/src/dist/ubu-terminali-colori_{VERSION}_all.deb"
    run("apt-get", "install", "-y", "-qq", deb)
prova("il pacchetto non tocca l'utente", not os.path.exists(AVVIO) and not os.path.exists(HOME + "/.config/dconf"))
prova("senza avvio, la pulizia non fa niente", cmd("--pulizia") == "")

prima = {}
for app, elenco, pred, *_ in terminali:
    prima[app] = (leggi(app, elenco), leggi(app, pred))
if GT in terminali:  # un profilo dell'utente con lo stesso nome di uno nostro
    run("gsettings", "set", f"{GT[3]}:{GT[4]}{prima[GT[0]][1]}/", "visible-name", "Violett")

cmd()
cmd()
nostri = {}
for t in terminali:
    app, elenco, pred, schema, base, nome, desktop = t
    ora = leggi(app, elenco)
    vecchi, predefinito = prima[app]
    nostri[app] = [u for u in ora if u not in vecchi]
    if t is PT:  # utente nuovo: più il profilo neutro che fa da predefinito
        predefinito = leggi(app, pred)
        prima[app] = ([predefinito], predefinito)
        nostri[app] = [u for u in ora if u != predefinito]
        prova("Ptyxis: il predefinito non è uno dei nostri", ora[0] == predefinito and len(predefinito) == 32)
    prova(f"{app}: 21 profili (venti aspetti e Stile UbuOS), una volta sola", len(nostri[app]) == 21 and len(set(ora)) == len(ora), ora)
    prova(f"{app}: predefinito invariato", leggi(app, pred) == predefinito)
    nomi = [leggi(f"{schema}:{base}{u}/", nome) for u in nostri[app]]
    prova(f"{app}: nomi nella lingua dell'utente", "Bernstein" in nomi, nomi)
    if t is GT:
        prova("nome già usato: il nostro si distingue", "Violett (Ubu)" in nomi, nomi)
    testo = open(f"{HOME}/.local/share/applications/{desktop}").read()
    gruppi = {r.split("=")[1] for r in testo.splitlines() if r.startswith("X-UbuOS-Group=")}
    prova(f"{app}: voci nelle quattro categorie",
          testo.count("[X-UbuOS Color ") == 20 and gruppi == {"dark", "light", "retro", "clear"})
    prova(f"{app}: quattro voci nel menu normale", all(f"[Desktop Action {i}]" in testo for i in
                                                        ("viola", "verde", "rosso", "vetro")))
    from gi.repository import Gio
    info = Gio.DesktopAppInfo.new_from_filename(f"{HOME}/.local/share/applications/{desktop}")
    prova(f"{app}: GLib legge il .desktop", info is not None and "viola" in info.list_actions())
if PT in terminali:
    prova("Ptyxis: 21 tavolozze", len(glob.glob(PALETTE + "/ubu-*.palette")) == 21)
    prova("Ptyxis: tavolozza con [Light] e [Dark]", all("[Dark]" in open(f).read() and "[Light]" in open(f).read() for f in glob.glob(PALETTE + "/ubu-*.palette")))

app, elenco, pred, schema, base, nome, desktop = terminali[0]
cancellato = nostri[app][0]
run("gsettings", "set", app, elenco, str([u for u in leggi(app, elenco) if u != cancellato]))
run("gsettings", "set", app, pred, nostri[app][1])  # l'utente ne sceglie uno nostro
cmd()
prova("un profilo cancellato non torna", cancellato not in leggi(app, elenco))
cmd("--pulizia")
prova("pacchetto presente: la pulizia non toglie niente", len(leggi(app, elenco)) > 19)

avvio = next(r[5:] for r in open(AVVIO).read().splitlines() if r.startswith("Exec="))
if UNIT:
    cmd("--pulizia", pacchetto=False)  # pacchetto tolto: quello che fa l'accesso successivo
else:
    run("apt-get", "remove", "-y", "-qq", "ubu-terminali-colori")
    prova("rimozione: via programma e avvio di sistema",
          not os.path.exists(CMD) and not os.path.exists("/etc/xdg/autostart/ubu-terminali-colori.desktop"))
    run(*shlex.split(avvio))  # quello che fa l'accesso successivo
for app, elenco, pred, schema, base, nome, desktop in terminali:
    prova(f"{app}: elenco come prima", leggi(app, elenco) == prima[app][0], leggi(app, elenco))
    prova(f"{app}: predefinito valido", leggi(app, pred) == prima[app][1], leggi(app, pred))
    resti = run("dconf", "dump", base.rsplit("/", 1)[0] + "/")
    prova(f"{app}: niente chiavi rimaste", not any(u in resti for u in nostri[app]), resti[:300])
    prova(f"{app}: .desktop tolto", not os.path.exists(f"{HOME}/.local/share/applications/{desktop}"))
prova("niente file rimasti", not glob.glob(PALETTE + "/ubu-*") and not os.path.exists(AVVIO)
      and not os.path.exists(HOME + "/.local/share/ubu-terminali-colori"))

# la strada del Centro di UbuOS: stato, predefinito, effetti, spegni e accendi (senza root, a pacchetto presente)
import json  # noqa: E402
SPENTO = HOME + "/.local/share/ubu-terminali-colori.spento"
app, elenco, pred, schema, base, nome, desktop = terminali[0]
if not UNIT:
    run("apt-get", "install", "-y", "-qq", deb)  # qui sopra il pacchetto è stato tolto
cmd()
st = json.loads(cmd("--stato"))
prova("stato: acceso, 20 aspetti col nome in lingua, nessun predefinito nostro",
      st["acceso"] and len(st["colori"]) == 20 and "Bernstein" in [c["nome"] for c in st["colori"]] and st["predefinito"] == "", st)
vecchio = leggi(app, pred)
cmd("--predefinito", "matrix")
prova("predefinito: il terminale si apre con Matrix", json.loads(cmd("--stato"))["predefinito"] == "matrix" and leggi(app, pred) != vecchio)
tavolozza = (open(PALETTE + "/ubu-matrix.palette").read() if app == PT[0]
             else str(leggi(f"{schema}:{base}{leggi(app, pred)}/", "palette")))
prova("Matrix è di una tinta sola (niente rosso di serie)", "#e0574a" not in tavolozza and "#2cdb58" in tavolozza, tavolozza[:200])
cmd("--effetti", "opacita=0.8", "cursore=underline", "lampeggio=off")
st = json.loads(cmd("--stato"))
prova("effetti: trasparenza, cursore e lampeggio si rileggono", (st["opacita"], st["cursore"], st["lampeggio"]) == (0.8, "underline", "off"), st)
cmd("--predefinito", "")
prova("predefinito vuoto: torna il profilo di prima", leggi(app, pred) == vecchio, leggi(app, pred))
cmd("--predefinito", "matrix")
cmd("--spegni")
prova("spegni: elenco e predefinito come prima, stato spento",
      leggi(app, elenco) == prima[app][0] and leggi(app, pred) == prima[app][1] and not json.loads(cmd("--stato"))["acceso"],
      (leggi(app, elenco), leggi(app, pred)))
cmd()  # quello che fa l'accesso successivo
prova("spento: all'accesso non torna niente", leggi(app, elenco) == prima[app][0] and not glob.glob(PALETTE + "/ubu-*"))
cmd("--accendi")
prova("accendi: i venti profili tornano", len(leggi(app, elenco)) >= len(prima[app][0]) + 19 and json.loads(cmd("--stato"))["acceso"])

# segui lo stile UbuOS: i colori vengono dal foglio che gtk.css importa, chiaro o scuro
cfg = os.environ.get("XDG_CONFIG_HOME", HOME + "/.config") + "/gtk-4.0"
os.makedirs(cfg, exist_ok=True)
foglio = HOME + "/stile-prova.css"
with open(foglio, "w") as f:
    f.write(":root {\n  --accent-bg-color: #112233;\n  --window-bg-color: #fefefe;\n  --window-fg-color: #101010;\n}\n"
            "@media (prefers-color-scheme: dark) {\n  :root {\n  --window-bg-color: #0a0b0c;\n  --window-fg-color: #f0f1f2;\n  }\n}\n")
with open(cfg + "/gtk.css", "w") as f:
    f.write('@import url("file://%s"); /* ubuos-accento */\n' % foglio)
run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-dark")
cmd("--predefinito", "ubuos")
cmd("--stile")
st = json.loads(cmd("--stato"))
prova("segui lo stile: predefinito «Stile UbuOS», colori dello stile scuro",
      st["segui"] and st["predefinito"] == "ubuos" and st["stile"] == {"bg": "#0a0b0c", "fg": "#f0f1f2", "accento": "#889099"}, st)   # al buio l'accento si schiarisce
prova("stato: venti aspetti nell'elenco (lo stile ha il suo interruttore)", len(st["colori"]) == 20)
if app == GT[0]:
    profilo_ora = f"{schema}:{base}{leggi(app, pred)}/"
    prova("gnome-terminal: fondo e accento dello stile scuro",
          leggi(profilo_ora, "background-color") == "#0a0b0c" and "#889099" in str(leggi(profilo_ora, "palette")))
    run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "default")
    cmd("--stile")
    prova("gnome-terminal: cambiato lo stile, --stile ricolora (chiaro)", leggi(profilo_ora, "background-color") == "#fefefe")
else:
    testo = open(PALETTE + "/ubu-ubuos.palette").read()
    prova("Ptyxis: la tavolozza dello stile porta chiaro e scuro", "Background=#fefefe" in testo and "Background=#0a0b0c" in testo, testo[:300])
cmd("--effetti", "opacita=0.85")
cmd("--stile")
prova("ricolorare lo stile non tocca l'opacità scelta", json.loads(cmd("--stato"))["opacita"] == 0.85, cmd("--stato")[:120])
cmd("--effetti", "opacita=1")
run("gsettings", "reset", "org.gnome.desktop.interface", "color-scheme")

prova("ritocchi: margine del testo e ls senza fondo verde",
      "vte-terminal { padding" in open(os.environ.get("XDG_CONFIG_HOME", HOME + "/.config") + "/gtk-3.0/gtk.css").read()
      and "LS_COLORS" in open(HOME + "/.bashrc").read())

# benvenuto: un blocco marcato in ~/.bashrc, il resto del file non si tocca
bashrc = HOME + "/.bashrc"
with open(bashrc, "w") as f:
    f.write("alias prova='echo ciao'\n")
cmd("--benvenuto", "si")
cmd("--benvenuto", "si")
testo = open(bashrc).read()
prova("benvenuto: un solo blocco in fondo, il resto intatto",
      testo.startswith("alias prova='echo ciao'\n") and testo.count("ubu-terminali-colori: benvenuto >>>") == 1
      and "/usr/libexec/ubu-terminale-benvenuto" in testo and json.loads(cmd("--stato"))["benvenuto"], testo)
prova("benvenuto: bash legge il file senza errori", subprocess.run(["bash", "-n", bashrc]).returncode == 0)
cmd("--benvenuto", "no")
prova("benvenuto spento: .bashrc come prima", open(bashrc).read() == "alias prova='echo ciao'\n" and not json.loads(cmd("--stato"))["benvenuto"])
# casi di bordo del blocco: file ritoccato a mano senza a capo finale, .bashrc collegato, stato d'uscita
cmd("--benvenuto", "si")
with open(bashrc) as f:
    senza_a_capo = f.read().rstrip("\n")
with open(bashrc, "w") as f:
    f.write(senza_a_capo)
cmd("--benvenuto", "no")
prova("benvenuto: blocco senza a capo finale tolto lo stesso", open(bashrc).read() == "alias prova='echo ciao'\n", open(bashrc).read())
vero = HOME + "/dotfiles-bashrc"
os.rename(bashrc, vero)
os.chmod(vero, 0o600)
os.symlink(vero, bashrc)
cmd("--benvenuto", "si")
prova("benvenuto: .bashrc collegato resta un collegamento, permessi intatti",
      os.path.islink(bashrc) and "benvenuto >>>" in open(vero).read() and (os.stat(vero).st_mode & 0o777) == 0o600)
prova("benvenuto: il blocco lascia lo stato a 0",
      subprocess.run(["bash", "-c", f". {shlex.quote(bashrc)}; exit $?"]).returncode == 0)
cmd("--benvenuto", "no")
os.unlink(bashrc)
os.rename(vero, bashrc)
os.chmod(bashrc, 0o644)
cmd("--benvenuto", "si")
cmd("--spegni")
prova("spegni toglie anche il benvenuto e lo stile", open(bashrc).read() == "alias prova='echo ciao'\n"
      and not glob.glob(PALETTE + "/ubu-*") and leggi(app, elenco) == prima[app][0])
if not UNIT:
    def benvenuto_con(term):
        return subprocess.run(["script", "-qc", "/usr/libexec/ubu-terminale-benvenuto", "/dev/null"], capture_output=True, text=True,
                              env=dict(os.environ, TERM=term)).stdout
    fuori = benvenuto_con("xterm-256color")
    prova("benvenuto: stampa gufo e dati", "(o,o)" in fuori and "Kernel" in fuori, fuori[:200])
    prova("benvenuto: zitto su un terminale muto (TERM=dumb)", "(o,o)" not in benvenuto_con("dumb"))
for f in (bashrc, foglio, cfg + "/gtk.css"):
    os.unlink(f)
os.unlink(SPENTO)  # il resto della prova riparte da utente pulito

# il tema scelto vale coi fogli del pacchetto (senza UbuThemes)
cmd("--accendi")  # nella radice usa e getta dconf non rilegge subito, nello stesso processo, i profili appena creati
cmd("--tema", "oceano", "scuro")
st = json.loads(cmd("--stato"))["stile"]
prova("tema scelto: colori di Oceano scuro", (st["bg"], st["fg"]) == ("#1a2332", "#f1faee"), st)
# blocco cancellato dall'utente: al prossimo accesso non torna
with open(bashrc, "w") as f:
    f.write("# mio\n")
cmd()
prova("ritocchi una volta sola", open(bashrc).read() == "# mio\n", open(bashrc).read())
cmd("--tema", "desktop", "chiaro")
cmd("--spegni")
# cartella non scrivibile: i profili nascono lo stesso
chiusa = cfg + "/gtk-3.0"
os.makedirs(chiusa, exist_ok=True)
if os.path.exists(chiusa + "/gtk.css"):
    os.unlink(chiusa + "/gtk.css")
os.chmod(chiusa, 0o555)
try:
    cmd("--accendi")
    prova("cartella in sola lettura: profili aggiunti", len(leggi(*terminali[0][:2])) >= 21)
finally:
    os.chmod(chiusa, 0o755)
cmd("--spegni")
os.unlink(SPENTO)

if UNIT:
    print("salto: UbuSuite dopo installazione/rimozione e traduzioni del .deb richiedono la radice (tests/run.sh)")
    sys.exit(f"{len(errori)} prove fallite" if errori else 0)

# la strada di UbuSuite: subito dopo l'installazione e subito dopo la rimozione
sys.path.insert(0, "/usr/share/ubusuite")
for m in [m for m in sys.modules if m.startswith("ubusuite")]:
    del sys.modules[m]  # da qui il programma installato, non il sorgente
sys.path.remove("/src")
from ubusuite import core  # noqa: E402

run("apt-get", "install", "-y", "-qq", deb)
core.dopo_installazione(["terminali"])
app, elenco = terminali[0][:2]
prova("UbuSuite aggiunge subito, nella lingua dell'utente",
      len(leggi(app, elenco)) >= 21 and "Bernstein" in str([leggi(f"{terminali[0][3]}:{terminali[0][4]}{u}/",
                                                                  terminali[0][5]) for u in leggi(app, elenco)]))
run("apt-get", "remove", "-y", "-qq", "ubu-terminali-colori")
core.dopo_rimozione()
prova("UbuSuite toglie subito", leggi(app, elenco) == prima[app][0])

# traduzioni installate dal .deb di UbuSuite
# ubuntu-base esclude /usr/share/locale (un desktop vero no): si toglie l'esclusione e si reinstalla
for f in glob.glob("/etc/dpkg/dpkg.cfg.d/excludes"):
    os.unlink(f)
run("apt-get", "install", "-y", "-qq", "--reinstall", f"/src/dist/ubusuite_{VERSION}_all.deb")
for lingua, atteso in (("en_US", "My apps"), ("it_IT:en", "Le mie app"), ("es_ES", "My apps"), ("ja_JP", "マイアプリ"),
                       ("C", "Le mie app")):
    out = subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,'/usr/share/ubusuite');"
                          "from ubusuite.i18n import _;print(_('Le mie app'))"], capture_output=True, text=True,
                         env={"LANGUAGE": lingua, "LANG": "C.UTF-8"}).stdout.strip()
    prova(f"lingua {lingua}", out == atteso, out)

sys.exit(f"{len(errori)} prove fallite" if errori else 0)
