# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""Per le prove: pacchetti finti con i nomi veri, un deposito apt locale e una chiave usa e getta."""
import hashlib
import os
import shutil
import subprocess
import tempfile
import time
from email.utils import formatdate
from pathlib import Path


def esegui(*cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw).stdout


def pacchetto(cartella, nome, versione, depends="", postinst="", extra=None, arch="all"):
    with tempfile.TemporaryDirectory() as t:
        r = Path(t)
        r.chmod(0o755)
        (r / "DEBIAN").mkdir()
        (r / f"usr/share/prova-{nome}").mkdir(parents=True)
        (r / f"usr/share/prova-{nome}/versione").write_text(versione + "\n")
        for dove, testo in (extra or {}).items():
            (r / dove).parent.mkdir(parents=True, exist_ok=True)
            (r / dove).write_text(testo)
        control = (f"Package: {nome}\nVersion: {versione}\nArchitecture: {arch}\nMaintainer: Prova <prova@example.invalid>\n"
                   f"Installed-Size: 900\n" + (f"Depends: {depends}\n" if depends else "") + "Description: pacchetto di prova\n")
        (r / "DEBIAN/control").write_text(control)
        if postinst:
            (r / "DEBIAN/postinst").write_text("#!/bin/sh\n" + postinst + "\n")
            (r / "DEBIAN/postinst").chmod(0o755)
        esegui("dpkg-deb", "--root-owner-group", "--build", str(r), str(Path(cartella) / f"{nome}_{versione}_{arch}.deb"))


def chiave(cartella):
    """Chiave di firma di prova in una GNUPGHOME temporanea: (home, file pubblico)."""
    home = Path(cartella) / "gnupg"
    home.mkdir(parents=True, mode=0o700)
    env = {**os.environ, "GNUPGHOME": str(home)}
    esegui("gpg", "--batch", "--passphrase", "", "--quick-gen-key", "Prova UbuSuite <prova@example.invalid>",
           "ed25519", "sign", "1d", env=env)
    pub = Path(cartella) / "chiave.asc"
    pub.write_text(esegui("gpg", "--armor", "--export", env=env))
    return home, pub


def indicizza(deposito, home):
    """Packages, Release e InRelease firmato per tutti i .deb in pool/."""
    d = Path(deposito)
    dist = d / "dists/stable"
    shutil.rmtree(dist, ignore_errors=True)
    (dist / "main/binary-amd64").mkdir(parents=True)
    indice = esegui("dpkg-scanpackages", "--multiversion", "pool", cwd=d)
    (dist / "main/binary-amd64/Packages").write_text(indice)
    dati = indice.encode()
    release = (f"Origin: Prova\nSuite: stable\nCodename: stable\nArchitectures: amd64 all\nComponents: main\n"
               f"Date: {formatdate(time.time(), usegmt=True)}\nSHA256:\n "
               f"{hashlib.sha256(dati).hexdigest()} {len(dati)} main/binary-amd64/Packages\n")
    (dist / "Release").write_text(release)
    esegui("gpg", "--batch", "--yes", "--clearsign", "-o", str(dist / "InRelease"), str(dist / "Release"),
           env={**os.environ, "GNUPGHOME": str(home)})


def configura(uri, pub, host_mac=None):
    """Scrive /etc/ubusuite (solo dentro la radice usa e getta)."""
    assert os.path.exists("/PROVA-USA-E-GETTA"), "mai sul computer vero"
    etc = Path("/etc/ubusuite")
    etc.mkdir(exist_ok=True)
    testo = f"URI={uri}\nSUITE=stable\nCOMPONENTI=main\n"
    if host_mac is not None:
        testo += f"HOST_MAC={host_mac}\n"
    (etc / "deposito.conf").write_text(testo)
    for f in etc.glob("chiave.*"):
        f.unlink()
    if pub:
        shutil.copy(pub, etc / "chiave.asc")
        (etc / "chiave.asc").chmod(0o644)


def stato():
    out = esegui("dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${Package}\t${Version}\n")
    return {n: v for s, n, v in (r.split("\t") for r in out.splitlines()) if s[1] == "i"}
