# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""build-deb.sh deve fallire se nel pacchetto c'e' una traccia personale (/home/, nome utente...)."""
import os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "packaging", "build-deb.sh")
t = tempfile.mkdtemp()
open(os.path.join(t, "f.c"), "w").write('const char *p = "/home/x/.cargo/registry/src/a.rs";\n')
# elenco licenze finto: il controllo delle tracce non deve dipendere dai crate scaricati (cargo tree --offline)
gen = os.path.join(t, "gen.py")
open(gen, "w").write("print('x')\n")
lib = os.path.join(t, "libfake.so")
subprocess.run(["cc", "-shared", "-fPIC", "-o", lib, os.path.join(t, "f.c")], check=True)
r = subprocess.run(["sh", BUILD], env=dict(os.environ, UBUBEAM_LIB=lib, UBUBEAM_GEN_NOTICES=gen), capture_output=True, text=True)
assert r.returncode != 0 and "tracce personali" in r.stderr and "libububeam_ffi.so" in r.stderr, (r.returncode, r.stderr)
print("ok")
