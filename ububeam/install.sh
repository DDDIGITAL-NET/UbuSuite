#!/bin/sh
# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
# Installa UbuBeam per l'utente corrente (nessun root): icona e lanciatore in ~/.local/share.
set -eu
D="$(cd "$(dirname "$0")" && pwd)"
ICON="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$ICON" "$APPS"
cp "$D/ububeam/data/io.github.ubuthemes.UbuBeam.svg" "$ICON/"
sed "s#@RUN@#$D/run.py#" "$D/io.github.ubuthemes.UbuBeam.desktop.in" > "$APPS/io.github.ubuthemes.UbuBeam.desktop"
command -v gtk4-update-icon-cache >/dev/null && gtk4-update-icon-cache -qf "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" || true
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS" || true
echo "UbuBeam installato: $APPS/io.github.ubuthemes.UbuBeam.desktop"
