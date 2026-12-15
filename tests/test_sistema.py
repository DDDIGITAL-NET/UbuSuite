#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""Aiutante vero, apt e dpkg veri, dentro una radice usa e getta (tests/dentro.sh). Deposito e chiave di prova."""
import fcntl
import os
import subprocess
import sys
import tempfile
from pathlib import Path

assert os.path.exists("/PROVA-USA-E-GETTA"), "solo nella radice usa e getta"
QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent)]
import deposito as dp  # noqa: E402

HELPER = "/usr/libexec/ubusuite/ubusuite-helper"
T = Path(tempfile.mkdtemp())
(T / "repo/pool").mkdir(parents=True)
POOL = T / "repo/pool"
fatti = []


def prova(nome, vero, dettaglio=""):
    fatti.append(vero)
    print(("  ok   " if vero else "  NO   ") + nome + ("" if vero else f"\n{dettaglio[-3000:]}"))


def aiutante(*voci, ingresso=""):
    p = subprocess.Popen([HELPER, "apply", *voci], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out = p.communicate(ingresso)[0] if ingresso else (p.stdout.read(), p.wait())[0]
    codice = next((r.split()[1] for r in out.splitlines() if r.startswith("@errore ")), "" if "@fine" in out else "?")
    return codice, out


def ubu(stato=None):
    return {k: v for k, v in (stato or dp.stato()).items() if k.startswith(("ubu", "zz")) and k != "ubuntu-keyring" and not k.startswith("ubuntu")}


subprocess.run(["apt-get", "remove", "-y", "ubudock", "ubudock-core", "ubuscale", "ubuscale-core", "ubucleaner", "ubucleaner-core"],
               capture_output=True)
for n in ("ubudock", "ubuscale", "ubucleaner"):
    dp.pacchetto(POOL, f"{n}-core", "1.0")
    dp.pacchetto(POOL, n, "1.0", f"{n}-core (= 1.0)")
dp.pacchetto(POOL, "zz-intruso", "9.0")
dp.pacchetto(POOL, "base-files", "999", )
home, pub = dp.chiave(T)
dp.indicizza(T / "repo", home)
URI = f"file://{T}/repo"
base = dp.stato()

print("senza chiave, senza indirizzo, indirizzo non ammesso")
for uri, k, nome in ((URI, None, "senza chiave"), ("", pub, "senza indirizzo"), ("http://example.invalid", pub, "http")):
    dp.configura(uri, k)
    c, out = aiutante("ubudock", "ubudock-core")
    prova(nome + ": rifiutato, niente cambiato", c == "configurazione" and dp.stato() == base, out)
dp.configura(URI, pub)
os.chmod("/etc/ubusuite/deposito.conf", 0o666)
c, out = aiutante("ubudock")
prova("configurazione scrivibile da altri: rifiutata", c == "configurazione", out)
os.chmod("/etc/ubusuite/deposito.conf", 0o644)

print("argomenti")
for voce in ("zz-intruso", "-base-files", "/tmp/x.deb", "-oDebug::pkgProblemResolver=1"):
    c, out = aiutante(voce)
    prova(f"rifiutato {voce}", c == "argomenti" and dp.stato() == base, out)

print("firme")
altra_home, altra_pub = dp.chiave(T / "altra")
dp.configura(URI, altra_pub)
c, out = aiutante("ubudock", "ubudock-core")
prova("chiave sbagliata: firma, niente installato", c == "firma" and dp.stato() == base, out)
dp.configura(URI, pub)
inr = T / "repo/dists/stable/InRelease"
buono = inr.read_text()
(T / "repo/dists/stable/Release.salvato").write_text(buono)
inr.write_text(buono.replace("Origin: Prova", "Origin: Falso"))
c, out = aiutante("ubudock", "ubudock-core")
prova("InRelease manomesso: firma", c == "firma" and dp.stato() == base, out)
inr.unlink()
c, out = aiutante("ubudock", "ubudock-core")
prova("deposito non firmato: rifiutato", c in ("firma", "rete") and dp.stato() == base, out)
inr.write_text(buono)
pk = T / "repo/dists/stable/main/binary-amd64/Packages"
vero = pk.read_text()
pk.write_text(vero.replace("pacchetto di prova", "pacchetto cattivo!"))
subprocess.run("rm -f /var/lib/apt/lists/*repo*", shell=True)
c, out = aiutante("ubudock", "ubudock-core")
prova("indice che non torna con la firma: rifiutato", c in ("firma", "rete") and dp.stato() == base, out)
pk.write_text(vero)

print("installazione")
c, out = aiutante("ubudock", "ubudock-core", "ubuscale", "ubuscale-core")
prova("installa 4 pacchetti in una richiesta", c == "" and ubu()["ubudock"] == "1.0" and ubu()["ubuscale-core"] == "1.0", out)
prova("progresso per pacchetto", "@installa ubudock" in out and "@fase installa" in out, out)
prova("deposito scritto con Signed-By", "Signed-By: /etc/ubusuite/chiave.asc" in Path("/etc/apt/sources.list.d/ubusuite.sources").read_text())
pol = dp.esegui("apt-cache", "policy", "zz-intruso", "base-files")
prova("il deposito non può offrire altri pacchetti (pin)", "Candidate: (none)" in pol.split("base-files")[0] and "Candidate: 999" not in pol, pol)

print("aggiornamento e ritorno indietro")
dp.pacchetto(POOL, "ubudock-core", "2.0")
dp.pacchetto(POOL, "ubudock", "2.0", "ubudock-core (= 2.0)", postinst="exit 1")
dp.pacchetto(POOL, "ubucleaner-core", "1.0", postinst="true")
dp.indicizza(T / "repo", home)
prima = dp.stato()
c, out = aiutante("ubudock", "ubudock-core", "ubucleaner", "ubucleaner-core")
prova("pacchetto che fallisce: ripristinato", c == "ripristinato", out)
prova("stato identico a prima", dp.stato() == prima, str({k: (prima.get(k), dp.stato().get(k)) for k in set(prima) | set(dp.stato()) if prima.get(k) != dp.stato().get(k)}) + out)
prova("dpkg senza residui", dp.esegui("dpkg", "--audit").strip() == "", out)

print("interrompi")
c, out = aiutante("ubucleaner", "ubucleaner-core", ingresso="stop\n")
prova("stop prima di dpkg: annullato e niente cambiato", c == "annullato" and dp.stato() == prima, out)

print("un altro programma sta installando")
with open("/var/lib/dpkg/lock-frontend", "w") as blocco:
    fcntl.lockf(blocco, fcntl.LOCK_EX)
    c, out = aiutante("ubucleaner", "ubucleaner-core")
prova("occupato", c == "occupato" and dp.stato() == prima, out)

print("versione esatta, ripara, rimuovi")
c, out = aiutante("ubucleaner", "ubucleaner-core")
prova("installa ubucleaner", c == "", out)
Path("/usr/share/prova-ubuscale/versione").unlink()
c, out = aiutante("+ubuscale", "+ubuscale-core")
prova("ripara rimette il file", c == "" and Path("/usr/share/prova-ubuscale/versione").exists(), out)
dp.pacchetto(POOL, "ubuscale-core", "1.1")
dp.pacchetto(POOL, "ubuscale", "1.1", "ubuscale-core (= 1.1)")
dp.indicizza(T / "repo", home)
c, out = aiutante("ubuscale", "ubuscale-core")
prova("aggiorna a 1.1", c == "" and ubu()["ubuscale"] == "1.1", out)
c, out = aiutante("ubuscale=1.0", "ubuscale-core=1.0")
prova("torna a 1.0 (istantanea)", c == "" and ubu()["ubuscale"] == "1.0", out)
dp.pacchetto(T, "zz-dipende", "1", "ubuscale-core")
dp.esegui("dpkg", "-i", str(T / "zz-dipende_1_all.deb"))
prima = dp.stato()
c, out = aiutante("-ubuscale", "-ubuscale-core")
prova("non rimuove ciò che non è stato chiesto", c == "dipendenze" and dp.stato() == prima, out)
dp.esegui("dpkg", "-r", "zz-dipende")
dp.configura("", None)
c, out = aiutante("-ubuscale", "-ubuscale-core")
prova("rimuove anche senza deposito configurato", c == "" and "ubuscale" not in ubu(), out)
c, out = aiutante("-ubusuite")
prova("rimuove UbuSuite e il suo deposito", c == "" and "ubusuite" not in dp.stato()
      and not Path("/etc/apt/sources.list.d/ubusuite.sources").exists() and not Path("/etc/apt/preferences.d/ubusuite").exists(), out)
prova("le app restano", ubu().get("ubudock") == "1.0")

print(f"{sum(fatti)}/{len(fatti)} riuscite")
sys.exit(0 if all(fatti) else 1)
