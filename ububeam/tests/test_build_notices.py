# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""build-deb.sh deve fallire se gen-notices fallisce o produce output vuoto (niente .gz vuoto nel deb)."""
import os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "packaging", "build-deb.sh")
LIB = os.environ.get("UBUBEAM_LIB") or os.path.join(ROOT, "ffi", "target", "release", "libububeam_ffi.so")
if not os.path.isfile(LIB):
    print("SALTATO  test_build_notices: manca la libreria %s (compilala con packaging/build-ffi.sh o imposta UBUBEAM_LIB)" % LIB); sys.exit(0)
t = tempfile.mkdtemp()


def build(body):
    gen = os.path.join(t, "gen.py")
    open(gen, "w").write(body)
    env = dict(os.environ, UBUBEAM_GEN_NOTICES=gen,
               UBUBEAM_LIB=os.environ.get("UBUBEAM_LIB") or os.path.join(ROOT, "ffi", "target", "release", "libububeam_ffi.so"))
    return subprocess.run(["sh", BUILD], env=env, capture_output=True, text=True)


r = build("import sys; print('parziale'); sys.exit(3)\n")
assert r.returncode != 0 and "gen-notices fallito" in r.stderr, (r.returncode, r.stderr)
r = build("pass\n")
assert r.returncode != 0 and "output vuoto" in r.stderr, (r.returncode, r.stderr)
print("ok")
