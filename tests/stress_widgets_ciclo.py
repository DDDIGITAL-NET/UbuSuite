# SPDX-License-Identifier: GPL-3.0-or-later
"""[CICLO WIDGET] Nella VM, con una gnome-shell vera (headless): UbuDock si accende per la prima volta a shell avviata
(un solo dock, non due), poi UbuWidgets si spegne e si riaccende più volte con un cambio di tema prima e dopo
(la shell rifà il tema: un foglio di stile caricato due volte la fa cadere). A ogni passo: la shell è viva, c'è un
solo dock e un solo strato di widget (zero da spenti), nessun JS ERROR. Uso nella VM:  stress_widgets_ciclo.sh [giri]"""
import importlib.util
import os
import re
import subprocess
import sys
import time

GIRI = int(sys.argv[1]) if len(sys.argv) > 1 else 6
LOG = "/tmp/stress-shell.log"
WID = "ubuwidgets@ubuthemes.github.io"
DOCK = "ubudock@ubuthemes.github.io"
CONTA = ("(() => { const tutti = a => [a, ...a.get_children().flatMap(tutti)];"
         " const t = tutti(global.stage); return [t.filter(a => a.name === 'ubudock').length,"
         " t.filter(a => a.style_class === 'widget-layer').length]; })()")


def sh2(cmd):
    try:  # una shell bloccata non risponde: è un errore, non un'attesa infinita
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return "(nessuna risposta in 20 s)"
    return p.stdout + p.stderr


def stato(uuid):
    # alla shell, non al servizio org.gnome.Shell.Extensions: quello si chiude da solo e una chiamata può cadere nel vuoto
    o = sh2(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path",
             "/org/gnome/Shell", "--method", "org.gnome.Shell.Extensions.GetExtensionInfo", uuid])
    m = re.search(r"'state': <([0-9.]+)>", o)
    return int(float(m.group(1))) if m else o.strip()[:120] or "(vuoto)"


def conta():
    """(dock, strati di widget) contati dentro la shell; None se Eval non risponde."""
    o = sh2(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path", "/org/gnome/Shell",
             "--method", "org.gnome.Shell.Eval", CONTA])
    m = re.search(r"\(true, '\[(\d+),(\d+)\]'\)", o)
    return (int(m.group(1)), int(m.group(2))) if m else None


def carica(nome, percorso):
    sys.path.insert(0, os.path.dirname(percorso))
    s = importlib.util.spec_from_file_location(nome, percorso)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def main():
    wid = carica("ubuwidgets_core", "/usr/share/ubuwidgets/app/ubuwidgets_core.py")
    dock = carica("ubudock_core", "/usr/share/ubudock/ubudock_core.py")
    temi = carica("ubuthemes_app", "/usr/share/ubuthemes/ubuthemes.py")
    stili = list(temi.STYLES)
    # -x: senza, pgrep prende gnome-shell-calendar-server e una shell caduta non si vede
    pid = int(sh2(["pgrep", "-n", "-x", "gnome-shell"]).strip() or 0)
    errori = []

    def controlla(dove, acceso):
        if not os.path.exists(f"/proc/{pid}"):
            errori.append(f"{dove}: gnome-shell MORTA")
            return False
        sd, sw, c = stato(DOCK), stato(WID), conta()
        # dopo un GC chiesto alla shell: senza, la memoria degli oggetti già tolti resta contata
        sh2(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path", "/org/gnome/Shell",
             "--method", "org.gnome.Shell.Eval", "imports.system.gc()"])
        time.sleep(0.5)
        rss = int(open(f"/proc/{pid}/statm").read().split()[1]) * 4 // 1024
        print(f"{time.strftime('%H:%M:%S')} {dove}: memoria della shell {rss} MB", flush=True)
        atteso = (1, 1 if acceso else 0)
        if sd != 1 or (sw == 1) != acceso or not isinstance(sw, int) or c != atteso:
            errori.append(f"{dove}: dock stato={sd} widgets stato={sw} (dock, strati)={c} attesi={atteso}")
        return True

    if conta() is None:
        sys.exit("FALLITO: org.gnome.Shell.Eval non risponde (serve --unsafe-mode)")
    dock.switch_dock(dock.UBUDOCK)  # prima accensione a shell avviata: su GNOME 46 enable() arriva due volte
    time.sleep(3)
    controlla("inizio", True)
    for g in range(GIRI):
        tema = not os.environ.get("SENZA_TEMA")
        if tema:
            temi.apply_profile(temi.ubuos_profile(stili[g % len(stili)], g % 2 == 0), backup=False)
        time.sleep(1)
        wid.turn_off()
        time.sleep(float(os.environ.get("PAUSA", "0.5")))
        if not controlla(f"giro {g} spento", False):
            break
        wid.turn_on()
        time.sleep(2)
        if tema:
            temi.apply_profile(temi.ubuos_profile(stili[g % len(stili)], g % 2 == 1), backup=False)
        time.sleep(2)
        if not controlla(f"giro {g} acceso", True):
            break
    js = [r for r in open(LOG, errors="replace").read().splitlines() if re.search(r"JS ERROR|Segmentation|CRITICAL|assertion", r)]
    print(f"giri={GIRI} errori={len(errori)} js_error={len(js)}")
    for r in errori + js[:15]:
        print("  ", r[:240])
    sys.exit(1 if errori or js else 0)


main()
