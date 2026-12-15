#!/bin/sh
# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
# Costruisce senza root i due pacchetti (ubuos/docs/pacchetti-core.md):
#   dist/ububeam-core_<VER>_amd64.deb  client, libreria nativa, /usr/bin/ububeam, icona, licenze (usato dal Centro)
#   dist/ububeam_<VER>_amd64.deb       solo la voce di menu; dipende da ububeam-core (= VER)
# L'icona sta nel -core (eccezione alla convenzione): la mostra la pagina «Beam on Mac» del Centro.
set -eu
P="$(cd "$(dirname "$0")" && pwd)"
SRC="$(dirname "$P")"
VER=0.4.13
LICENSE_SRC="${OPENUU_SRC:-$SRC/../OpenUU}/LICENSE"
LIB="${UBUBEAM_LIB:-$SRC/ffi/target/release/libububeam_ffi.so}"
APPID=io.github.ubuthemes.UbuBeam
GPL=' This program is free software: you can redistribute it and/or modify it
 under the terms of the GNU General Public License as published by the Free
 Software Foundation, either version 3 of the License, or (at your option)
 any later version. It is distributed WITHOUT ANY WARRANTY.
 .
 On Debian systems, the full text is in /usr/share/common-licenses/GPL-3.'
# cartella nuova e privata: si cancella solo ciò che ha creato questa esecuzione
B="$(mktemp -d)"
trap 'rm -rf "$B"' EXIT
trap 'exit 1' INT TERM
umask 022
R="$B/core"
G="$B/gui"
S="$R/usr/share/ububeam"
mkdir -p "$R/DEBIAN" "$S/ububeam/data" "$R/usr/bin" "$R/usr/share/icons/hicolor/scalable/apps" \
  "$R/usr/share/doc/ububeam-core" "$G/DEBIAN" "$G/usr/share/applications" "$G/usr/share/doc/ububeam" "$SRC/dist"

for f in __init__ app core flow flowpage i18n keys player quality remote settings stile window; do
  install -m 644 "$SRC/ububeam/$f.py" "$S/ububeam/$f.py"
done
install -m 644 "$SRC"/ububeam/data/*.svg "$SRC"/ububeam/data/*.jpg "$S/ububeam/data/"
# traduzioni: po/*.po -> /usr/share/locale/<lingua>/LC_MESSAGES/ububeam.mo (fallisce se ne manca una)
python3 "$SRC/po/build-mo.py" ububeam --check >/dev/null
python3 "$SRC/po/build-mo.py" ububeam --out "$R/usr/share/locale" >/dev/null
install -m 755 "$LIB" "$S/ububeam/libububeam_ffi.so"
strip --strip-unneeded "$S/ububeam/libububeam_ffi.so"
install -m 644 "$SRC/run.py" "$S/run.py"
# il comando contiene «from ububeam.app import main»: così il Centro lo riconosce e lo chiude quando accende UbuFlow
printf '#!/bin/sh\nexec python3 -Ic "import sys; sys.path.insert(0, \\"/usr/share/ububeam\\"); from ububeam.app import main; sys.exit(main())" "$@"\n' > "$R/usr/bin/ububeam"
chmod 755 "$R/usr/bin/ububeam"
sed 's#^Exec=.*#Exec=ububeam#' "$SRC/$APPID.desktop.in" > "$G/usr/share/applications/$APPID.desktop"
chmod 644 "$G/usr/share/applications/$APPID.desktop"
install -m 644 "$SRC/ububeam/data/$APPID.svg" "$R/usr/share/icons/hicolor/scalable/apps/$APPID.svg"

D="$R/usr/share/doc/ububeam-core"
{
cat <<'T'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: UbuBeam

Files: *
Copyright: 2026 DDDIGITAL
License: GPL-3+

Files: usr/share/ububeam/ububeam/data/* usr/share/icons/*
Copyright: 2026 DDDIGITAL
License: CC-BY-SA-4.0

Files: usr/share/ububeam/ububeam/libububeam_ffi.so
Copyright: 2026 DDDIGITAL (C interface wrapper); 2026 onekb (OpenUU core); the authors of the statically linked Rust crates
License: GPL-3+ and MIT and Apache-2.0 and BSD-2-Clause and BSD-3-Clause and ISC and MPL-2.0 and Unicode-3.0 and Zlib and CC0-1.0 and Unlicense and CDLA-Permissive-2.0
Comment: Native library built from the OpenUU core (Rust, MIT) plus about 530
 crates listed in Cargo.lock (see Cargo.lock.gz in this directory); a license
 audit of the Linux-relevant crates found only permissive licenses (MIT,
 Apache-2.0, BSD, ISC, Zlib, Unicode-3.0, CC0) and one file-level copyleft
 crate, option-ext (MPL-2.0). No third-party GPL or LGPL crate was found.
 Only the UbuBeam wrapper is GPL-3+: the OpenUU core and the crates keep
 their own licenses.
 The OpenUU core is modified by DDDIGITAL (openuu-direct.patch): no relay,
 STUN or coordination server and no updater, direct connections only.
 The per-crate copyright notices and license texts are in
 /usr/share/doc/ububeam-core/THIRD-PARTY-NOTICES.gz (one entry per crate).
 webpki-roots (Mozilla root certificate data) is under CDLA-Permissive-2.0.
 For crates offered under "A OR B" licenses, the permissive alternative
 (MIT or Apache-2.0) is used; MIT-0, BSL-1.0 and LLVM-exception are not needed.
 MPL-2.0 source offer: option-ext 0.2.0 (MPL-2.0, unmodified) is linked into
 the library. Its source is at https://crates.io/crates/option-ext/0.2.0
 (https://docs.rs/crate/option-ext/0.2.0/source/ and
 https://github.com/soc/option-ext); the exact version and checksum are pinned
 in /usr/share/doc/ububeam-core/Cargo.lock.gz.
 Source offer: the library is rebuilt from the sources in
 /usr/share/doc/ububeam-core/source (lib.rs, Cargo.toml) with the pinned
 Cargo.lock and the OpenUU core v0.10.1 source (MIT) and openuu-direct.patch; request them from
 info@dddigital.net.

License: GPL-3+
T
printf '%s\n' "$GPL"
cat <<'T'

License: CC-BY-SA-4.0
 Creative Commons Attribution-ShareAlike 4.0 International. The full text is
 in /usr/share/doc/ububeam-core/LICENSE.CC-BY-SA-4.0 and at
 https://creativecommons.org/licenses/by-sa/4.0/legalcode

License: Apache-2.0
 On Debian systems, the full text is in /usr/share/common-licenses/Apache-2.0.

License: MPL-2.0
 On Debian systems, the full text is in /usr/share/common-licenses/MPL-2.0.

License: CC0-1.0
 On Debian systems, the full text is in /usr/share/common-licenses/CC0-1.0.

License: BSD-2-Clause
 Full text: /usr/share/doc/ububeam-core/licenses/BSD-2-Clause.txt
 (per-crate copyright lines: THIRD-PARTY-NOTICES.gz).

License: BSD-3-Clause
 Full text: /usr/share/doc/ububeam-core/licenses/BSD-3-Clause.txt
 (per-crate copyright lines: THIRD-PARTY-NOTICES.gz).

License: ISC
 Full text: /usr/share/doc/ububeam-core/licenses/ISC.txt
 (per-crate copyright lines: THIRD-PARTY-NOTICES.gz).

License: Zlib
 Full text: /usr/share/doc/ububeam-core/licenses/Zlib.txt
 (per-crate copyright lines: THIRD-PARTY-NOTICES.gz).

License: Unicode-3.0
 Full text: /usr/share/doc/ububeam-core/licenses/Unicode-3.0.txt

License: Unlicense
 Full text: /usr/share/doc/ububeam-core/licenses/Unlicense.txt

License: CDLA-Permissive-2.0
 Full text: /usr/share/doc/ububeam-core/licenses/CDLA-Permissive-2.0.txt

License: MIT
T
sed 's/^$/./; s/^/ /' "$LICENSE_SRC"
printf '\n'
} > "$D/copyright"
mkdir -p "$D/source" "$D/licenses"
install -m 644 "$SRC/LICENSE.CC-BY-SA-4.0" "$D/"
install -m 644 "$P"/licenses/*.txt "$D/licenses/"
# niente pipeline (sh non ha pipefail): se gen-notices fallisce o è vuoto la build fallisce
NT="$B/notices.txt"
python3 -I "${UBUBEAM_GEN_NOTICES:-$P/gen-notices.py}" "$SRC/ffi/build/ububeam/ffi" > "$NT" || { echo "gen-notices fallito" >&2; exit 1; }
[ -s "$NT" ] || { echo "gen-notices: output vuoto" >&2; exit 1; }
gzip -9n -c "$NT" > "$D/THIRD-PARTY-NOTICES.gz"; chmod 644 "$D/THIRD-PARTY-NOTICES.gz"; rm -f "$NT"
install -m 644 "$SRC/ffi/src/lib.rs" "$SRC/ffi/Cargo.toml" "$D/source/"
gzip -9n -c "$SRC/ffi/Cargo.lock" > "$D/Cargo.lock.gz"; chmod 644 "$D/Cargo.lock.gz"
cat > "$D/NOTICE" <<'T'
UbuBeam
Copyright (c) 2026 DDDIGITAL. UbuBeam code: GPL-3.0-or-later
(/usr/share/common-licenses/GPL-3). Icons: CC BY-SA 4.0
(LICENSE.CC-BY-SA-4.0 in this directory).
The third-party code below keeps its own license.

This package includes, linked into libububeam_ffi.so, code from the
OpenUU core (Rust), Copyright (c) 2026 onekb, MIT License. Full text:
see /usr/share/doc/ububeam-core/copyright and the license below.
The OpenUU core was modified by DDDIGITAL: relay, STUN, coordination
server and updater removed or disabled.
The library also statically contains third-party Rust crates under
their own permissive licenses.

T
cat "$LICENSE_SRC" >> "$D/NOTICE"
chmod 644 "$D/copyright" "$D/NOTICE"

{
printf 'Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/\nUpstream-Name: UbuBeam\n\n'
printf 'Files: *\nCopyright: 2026 DDDIGITAL\nLicense: GPL-3+\n%s\n' "$GPL"
} > "$G/usr/share/doc/ububeam/copyright"

cat > "$R/DEBIAN/control" <<T
Package: ububeam-core
Version: $VER
Architecture: amd64
Section: net
Priority: optional
Maintainer: UbuOS <info@dddigital.net>
Installed-Size: $(du -sk "$R/usr" | cut -f1)
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-secret-1, gir1.2-gstreamer-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad, gstreamer1.0-libav, libc6 (>= 2.38), libgcc-s1
Breaks: ububeam (<< 0.2.0)
Replaces: ububeam (<< 0.2.0)
Description: Open your Mac's apps as UbuOS windows (client)
 UbuBeam streams applications from a Mac onto the UbuOS desktop,
 using the OpenUU core through a native library.
 .
 This package has the client and the library, used by the UbuOS control
 centre, without the menu entry: that is in the ububeam package.
T
cat > "$G/DEBIAN/control" <<T
Package: ububeam
Version: $VER
Architecture: amd64
Section: net
Priority: optional
Maintainer: UbuOS <info@dddigital.net>
Installed-Size: $(du -sk "$G/usr" | cut -f1)
Depends: ububeam-core (= $VER)
Description: Open your Mac's apps as UbuOS windows
 UbuBeam streams applications from a Mac onto the UbuOS desktop.
 .
 This package only adds the menu entry; the client is in ububeam-core.
T
chmod 644 "$R/DEBIAN/control" "$G/DEBIAN/control"
find "$B" -type d -exec chmod 755 {} + -exec chmod g-s {} +
# controllo finale bloccante: nessuna traccia personale nei file dei pacchetti
if [ -z "${UBUBEAM_SKIP_TRACE_CHECK:-}" ]; then
  BAD="$(grep -rlaE "/home/${UBUBEAM_TRACE_EXTRA:+|$UBUBEAM_TRACE_EXTRA}" "$R" "$G" || true)"
  [ -z "$BAD" ] || { echo "tracce personali nel pacchetto:" >&2; echo "$BAD" >&2; exit 1; }
fi
dpkg-deb --root-owner-group -b "$R" "$SRC/dist/ububeam-core_${VER}_amd64.deb"
dpkg-deb --root-owner-group -b "$G" "$SRC/dist/ububeam_${VER}_amd64.deb"
