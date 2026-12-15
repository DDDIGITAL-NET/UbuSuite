# SPDX-License-Identifier: GPL-3.0-or-later
"""Prova di stress nella VM: cambia tema (stili UbuOS, chiaro/scuro) e dock (UbuDock <-> Ubuntu) a raffica
con una gnome-shell vera (headless) accesa; fallisce se la shell muore, se UbuDock va in errore o se il log ha JS ERROR.
Uso nella VM:  python3 stress_tema_dock.py [giri]"""
import importlib.util
import os
import re
import subprocess
import sys
import time

GIRI = int(sys.argv[1]) if len(sys.argv) > 1 else 3
LOG = "/tmp/stress-shell.log"


def carica(nome, percorso):
    sys.path.insert(0, os.path.dirname(percorso))
    s = importlib.util.spec_from_file_location(nome, percorso)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def sh2(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.stdout + p.stderr


def stato_estensione(uuid):
    o = sh2(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path",
            "/org/gnome/Shell", "--method", "org.gnome.Shell.Extensions.GetExtensionInfo", uuid])
    m = re.search(r"'state': <([0-9.]+)>", o)
    if not m:
        print("   GetExtensionInfo senza stato:", o.strip()[:200] or "(vuoto)")
    return int(float(m.group(1))) if m else None


# Pausa tra i passi: a raffica (0,5 s) la shell può bloccarsi anche senza estensioni Ubu (deadlock GLib/gjs tra il
# thread «dconf worker» e il GC di un Gio.Settings, visto su 24.04 con il solo dock di Ubuntu). PAUSA=0.5 per la raffica.
PAUSA = float(os.environ.get("PAUSA", "2"))


def risponde():
    """La shell risponde su D-Bus entro 20 s? Una shell bloccata resta viva: /proc non basta."""
    try:
        p = subprocess.run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path", "/org/gnome/Shell",
                            "--method", "org.gnome.Shell.Extensions.GetExtensionInfo", "ubudock@ubuthemes.github.io"],
                           capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return False
    return "uuid" in p.stdout


def main():
    pid = int(sh(["pgrep", "-n", "-x", "gnome-shell"]).strip() or 0)
    errori = []
    if not pid:
        sys.exit("FALLITO: gnome-shell non è in esecuzione")
    dock = carica("ubudock_core", "/usr/share/ubudock/ubudock_core.py")
    temi = carica("ubuthemes_app", "/usr/share/ubuthemes/ubuthemes.py")
    passi = 0
    for g in range(GIRI):
        for chiave in temi.STYLES:
            for scuro in (True, False):
                for tipo in (dock.UBUNTU_DOCK, dock.UBUDOCK):
                    try:
                        temi.apply_profile(temi.ubuos_profile(chiave, scuro), backup=False)
                        dock.switch_dock(tipo)
                    except Exception as e:  # noqa: BLE001 - qualunque eccezione è un bug da vedere
                        errori.append(f"giro {g} {chiave} scuro={scuro} dock={tipo}: {type(e).__name__}: {e}")
                    passi += 1
                    time.sleep(PAUSA)
                    if not risponde():
                        errori.append(f"gnome-shell NON RISPONDE dopo il passo {passi} (giro {g} {chiave} scuro={scuro} dock={tipo})")
                        print("\n".join(errori))
                        sys.exit(1)
                    if not os.path.exists(f"/proc/{pid}"):
                        errori.append(f"gnome-shell MORTA dopo giro {g} {chiave} scuro={scuro} dock={tipo}")
                        print("\n".join(errori))
                        sys.exit(1)
    time.sleep(3)
    st = stato_estensione("ubudock@ubuthemes.github.io")
    if st != 1:  # None = la shell non ha risposto: è un errore anche quello
        errori.append(f"UbuDock stato={st} (1 = attiva)")
    log = open(LOG, errors="replace").read()
    js = [r for r in log.splitlines() if re.search(r"JS ERROR|Segmentation|CRITICAL|assertion", r)]
    print(f"passi={passi} errori={len(errori)} js_error={len(js)} ubudock_stato={st}")
    for r in errori + js[:15]:
        print("  ", r[:240])
    sys.exit(1 if errori or js else 0)


main()
