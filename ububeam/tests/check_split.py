#!/usr/bin/python3
# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Controlla la divisione in ububeam-core + ububeam. Uso: check_split.py CORE.deb APP.deb"""
import subprocess
import sys


def field(deb, name):
    return subprocess.run(["dpkg-deb", "-f", deb, name], capture_output=True, text=True, check=True).stdout.strip()


def files(deb):
    out = subprocess.run(["dpkg-deb", "-c", deb], capture_output=True, text=True, check=True).stdout
    return {line.split(None, 5)[5].lstrip(".") for line in out.splitlines() if not line.startswith("d")}


core, app = sys.argv[1], sys.argv[2]
ver = field(app, "Version")
assert (field(core, "Package"), field(app, "Package"), field(core, "Version")) == ("ububeam-core", "ububeam", ver)
fc, fa = files(core), files(app)
assert not [f for f in fc if f.endswith(".desktop")], "ububeam-core con .desktop"
assert fa == {"/usr/share/applications/io.github.ubuthemes.UbuBeam.desktop", "/usr/share/doc/ububeam/copyright"}, fa
assert not fc & fa, fc & fa
for f in ("/usr/bin/ububeam", "/usr/share/ububeam/run.py", "/usr/share/ububeam/ububeam/core.py",
          "/usr/share/ububeam/ububeam/libububeam_ffi.so", "/usr/share/doc/ububeam-core/copyright",
          "/usr/share/doc/ububeam-core/THIRD-PARTY-NOTICES.gz",
          "/usr/share/icons/hicolor/scalable/apps/io.github.ubuthemes.UbuBeam.svg"):
    assert f in fc, f
assert field(app, "Depends") == f"ububeam-core (= {ver})"
assert field(core, "Breaks") == field(core, "Replaces") == "ububeam (<< 0.2.0)"
print(f"divisione ok: ububeam-core {len(fc)} file, ububeam {len(fa)} file, versione {ver}")
