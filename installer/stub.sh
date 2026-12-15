#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# UbuSuite: installatore unico. Uso: bash ubusuite-installer.run   (chiede la password una volta)
# Va anche con doppio clic: senza terminale la password la chiede pkexec e i messaggi escono come finestra o notifica.
set -e
# basta la tastiera: con l'uscita in una pipe sudo chiede comunque la password su /dev/tty
if [ -t 0 ]; then TTY=1; else TTY=; fi
# da File («Esegui come programma») c'è un Terminale che si chiude a fine lavoro: con uno schermo, avvisi e «Tutto pronto» vanno in finestra
GUI=; [ -z "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ] || GUI=1
dice() {  # $1 testo, $2 = error se è un errore
    echo "$1"
    [ -n "$TTY" ] && [ -z "$GUI" ] && return 0
    if command -v zenity >/dev/null; then zenity "--${2:-info}" --title=UbuSuite --text="$1" 2>/dev/null || true
    elif command -v notify-send >/dev/null; then notify-send -a UbuSuite UbuSuite "$1" || true; fi
}
[ "$(dpkg --print-architecture)" = amd64 ] || { dice "Serve Ubuntu 24.04 o 26.04 amd64." error; exit 1; }
. /etc/os-release
case "$VERSION_ID" in 24.04|26.04) ;; *) dice "Ubuntu $VERSION_ID non supportata (24.04 o 26.04)." error; exit 1;; esac
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
sed '1,/^__PAYLOAD__$/d' "$0" | tar xz -C "$D" || { dice "Il file è incompleto: scaricalo di nuovo." error; exit 1; }
echo "Installo UbuSuite e le 10 app Ubu..."
# senza terminale: sudo se non chiede password (ssh, script), altrimenti pkexec con la sua finestra
if [ "$(id -u)" = 0 ]; then S=; elif [ -n "$TTY" ]; then S=sudo; elif sudo -n true 2>/dev/null; then S="sudo -n"; else S=pkexec; fi
[ -n "$TTY" ] || ! command -v notify-send >/dev/null || notify-send -a UbuSuite UbuSuite "Installo UbuSuite e le 10 app Ubu..." || true
# un solo comando da root: una sola richiesta di password. noninteractive: nessuna domanda di debconf senza terminale
# </dev/null: apt 3 (26.04) con la tastiera sul terminale e l'uscita in una pipe si ferma da solo a fine lavoro (stato T)
# aggiornamenti automatici in corso: aspetta il blocco (fino a 10 minuti) invece di fallire
# prima installazione di UbuThemes: al prossimo accesso applica il tema e si apre (una volta sola)
NUOVO=; dpkg-query -W -f='${Status}' ubuthemes 2>/dev/null | grep -q 'ok installed' || NUOVO=1
if $S sh -c 'apt-get update -qq || true; DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 install -y "$@" </dev/null || exit 1
    # lo store della Suite: se non si scarica, il resto resta installato
    DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=600 install -y gnome-software </dev/null || true' sh "$D"/*.deb; then
    # per l'utente, non per root (sudo bash …run): UbuDock e widget dal prossimo accesso
    [ "$(id -u)" = 0 ] || python3 -c "import sys;sys.path.insert(0,'/usr/share/ubusuite');from ubusuite import core;core.dopo_installazione(['themes'])" || true
    if [ -n "$NUOVO" ] && [ "$(id -u)" != 0 ]; then
        gsettings set org.gnome.mutter center-new-windows true 2>/dev/null || true   # finestre al centro
        A="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"; mkdir -p "$A" && printf '%s\n' '[Desktop Entry]' Type=Application Name=UbuThemes 'Exec=ubuthemes --primo-avvio' > "$A/ubusuite-first-theme.desktop" || true
    fi
    # con uno schermo (o senza terminale): l'uscita la facciamo noi, ma solo se l'utente preme «Entra»
    r=1
    if { [ -n "$GUI" ] || [ -z "$TTY" ]; } && [ "$(id -u)" != 0 ] && command -v gnome-session-quit >/dev/null; then
        r=0; ubuthemes --fine-installazione 2>/dev/null || r=$?
    fi
    if [ "$r" = 0 ]; then gnome-session-quit --logout --no-prompt || true
    elif [ "$r" != 3 ]; then
        dice "Fatto. Esci e rientra per trovare il nuovo desktop."
    fi
else
    dice "Installazione non riuscita o annullata. Da terminale si vede il motivo: bash $0" error
    exit 1
fi
exit 0
__PAYLOAD__
