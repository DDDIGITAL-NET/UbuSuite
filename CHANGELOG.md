# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.35]

### Fixed
- UbuDock 1.5.29: the Applications and Overview icons in the dock follow the icon theme even when the theme arrives after the dock (on first start they stayed dark grey).

## [1.0.34]

### Fixed
- Two docks on screen: the installer no longer turns UbuDock on when Dash to Dock, Dash to Panel or Dash2Dock Lite is in use.
- UbuDock 1.5.28: while UbuDock is on, those docks are switched off for the session (their settings are not changed). With Dash to Panel this also removes its bar.

## [1.0.33]

### Added
- Source code of UbuBeam 0.4.13 (the Ubuntu client) in `ububeam/`.

## [1.0.32]

### Changed
- The "UbuBeam Host…" link is hidden: the Mac host is not publicly available yet.
- README: removed the website link until the page is online.

## [1.0.31]

### Fixed
- UbuBeam 0.4.13: in Auto quality the Mac now chooses the bitrate (with its own minimum), so text is sharper.
- UbuBeam 0.4.13: in Auto quality the frame rate now follows the measured latency (60, 45 or 30 fps).

## [1.0.30]

### Added
- GitHub community files: CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, TRADEMARKS, issue and PR templates.
- DISCLAIMER (no warranty, responsibility for misuse) and a note in COPYRIGHT on UbuDecker (AGPL, separate program).

### Changed
- The "Open GitHub" button in the About window now opens the organization page, `github.com/DDDIGITAL-NET`.
- SPDX license header in every source file; COPYRIGHT notes that UbuDecker is a separate AGPL program.

## [1.0.29]

First public release. UbuSuite and the ten apps in one installer, `ubusuite-installer.run`.

### Added
- Ten apps: UbuCleaner, UbuShift, UbuThemes (themes, dock, top bar, widgets), UbuEngine, UbuDecker, Terminale a Colori (twenty looks for gnome-terminal and Ptyxis), UbuBeam (BETA), UbuPadlock (BETA), UbuRemote (BETA), UbuScale.
- UbuRemote Terminal (BETA): terminal from the phone through your own Telegram bot, inside your Tailscale network; off by default.
- Liquid (blur with refraction), Vetro (glass) or no effect in UbuThemes, light or dark, six ready-made themes.
- Snapshot of packages and settings before each operation (last 3 kept).
- Nine languages: Italian, English, German, French, Japanese, Dutch, Polish, Russian, Simplified Chinese.
- Ubuntu 24.04 and 26.04 (GNOME, amd64); the installer stops on other releases.

### Known limits
- Tested only in virtual machines: not on real hardware or a real GPU (Liquid included).
- UbuRemote not tried with a real Telegram bot; bot chats are not end-to-end encrypted. Terminal not tried with a real phone, Tailscale network and HTTPS.
- UbuDecker not tried with a real tablet. UbuShift not tried with a separate backup disk (restore is done in Timeshift).
- UbuPadlock is BETA: work on copies of your files.
- UbuBeam needs UbuBeam Host on the Mac.
- Translations not reviewed by native speakers.
- Changing wallpaper and theme together can, rarely, freeze GNOME Shell (a GNOME Shell defect, seen without the Ubu apps too); the UbuSuite dock works around it.
- Weather widget data comes from Open-Meteo (CC BY 4.0, non-commercial use).
- After removal some desktop settings (dock favourites, personal data) may remain.
- No apt repository for the installer yet: to update, download and run the new one.

[Unreleased]: https://github.com/DDDIGITAL-NET/UbuSuite/compare/v1.0.33...HEAD
[1.0.33]: https://github.com/DDDIGITAL-NET/UbuSuite/releases/tag/v1.0.33
[1.0.32]: https://github.com/DDDIGITAL-NET/UbuSuite/releases/tag/v1.0.32
[1.0.31]: https://github.com/DDDIGITAL-NET/UbuSuite/releases/tag/v1.0.31
[1.0.30]: https://github.com/DDDIGITAL-NET/UbuSuite/releases/tag/v1.0.30
[1.0.29]: https://github.com/DDDIGITAL-NET/UbuSuite/releases/tag/v1.0.29
