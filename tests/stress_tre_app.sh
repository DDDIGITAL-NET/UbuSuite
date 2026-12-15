#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Nella VM: shell GNOME headless vera + stress_tre_app.py. Uso: stress_tre_app.sh [giri]
HERE=$(cd "$(dirname "$0")" && pwd)
gsettings set org.gnome.shell disable-user-extensions false  # una sessione caduta può averle spente tutte
gsettings set org.gnome.shell disable-extension-version-validation true
gsettings set org.gnome.shell enabled-extensions "['ubudock@ubuthemes.github.io', 'ubuwidgets@ubuthemes.github.io']"
gsettings set org.gnome.shell disabled-extensions "['ubuntu-dock@ubuntu.com']"
rm -f /run/user/$(id -u)/gnome-shell-disable-extensions  # una shell uccisa lo lascia: le estensioni resterebbero spente
dbus-run-session -- bash -c "
  gnome-shell --headless --wayland --no-x11 --virtual-monitor 1440x900 --mode=user >/tmp/stress-shell.log 2>&1 & s=\$!
  sleep 25
  python3 '$HERE/stress_tre_app.py' ${1:-3}; r=\$?
  kill \$s 2>/dev/null; (sleep 5; kill -9 \$s 2>/dev/null) & wait \$s 2>/dev/null; exit \$r"
