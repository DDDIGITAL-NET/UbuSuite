#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Tutte le prove. uso: tests/run.sh [CARTELLA] [24.04|26.04 ...]
# La prima volta scarica ubuntu-base (con controllo SHA256) e i componenti grafici dentro la radice usa e getta.
set -eu
SRC=$(cd "$(dirname "$0")/.." && pwd)
L=${1:-${TMPDIR:-/tmp}/ubusuite-prove}
[ $# -gt 0 ] && shift
[ $# -gt 0 ] || set -- 24.04 26.04
mkdir -p "$L/dl"
# la copia di lavoro sta in memoria: dpkg su disco è lentissimo
r=$(mktemp -d "${LAVORO:-/dev/shm}/ubusuite-XXXXXX")
trap 'rm -rf "$r"' EXIT INT TERM
python3 "$SRC/tests/test_core.py"
python3 "$SRC/tests/test_uburemote_colori.py"
sh "$SRC/tests/test_stub.sh"
"$SRC/packaging/build-deb.sh" >/dev/null
VER=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$SRC/ubusuite/__init__.py")
gcc -shared -fPIC -o "$L/nochown.so" "$SRC/tests/nochown.c"
for v in "$@"; do
    base="$L/base-$v"
    if [ ! -e "$base/PRONTA" ]; then
        url=https://cdimage.ubuntu.com/ubuntu-base/releases/$v/release
        curl -sSfL "$url/SHA256SUMS" > "$L/dl/SHA256SUMS-$v"
        f=$(grep -o 'ubuntu-base-[0-9.]*-base-amd64\.tar\.gz' "$L/dl/SHA256SUMS-$v" | sort -V | tail -1)
        [ -s "$L/dl/$f" ] || curl -sSfL -o "$L/dl/$f" "$url/$f"
        (cd "$L/dl" && grep " \*$f\$" "SHA256SUMS-$v" | sha256sum -c -)
        mkdir -p "$base"
        unshare -Ur tar -xzf "$L/dl/$f" -C "$base" --no-same-owner
        echo 'APT::Sandbox::User "root";' > "$base/etc/apt/apt.conf.d/00prova"
        echo force-unsafe-io > "$base/etc/dpkg/dpkg.cfg.d/prova"
        RETE=1 "$SRC/tests/dentro.sh" "$L" "$base" sh -c 'apt-get update -qq && apt-get install -y -qq --no-install-recommends \
            python3 python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 librsvg2-common gpg gpg-agent gpgv pkexec dpkg-dev libgtk-4-bin \
            fonts-ubuntu adwaita-icon-theme dbus gnome-shell libnotify-bin gsettings-desktop-schemas dconf-cli >/dev/null && apt-get clean'
        touch "$base/PRONTA"
    fi
    for prova in ${PROVE:-sistema gui vere terminali}; do
        echo "== Ubuntu $v: $prova"
        rm -rf "$r"
        cp -a "$base" "$r"
        touch "$r/PROVA-USA-E-GETTA"
        rete=; extra=
        case $prova in
            # i .deb veri chiedono i componenti a Ubuntu; cron (da Timeshift) fa chown anche dall'ambiente ripulito dell'aiutante
            vere) rete=1; extra="echo $L/nochown.so > /etc/ld.so.preload && " ;;
            terminali) rete=1; t=gnome-terminal; [ "$v" = 26.04 ] && t="gnome-terminal ptyxis"
                extra="apt-get update -qq && apt-get install -y -qq --no-install-recommends $t dconf-cli dconf-gsettings-backend >/dev/null && " ;;
        esac
        RETE=$rete SCATTI="$L/scatti-$v" "$SRC/tests/dentro.sh" "$L" "$r" sh -c \
            "${extra}apt-get install -y -qq /src/dist/ubusuite_${VER}_all.deb >/dev/null && python3 /src/tests/test_$prova.py"
    done
done
