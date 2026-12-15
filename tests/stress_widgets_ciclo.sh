#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Nella VM: shell GNOME headless vera + stress_widgets_ciclo.py. Uso: stress_widgets_ciclo.sh [giri]
# La shell parte con i soli widget: il dock lo accende la prova (prima accensione a shell avviata).
HERE=$(cd "$(dirname "$0")" && pwd)
W=ubuwidgets@ubuthemes.github.io; D=ubudock@ubuthemes.github.io
en="['$W']"
python3 -c "import sys; sys.path.insert(0, '/usr/share/ubuwidgets/app'); import ubuwidgets_core as c; c.turn_on()"
gsettings set org.gnome.shell disable-user-extensions false  # una sessione caduta può averle spente tutte
gsettings set org.gnome.shell disable-extension-version-validation true
gsettings set org.gnome.shell enabled-extensions "$en"
gsettings set org.gnome.shell disabled-extensions "['ubuntu-dock@ubuntu.com', '$D']"
rm -f /run/user/$(id -u)/gnome-shell-disable-extensions  # una shell uccisa lo lascia: le estensioni resterebbero spente
dbus-run-session -- bash -c "
  gnome-shell --headless --wayland --no-x11 --unsafe-mode --virtual-monitor 1440x900 --mode=user >/tmp/stress-shell.log 2>&1 & s=\$!
  sleep 25
  python3 '$HERE/stress_widgets_ciclo.py' ${1:-6}; r=\$?
  kill \$s 2>/dev/null; (sleep 5; kill -9 \$s 2>/dev/null) & wait \$s 2>/dev/null; exit \$r" 2>/dev/null
