#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""I .deb veri delle otto app (versioni più alte in /ubu/ubu*-grafica/dist, /ubu/pronta/*/dist, /ubushift, /uburemote) installati dall'aiutante, con i
componenti scaricati da Ubuntu. Serve la rete (RETE=1); radice usa e getta, deposito e chiave di prova."""
import functools
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

assert os.path.exists("/PROVA-USA-E-GETTA"), "solo nella radice usa e getta"
sys.path[:0] = [str(Path(__file__).resolve().parent), "/usr/share/ubusuite"]
import deposito as dp  # noqa: E402
from ubusuite import core  # noqa: E402

T = Path(tempfile.mkdtemp())
(T / "repo/pool").mkdir(parents=True)
# keyfile in una HOME temporanea: le estensioni scritte da un processo si rileggono dall'altro
os.environ.update(HOME=str(T), XDG_CONFIG_HOME=str(T / ".config"), GSETTINGS_BACKEND="keyfile")


def piu_alta(nome):
    file = list(Path("/ubu").glob(f"ubu*-grafica/dist/{nome}_*.deb")) + list(Path("/ubu").glob(f"pronta/*/dist/{nome}_*.deb")) \
        + list(Path("/ubushift").glob(f"{nome}_*.deb")) \
        + list(Path("/uburemote").glob(f"{nome}_*.deb")) \
        + list(Path("/ubupadlock").glob(f"{nome}_*.deb"))
    if not file:  # senza i pacchetti veri (cartelle delle app non montate) la prova non ha senso: salto esplicito
        print(f"SALTATA: nessun {nome}_*.deb in /ubu/ubu*-grafica/dist né /ubushift (DEBS non montata?)")
        sys.exit(0)
    return max(file, key=functools.cmp_to_key(
        lambda a, b: 1 if core.confronta(a.name.split("_")[1], b.name.split("_")[1]) else -1))


pacchetti = [p for a in core.APPS for p in a.pacchetti]
for n in pacchetti:
    shutil.copy(piu_alta(n), T / "repo/pool")
    print("  ", piu_alta(n).name)
home, pub = dp.chiave(T)
dp.indicizza(T / "repo", home)
dp.configura(f"file://{T}/repo", pub)
subprocess.run(["apt-get", "update", "-qq"], check=True)
dep = core.Deposito()
dep.aggiorna()
catalogo = dep.catalogo(core.gnome())
for i, d in catalogo.items():
    print(f"   {i}: {d['versione']} {core.peso(d['peso'])} {'compatibile' if d['ok'] else d['motivo']}")
scarica, occupa, _n = dep.pesi(pacchetti, core.installati())
print(f"   da scaricare {core.peso(scarica)}, da occupare {core.peso(occupa)}; GNOME {core.gnome()}")
codice = core.Aiutante(pacchetti, lambda *a: None).esegui() if os.environ.setdefault(
    "UBUSUITE_HELPER", "/usr/libexec/ubusuite/ubusuite-helper") else "?"
presenti = core.installati()
bene = len(catalogo) == 9 and all(d["ok"] for d in catalogo.values()) and codice == "" and all(p in presenti for p in pacchetti)
bene = bene and dp.esegui("dpkg", "--audit").strip() == ""
for a in core.APPS:
    righe = core.diagnosi(a, core.gnome())
    guasti = [r[1] for r in righe if not r[3]]
    print(f"   {a.nome}: {'integra' if not guasti else guasti}")
    bene = bene and not guasti
# UbuRemote resta spenta: il pacchetto non avvia né abilita il servizio
remote_spenta = Path("/usr/lib/systemd/user/uburemote.service").exists() and not list(Path("/etc/systemd/user").rglob("uburemote*"))
print(f"   UbuRemote installata e spenta: {remote_spenta}")
bene = bene and remote_spenta
core.dopo_installazione(["themes"])
accesa = core.ESTENSIONI["widgets"] in core.impostazione_shell("enabled-extensions")
print(f"   estensione dei widget accesa dopo l'installazione: {accesa}")
core.dopo_rimozione(["themes"])
spenta = core.ESTENSIONI["widgets"] not in core.impostazione_shell("enabled-extensions")
print(f"   estensione dei widget spenta dopo la rimozione: {spenta}")
bene = bene and accesa and spenta
codice = core.Aiutante(["-" + p for p in pacchetti], lambda *a: None).esegui()
bene = bene and codice == "" and not any(p in core.installati() for p in pacchetti)
if not bene:
    print(core.LOG.read_text()[-6000:])
print("nove app vere: installate, controllate e rimosse" if bene else "NON riuscito")
sys.exit(0 if bene else 1)
