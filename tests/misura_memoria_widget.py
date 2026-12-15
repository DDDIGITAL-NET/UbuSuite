# SPDX-License-Identifier: GPL-3.0-or-later
# quanta memoria resta alla shell per ogni ricostruzione dei widget, tipo per tipo (dopo un GC chiesto)
import importlib.util, os, subprocess, sys, time
sys.path.insert(0, "/usr/share/ubuwidgets/app")
import ubuwidgets_core as wid
from gi.repository import GLib
pid = int(subprocess.run(["pgrep", "-n", "-x", "gnome-shell"], capture_output=True, text=True).stdout)
def ev(js):
    return subprocess.run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path", "/org/gnome/Shell", "--method", "org.gnome.Shell.Eval", js], capture_output=True, text=True, timeout=60).stdout.strip()
def rss():
    for _ in range(2):
        ev("imports.system.gc()"); time.sleep(0.4)
    return int(open(f"/proc/{pid}/statm").read().split()[1]) * 4
S = wid.open_settings()
prima = wid.load_layout(S)
RIC = 8
def misura(tipo, n):
    w = []
    for _ in range(n):
        x = wid.add_widget(w, tipo)
    wid.save_layout(S, w); time.sleep(4)
    quanti = len(w); a = rss()
    for i in range(RIC):
        S.set_value("style-border-radius", GLib.Variant(S.get_value("style-border-radius").get_type_string(), 10 + i % 2 * 6)); time.sleep(1.2)
    b = rss()
    return quanti, (b - a) / RIC
tipi = sys.argv[1:] or list(wid.TYPES)
wid.save_layout(S, []); time.sleep(3); a = rss()
for i in range(RIC):
    S.set_value("style-border-radius", GLib.Variant(S.get_value("style-border-radius").get_type_string(), 10 + i % 2 * 6)); time.sleep(1.2)
vuoto = (rss() - a) / RIC
print(f"vuoto: {vuoto:.0f} kB a ricostruzione", flush=True)
for t in tipi:
    try:
        q, d = misura(t, int(os.environ.get("N", "12")))
        print(f"{t:16s} n={q:2d}  {d:8.0f} kB a ricostruzione  = {(d - vuoto) / max(q, 1):7.0f} kB a widget", flush=True)
    except Exception as e:
        print(t, "ERRORE", e, flush=True)
wid.save_layout(S, prima)
