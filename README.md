<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/DDDIGITAL-NET/UbuSuite/main/assets/banner-readme-1280x320-scuro.png">
    <img alt="UbuSuite" src="https://raw.githubusercontent.com/DDDIGITAL-NET/UbuSuite/main/assets/banner-readme-1280x320-chiaro.png" width="100%">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/DDDIGITAL-NET/UbuSuite/main/assets/logo-ubusuite-bianco.svg">
    <img alt="UbuSuite" src="https://raw.githubusercontent.com/DDDIGITAL-NET/UbuSuite/main/assets/logo-ubusuite-nero.svg" height="64">
  </picture>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL-3.0-or-later" src="https://img.shields.io/badge/code-GPL--3.0--or--later-blue"></a>
  <a href="LICENSE.CC-BY-SA-4.0"><img alt="Artwork: CC BY-SA 4.0" src="https://img.shields.io/badge/artwork-CC%20BY--SA%204.0-lightgrey"></a>
  <img alt="Ubuntu 24.04 and 26.04" src="https://img.shields.io/badge/Ubuntu-24.04%20%7C%2026.04-orange">
  <a href="https://ko-fi.com/dddigitalnet"><img alt="Support on Ko-fi" src="https://img.shields.io/badge/Ko--fi-Support-FF5E5B?logo=ko-fi&logoColor=white"></a>
</p>

# UbuSuite

[Italiano](README.it.md)

Installs, updates, repairs and removes the Ubu apps on Ubuntu 24.04 and 26.04 (GNOME, amd64), from a single window and a single installer.

<p align="center"><img alt="UbuSuite: welcome, computer check and My apps" src="https://raw.githubusercontent.com/DDDIGITAL-NET/UbuSuite/main/assets/demo-ubusuite.gif" width="760"></p>

## What it does

- One installer puts all the apps on; it first checks the Ubuntu version and the processor.
- Opens and removes the apps from one window (GTK4 / libadwaita).
- Saves a snapshot of packages and settings before each operation (last 3 kept; can be turned off).
- The only privileged part is one helper (via `pkexec`) that accepts only names from a fixed list.
- The apps ship inside the installer; it does not add any apt repository.
- Nine languages: Italian, English, German, French, Japanese, Dutch, Polish, Russian, Simplified Chinese.

## Included apps

| App | What it does |
|---|---|
| UbuCleaner | Free up space: scan and clean |
| UbuShift | System snapshots along a timeline, with Timeshift |
| UbuThemes | Themes, dock, top bar and widgets |
| UbuEngine | AI models on your computer (engine and models downloaded separately) |
| UbuDecker | Your tablet or phone as a button deck |
| Terminale a Colori | Twenty looks for gnome-terminal and Ptyxis |
| UbuScale | Your Tailscale devices (needs Tailscale) |
| UbuBeam (BETA) | Mac apps as windows (needs a Mac running UbuBeam Host, not publicly available yet; [source](ububeam/)) |
| UbuPadlock (BETA) | Locked USB drives (LUKS2): try it with copies of your files |
| UbuRemote (BETA) | Your computer from your phone via your own Telegram bot; off until you turn it on |

## Install

Requires Ubuntu 24.04 or 26.04 with GNOME, amd64, and an Internet connection (Ubuntu dependencies).

Download `ubusuite-installer.run` from the [Releases](https://github.com/DDDIGITAL-NET/UbuSuite/releases), together with `SHA256SUMS`, `SHA256SUMS.asc` and [KEYS.asc](KEYS.asc), verify it, then run it:

```bash
gpg --import KEYS.asc                 # from this repository
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
bash ubusuite-installer.run
```

It asks for your password once. Log out and back in when it is done. There is no apt repository for the installer itself yet: to update, download and run the new one.

Remove: from UbuSuite (My apps, or Settings, Remove UbuSuite), or `sudo apt purge ubusuite` (apps stay).

## Build and test from source

```bash
packaging/build-deb.sh        # builds dist/ubusuite_<version>_all.deb and ubu-terminali-colori
tests/run.sh [FOLDER]         # throwaway root (bwrap) with real apt/dpkg; no password, no changes to your computer
```

## Layout

- `ubusuite/`: window (GTK4/libadwaita) and unprivileged logic
- `helper/ubusuite-helper`: the only root part, via pkexec
- `terminali/`: terminal colour schemes
- `packaging/`, `installer/`, `po/`, `tests/`, `data/`

## Status

The installer has only been tested in virtual machines, not on real hardware. See the [release notes](CHANGELOG.md) for the known limits.

## Contributing and security

[CONTRIBUTING](CONTRIBUTING.md) | [Code of conduct](CODE_OF_CONDUCT.md) | [Security](SECURITY.md) | Contact: info@dddigital.net

## Licenses

- Code: GPL-3.0-or-later ([LICENSE](LICENSE))
- Button deck (UbuDecker): a separate program, AGPL-3.0-or-later, not part of this repository
- Artwork and icons: CC BY-SA 4.0 ([LICENSE.CC-BY-SA-4.0](LICENSE.CC-BY-SA-4.0))
- Third-party parts: under their own licenses, listed in the packages' copyright files

The licenses grant no rights to the names and logos: see [TRADEMARKS.md](TRADEMARKS.md).

Release signing key: `D24B B7DC 7D9A 16AB 7FC2  3462 B077 C197 07DA F804` ([KEYS.asc](KEYS.asc)).

Provided without warranty and used at your own risk; misuse is the responsibility of whoever does it: see [DISCLAIMER.md](DISCLAIMER.md).

(c) 2026 DDDIGITAL, <https://dddigital.net>

Independent project, not affiliated with or endorsed by Canonical, Apple or Anthropic. Ubuntu is a registered trademark of Canonical Ltd. Mac is a trademark of Apple Inc. Claude and Anthropic are trademarks of Anthropic PBC. All other trademarks belong to their owners.
