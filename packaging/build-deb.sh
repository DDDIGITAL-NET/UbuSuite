#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
# Costruisce senza root dist/ubusuite_<VERSION>_all.deb e dist/ubu-terminali-colori_<VERSION>_all.deb. Uso: packaging/build-deb.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(dirname "$HERE")
VERSION=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$SRC/ubusuite/__init__.py")
ID=io.github.ubuthemes.UbuSuite
R=$(mktemp -d)
T=$(mktemp -d)
trap 'rm -rf "$R" "$T"' EXIT INT TERM
umask 022
chmod 755 "$R"
A="$R/usr/share/ubusuite"
install -d "$A/ubusuite" "$A/data/icone" "$R/DEBIAN" "$SRC/dist"
install -m 755 "$SRC/ubusuite-app" "$A/"
install -m 644 "$SRC"/ubusuite/*.py "$A/ubusuite/"
install -m 644 "$SRC/data/gufo-symbolic.svg" "$A/data/"
install -m 644 "$SRC/LICENSE" "$SRC/LICENSE.CC-BY-SA-4.0" "$SRC/COPYRIGHT" "$A/"   # letti dalla finestra
install -m 644 "$SRC"/data/icone/*.svg "$A/data/icone/"
install -D -m 755 "$SRC/helper/ubusuite-helper" "$R/usr/libexec/ubusuite/ubusuite-helper"
install -D -m 644 "$SRC/data/$ID.policy" "$R/usr/share/polkit-1/actions/$ID.policy"
install -D -m 644 "$SRC/data/deposito.conf" "$R/etc/ubusuite/deposito.conf"
install -D -m 644 "$SRC/data/$ID.svg" "$R/usr/share/icons/hicolor/scalable/apps/$ID.svg"
install -D -m 644 "$HERE/$ID.desktop" "$R/usr/share/applications/$ID.desktop"
install -D -m 644 "$HERE/ubusuite-controllo.service" "$R/usr/lib/systemd/user/ubusuite-controllo.service"
install -D -m 644 "$HERE/ubusuite-controllo.timer" "$R/usr/lib/systemd/user/ubusuite-controllo.timer"
install -d "$R/usr/bin"
printf '#!/bin/sh\nexec /usr/bin/python3 /usr/share/ubusuite/ubusuite-app "$@"\n' > "$R/usr/bin/ubusuite"
chmod 755 "$R/usr/bin/ubusuite"
if ls "$SRC"/po/*.po >/dev/null 2>&1; then
    python3 "$SRC/po/build-mo.py" ubusuite --out "$R/usr/share/locale" >/dev/null
fi
D="$R/usr/share/doc/ubusuite"
install -d "$D"
install -m 644 "$SRC/README.md" "$SRC/LICENSE" "$SRC/LICENSE.CC-BY-SA-4.0" "$D/"
install -m 644 "$SRC/COPYRIGHT" "$D/copyright"
install -m 755 "$HERE/postrm" "$R/DEBIAN/postrm"
echo /etc/ubusuite/deposito.conf > "$R/DEBIAN/conffiles"
cat > "$R/DEBIAN/control" <<EOT
Package: ubusuite
Version: $VERSION
Architecture: all
Maintainer: DDDIGITAL <info@dddigital.net>
Installed-Size: $(du -sk --exclude=DEBIAN "$R" | cut -f1)
Depends: python3, python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.5), librsvg2-common, apt, gpgv, pkexec | policykit-1
Recommends: libnotify-bin
Section: admin
Priority: optional
Description: installa e tiene aggiornate le app Ubu
 Scansione del computer, scelta delle app, istantanea e una sola richiesta di password.
 I pacchetti arrivano da un deposito apt firmato.
EOT
dpkg-deb --root-owner-group -Zxz --build "$R" "$SRC/dist/ubusuite_${VERSION}_all.deb"

chmod 755 "$T"
install -D -m 755 "$SRC/terminali/ubu-terminali-colori" "$T/usr/libexec/ubu-terminali-colori"
install -D -m 755 "$SRC/terminali/ubu-terminale-benvenuto" "$T/usr/libexec/ubu-terminale-benvenuto"
install -D -m 644 "$SRC/terminali/colori.json" "$T/usr/share/ubu-terminali-colori/colori.json"
for f in "$SRC"/terminali/temi/gtk-*.css; do install -D -m 644 "$f" "$T/usr/share/ubu-terminali-colori/temi/${f##*/}"; done
install -D -m 644 "$SRC/terminali/ubu-terminali-colori.desktop" "$T/etc/xdg/autostart/ubu-terminali-colori.desktop"
install -D -m 644 "$SRC/COPYRIGHT" "$T/usr/share/doc/ubu-terminali-colori/copyright"
# l'app «Terminale a Colori»
python3 "$SRC/po/build-mo.py" ubu-terminali-colori --out "$T/usr/share/locale" >/dev/null
install -D -m 755 "$SRC/terminali/terminale-a-colori" "$T/usr/bin/terminale-a-colori"
install -D -m 644 "$SRC/terminali/io.github.ubuthemes.TerminaleColori.desktop" "$T/usr/share/applications/io.github.ubuthemes.TerminaleColori.desktop"
install -D -m 644 "$SRC/data/icone/terminali.svg" "$T/usr/share/icons/hicolor/scalable/apps/io.github.ubuthemes.TerminaleColori.svg"
install -d "$T/DEBIAN"
cat > "$T/DEBIAN/control" <<EOT
Package: ubu-terminali-colori
Version: $VERSION
Architecture: all
Maintainer: DDDIGITAL <info@dddigital.net>
Installed-Size: $(du -sk --exclude=DEBIAN "$T" | cut -f1)
Depends: python3, python3-gi, gir1.2-glib-2.0, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.5)
Recommends: gnome-terminal | ptyxis, dconf-gsettings-backend
Section: gnome
Priority: optional
Description: profili colorati per il terminale (gnome-terminal e Ptyxis)
 Venti aspetti: scuri, chiari, rétro e trasparenti. Si aggiungono all'accesso di ogni utente,
 senza cambiare il profilo predefinito; tolto il pacchetto, spariscono all'accesso successivo.
EOT
dpkg-deb --root-owner-group -Zxz --build "$T" "$SRC/dist/ubu-terminali-colori_${VERSION}_all.deb"
