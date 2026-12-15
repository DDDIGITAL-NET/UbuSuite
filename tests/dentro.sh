#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# uso: dentro.sh CARTELLA RADICE comando...   Radice usa e getta (uid 0 finto). Rete solo con RETE=1.
set -e
L=$1; R=$2; shift 2
SRC=$(cd "$(dirname "$0")/.." && pwd)
NET=--unshare-net; [ "${RETE:-}" = 1 ] && NET=
DEBS=${DEBS:-$HOME/ubuos-wt}
exec bwrap --unshare-user --uid 0 --gid 0 --unshare-pid $NET --cap-add ALL --bind "$R" / --dev /dev --proc /proc \
  --tmpfs /tmp --tmpfs /run --ro-bind /etc/resolv.conf /etc/resolv.conf --bind "$L" "$L" --ro-bind "$SRC" /src \
  --ro-bind-try "$DEBS" /ubu --ro-bind-try "$HOME/UbuShift-src/dist" /ubushift --ro-bind-try "$HOME/UbuRemote-src/dist" /uburemote --ro-bind-try "$HOME/ubupadlock" /ubupadlock --die-with-parent --clearenv --setenv PATH /usr/sbin:/usr/bin:/sbin:/bin --setenv HOME /root \
  --setenv LANG C.UTF-8 --setenv DEBIAN_FRONTEND noninteractive --setenv LD_PRELOAD "$L/nochown.so" ${SCATTI:+--setenv SCATTI "$SCATTI"} "$@"
