#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Genera THIRD-PARTY-NOTICES (stdout) per i crate Rust del grafo Linux.

Uso: gen-notices.py [ffi_dir] > THIRD-PARTY-NOTICES.txt
Legge solo ~/.cargo/registry/src (sola lettura, offline). Deterministico.
Elenco dei crate senza file di licenza: su stderr.
"""
import glob, hashlib, os, re, subprocess, sys, tempfile, tomllib
from pathlib import Path

FFI = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "ffi")
REG = Path(glob.glob(os.path.expanduser("~/.cargo/registry/src/*/"))[0])
OWN = {"openuu-core", "ububeam-ffi"}  # coperti da copyright/NOTICE del pacchetto
PAT = re.compile(r"^(LICENSE|LICENCE|COPYING|COPYRIGHT|NOTICE|UNLICENSE)", re.I)
MIT = """MIT License (testo SPDX standard; il crate non include un file di licenza)

Copyright (c) {who}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""
SPDX_FILES = {"Apache-2.0": "Apache-2.0", "MPL-2.0": "MPL-2.0", "CC0-1.0": "CC0-1.0"}

with tempfile.TemporaryDirectory() as t:
    env = dict(os.environ, CARGO_TARGET_DIR=t, PATH=os.path.expanduser("~/.cargo/bin") + ":" + os.environ["PATH"])
    out = subprocess.run(["cargo", "tree", "--target", "x86_64-unknown-linux-gnu", "--offline",
                          "--prefix", "none", "-e", "normal,build"], cwd=FFI, env=env,
                         check=True, capture_output=True, text=True).stdout
crates = sorted({tuple(l.split()[:2]) for l in out.splitlines() if l.strip()})
crates = [(n, v.lstrip("v")) for n, v in crates if n not in OWN]

def files_of(d):
    fs = [p for p in sorted(d.iterdir()) if p.is_file() and PAT.match(p.name)]
    fs += [p for p in sorted(d.glob("*/LICENSE*")) if p.parent.name == "aws-lc"]  # aws-lc-sys: LICENSE del sorgente vendored
    return fs

index, groups, missing = [], {}, []
for n, v in crates:
    d = REG / f"{n}-{v}"
    meta = tomllib.loads((d / "Cargo.toml").read_text())["package"]
    lic = meta.get("license") or f"(license-file: {meta.get('license-file')})"
    index.append((n, v, lic))
    fs = files_of(d)
    if not fs:
        # nessun file: testo SPDX standard solo se in common-licenses, altrimenti solo il campo license
        std = [i for i in SPDX_FILES if i in lic]
        missing.append((n, v, lic, std))
        for i in std:
            fs.append(Path("/usr/share/common-licenses") / SPDX_FILES[i])
        if re.search(r"\bMIT\b", lic):
            who = ", ".join(re.sub(r"\s*<[^>]*>", "", a) for a in meta.get("authors", [])) or f"the authors of {n}"
            groups.setdefault(hashlib.sha256((MIT.format(who=who) + n).encode()).hexdigest(),
                              (MIT.format(who=who), []))[1].append((n, v, "MIT (testo standard, copyright dal campo authors di Cargo.toml)"))
    for p in fs:
        txt = p.read_text(errors="replace").strip("\n").replace("\r\n", "\n")
        name = f"{p.parent.name}/{p.name}" if p.parent.name == "aws-lc" else p.name
        if p.parent.name == "common-licenses":
            name = f"{p.name} (testo SPDX standard, il crate non ha file di licenza)"
        groups.setdefault(hashlib.sha256(txt.encode()).hexdigest(), (txt, []))[1].append((n, v, name))

w = sys.stdout.write
w("UbuBeam: avvisi di terze parti (crate Rust nella libreria libububeam_ffi.so)\n")
w(f"Crate: {len(index)} (grafo Linux x86_64; escluso il codice UbuBeam/OpenUU, vedi 'copyright').\n")
w("Testi identici sono riportati una volta, con l'elenco dei crate a cui si applicano.\n\n")
w("== PARTE 1: crate, versione, licenza SPDX ==\n\n")
for n, v, lic in index:
    w(f"{n} {v}: {lic}\n")
w("\n== PARTE 2: testi di licenza e avvisi di copyright ==\n")
for txt, users in sorted(groups.values(), key=lambda g: (g[1][0][0], g[1][0][1], g[1][0][2])):
    w("\n" + "=" * 72 + "\n")
    for n, v, name in users:
        w(f"{n} {v}  [{name}]\n")
    w("-" * 72 + "\n" + txt + "\n")
for n, v, lic, std in missing:
    sys.stderr.write(f"SENZA FILE: {n} {v} ({lic}) -> " + (f"testo standard {std}" if std else "solo campo license") + "\n")
sys.stderr.write(f"crate={len(index)} gruppi_testo={len(groups)} senza_file={len(missing)}\n")
