#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Installatore unico lanciato da File (terminale + schermo grafico): la fine deve vedersi. Tutto finto, niente di installato.
set -eu
SRC=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT INT TERM
mkdir "$T/bin" "$T/pay" "$T/home"; : > "$T/pay/finto.deb"
(tar czf - -C "$T/pay" . | cat "$SRC/installer/stub.sh" -) > "$T/x.run"
for c in sudo dpkg-query gsettings ubuthemes gnome-session-quit zenity notify-send python3; do
    printf '#!/bin/sh\necho "%s $*" >> "%s/log"\n[ %s != sudo ] || exit ${FINTO_SUDO:-0}\n[ %s != ubuthemes ] || exit ${FINTO_FINE:-0}\n' "$c" "$T" "$c" "$c" > "$T/bin/$c"
done
printf '#!/bin/sh\necho amd64\n' > "$T/bin/dpkg"; chmod +x "$T"/bin/*
lancia() {  # $@ = variabili d'ambiente; il terminale lo dà script
    : > "$T/log"
    env -i PATH="$T/bin:/usr/bin:/bin" HOME="$T/home" "$@" script -qec "bash $T/x.run" /dev/null >/dev/null 2>&1 || true
}
ok=0
prova() { if grep -q -- "$2" "$T/log"; then echo "ok  $1"; else echo "NO  $1"; ok=1; fi; }
lancia DISPLAY=:9
prova "da File: compare «Tutto pronto»" "ubuthemes --fine-installazione"
prova "da File: «Entra» chiude la sessione" "gnome-session-quit --logout"
lancia DISPLAY=:9 FINTO_FINE=4
prova "schermata non riuscita: avviso in finestra" "zenity --info"
lancia DISPLAY=:9 FINTO_SUDO=1
prova "errore: avviso in finestra, il terminale si chiude" "zenity --error"
lancia
if grep -qE "zenity|fine-installazione|gnome-session-quit" "$T/log"; then echo "NO  senza schermo: solo testo"; ok=1; else echo "ok  senza schermo: solo testo"; fi
exit $ok
