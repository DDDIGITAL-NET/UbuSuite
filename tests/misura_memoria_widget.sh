#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Nella VM: quanta memoria resta alla shell a ogni ricostruzione dei widget, tipo per tipo (strumento, non una prova).
# Uso: [N=12] misura_memoria_widget.sh [tipo ...]
HERE=$(cd "$(dirname "$0")" && pwd)
gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell disable-extension-version-validation true
python3 -c "import sys; sys.path.insert(0, '/usr/share/ubuwidgets/app'); import ubuwidgets_core as c; c.turn_on()"
gsettings set org.gnome.shell enabled-extensions "['ubuwidgets@ubuthemes.github.io']"
gsettings set org.gnome.shell disabled-extensions "['ubuntu-dock@ubuntu.com']"
rm -f /run/user/$(id -u)/gnome-shell-disable-extensions
dbus-run-session -- bash -c "
  gnome-shell --headless --wayland --no-x11 --unsafe-mode --virtual-monitor 1440x900 --mode=user >/tmp/perdita-shell.log 2>&1 & s=\$!
  sleep 20
  N='${N:-12}' python3 '$HERE/misura_memoria_widget.py' $*
  kill -9 \$s 2>/dev/null" 2>&1 | grep -E "kB|ERRORE|Traceback|Error" 
