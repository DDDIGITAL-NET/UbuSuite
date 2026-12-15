#!/bin/sh
# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
# Compila libububeam_ffi.so senza percorsi personali nelle stringhe di panic/tracing.
set -eu
P="$(cd "$(dirname "$0")" && pwd)"
FFI="$(dirname "$P")/ffi"
export PATH="$HOME/.cargo/bin:$PATH"
SYSROOT="$(rustc --print sysroot)"
# copia di lavoro: OpenUU al commit fissato + la nostra patch (solo collegamento diretto, niente aggiornatore).
# Il sorgente in studio non viene toccato.
OPENUU_SRC="${OPENUU_SRC:-$(dirname "$P")/../OpenUU}"
B="$FFI/build"
rm -rf "$B"
mkdir -p "$B/src" "$B/ububeam/ffi/src"
git -C "$OPENUU_SRC" archive -o "$B/openuu.tar" 7151001
tar -xf "$B/openuu.tar" -C "$B/src"
patch -s -p1 -d "$B/src" < "$P/openuu-direct.patch"
rm "$B/src/crates/openuu-core/src/updater.rs"
cp "$FFI/Cargo.toml" "$FFI/Cargo.lock" "$B/ububeam/ffi/"
cp "$FFI/src/lib.rs" "$B/ububeam/ffi/src/"
CH="${CARGO_HOME:-$HOME/.cargo}"
# vale l'ultima regola che combacia: prima la generica (HOME), poi le precise
export RUSTFLAGS="--remap-path-prefix=$HOME=/build/user --remap-path-prefix=$B=/build --remap-path-prefix=$CH=/cargo --remap-path-prefix=$SYSROOT=/rustc -C strip=symbols"
# stessa cosa per il codice C/asm compilato dai crate (ring, ecc.): senza, restano i percorsi in __FILE__
export CFLAGS="-ffile-prefix-map=$HOME=/build/user -ffile-prefix-map=$B=/build -ffile-prefix-map=$CH=/cargo"
export CXXFLAGS="$CFLAGS"
cd "$B/ububeam/ffi"
CARGO_TARGET_DIR="$FFI/target" cargo build --release --offline --locked "$@"
