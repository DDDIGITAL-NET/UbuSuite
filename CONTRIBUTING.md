# Contributing

Thanks for helping. Contact: info@dddigital.net. / Grazie del contributo; si accettano issue e PR in italiano o inglese.

## Before you start

- Open an issue first for anything bigger than a small fix, so we agree on the direction.
- Supported targets: Ubuntu 24.04 and 26.04, GNOME, amd64.
- Security problems: do not open an issue, see [SECURITY.md](SECURITY.md).

## Code

- Python 3 (GTK4/libadwaita) and POSIX/bash scripts. Keep changes small and in the style of the surrounding code.
- Source texts are in Italian, marked `_("...")`. After changing texts, run `po/build-mo.py ubusuite --check` (every text translated in every language, same placeholders); `--pot` updates the template.
- The only privileged code is `helper/ubusuite-helper`. Keep it accepting only names from the fixed list; never widen it without discussion.
- New files get a two-line header: `SPDX-License-Identifier: GPL-3.0-or-later` and `Copyright (C) 2026 DDDIGITAL` (or your name, see below).

## Tests

```bash
tests/run.sh
```

Runs in a throwaway root (bwrap) with real apt and dpkg: no password, no changes to your computer. Never run the installer on your own system to test a change. Add or update a test for new logic.

## Pull requests

1. Fork, branch from `main`.
2. One topic per PR; describe what and why, and how you tested.
3. Make sure `tests/run.sh` passes.

## Licensing of contributions

By sending a contribution you agree it is licensed under the license of the part you change: GPL-3.0-or-later for code, AGPL-3.0-or-later for the button deck (UbuDecker), CC BY-SA 4.0 for artwork. You keep your copyright. No rights over the names and logos are granted ([TRADEMARKS.md](TRADEMARKS.md)).

By participating you accept the [Code of Conduct](CODE_OF_CONDUCT.md).
