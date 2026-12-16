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
  <a href="LICENSE"><img alt="Licenza: GPL-3.0-or-later" src="https://img.shields.io/badge/codice-GPL--3.0--or--later-blue"></a>
  <a href="LICENSE.CC-BY-SA-4.0"><img alt="Grafica: CC BY-SA 4.0" src="https://img.shields.io/badge/grafica-CC%20BY--SA%204.0-lightgrey"></a>
  <img alt="Ubuntu 24.04 e 26.04" src="https://img.shields.io/badge/Ubuntu-24.04%20%7C%2026.04-orange">
  <a href="https://ko-fi.com/dddigitalnet"><img alt="Sostienici su Ko-fi" src="https://img.shields.io/badge/Ko--fi-Sostienici-FF5E5B?logo=ko-fi&logoColor=white"></a>
</p>

# UbuSuite

[English](README.md)

Installa, aggiorna, ripara e rimuove le app Ubu su Ubuntu 24.04 e 26.04 (GNOME, amd64), da una sola finestra e con un solo installatore.

<p align="center"><img alt="UbuSuite: benvenuto, controllo del computer e le mie app" src="https://raw.githubusercontent.com/DDDIGITAL-NET/UbuSuite/main/assets/demo-ubusuite.gif" width="760"></p>

## Cosa fa

- Un installatore mette tutte le app; prima controlla la versione di Ubuntu e il processore.
- Apre e rimuove le app da una finestra (GTK4 / libadwaita).
- Salva una copia di pacchetti e impostazioni prima di ogni operazione (le ultime 3; si può spegnere).
- L'unica parte con privilegi è un aiutante (via `pkexec`) che accetta solo nomi di un elenco fisso.
- Le app sono dentro l'installatore; non aggiunge nessun deposito apt.
- Nove lingue: italiano, inglese, tedesco, francese, giapponese, olandese, polacco, russo, cinese semplificato.

## Le app incluse

| App | Cosa fa |
|---|---|
| UbuCleaner | Libera spazio: scansione e pulizia |
| UbuShift | Copie di sistema nel tempo, con Timeshift |
| UbuThemes | Temi, dock, barra in alto e widget |
| UbuEngine | Modelli AI sul computer (motore e modelli si scaricano a parte) |
| UbuDecker | Il tablet o il telefono come pulsantiera |
| Terminale a Colori | Venti aspetti per gnome-terminal e Ptyxis |
| UbuScale | I tuoi dispositivi Tailscale (serve Tailscale) |
| UbuBeam (BETA) | Le app del Mac come finestre (serve un Mac con UbuBeam Host, non ancora pubblico; [sorgente](ububeam/)) |
| UbuPadlock (BETA) | Chiavette chiuse a chiave (LUKS2): provala con copie dei tuoi file |
| UbuRemote (BETA) | Il computer dal telefono con un bot Telegram tuo; spenta finché non la attivi |

## Installare

Serve Ubuntu 24.04 o 26.04 con GNOME, amd64, e la connessione a Internet (dipendenze di Ubuntu).

Scarica `ubusuite-installer.run` dalle [Release](https://github.com/DDDIGITAL-NET/UbuSuite/releases), insieme a `SHA256SUMS`, `SHA256SUMS.asc` e [KEYS.asc](KEYS.asc), verificalo, poi avvialo:

```bash
gpg --import KEYS.asc                 # da questo repository
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum -c SHA256SUMS
bash ubusuite-installer.run
```

Chiede la password una volta. Alla fine esci e rientra. Per ora non c'è un deposito apt per l'installatore: per aggiornare si scarica e si avvia il nuovo.

Rimuovere: da UbuSuite («Le mie app», oppure «Impostazioni», «Rimuovi UbuSuite»), o `sudo apt purge ubusuite` (le app restano).

## Costruire e provare dai sorgenti

```bash
packaging/build-deb.sh        # crea dist/ubusuite_<versione>_all.deb e ubu-terminali-colori
tests/run.sh [CARTELLA]       # radice usa e getta (bwrap) con apt/dpkg veri; niente password, nessuna modifica al computer
```

## Struttura

- `ubusuite/`: finestra (GTK4/libadwaita) e logica senza privilegi
- `helper/ubusuite-helper`: l'unica parte root, via pkexec
- `terminali/`: aspetti dei terminali
- `packaging/`, `installer/`, `po/`, `tests/`, `data/`

## Stato

L'installatore è stato provato solo in macchine virtuali, non su hardware vero. Limiti noti nel [CHANGELOG](CHANGELOG.md).

## Contribuire e sicurezza

[CONTRIBUTING](CONTRIBUTING.md) | [Codice di condotta](CODE_OF_CONDUCT.md) | [Sicurezza](SECURITY.md) | Contatto: info@dddigital.net

## Licenze

- Codice: GPL-3.0-or-later ([LICENSE](LICENSE))
- Pulsantiera (UbuDecker): programma a parte, AGPL-3.0-or-later, non incluso in questo repository
- Grafica e icone: CC BY-SA 4.0 ([LICENSE.CC-BY-SA-4.0](LICENSE.CC-BY-SA-4.0))
- Parti di terzi: con le loro licenze, nei file copyright dei pacchetti

Le licenze non danno diritti su nomi e loghi: vedi [TRADEMARKS.md](TRADEMARKS.md).

Chiave di firma dei rilasci: `D24B B7DC 7D9A 16AB 7FC2  3462 B077 C197 07DA F804` ([KEYS.asc](KEYS.asc)).

Fornito senza garanzia e usato a proprio rischio; l'uso improprio è responsabilità di chi lo fa: vedi [DISCLAIMER.md](DISCLAIMER.md).

© 2026 DDDIGITAL, <https://dddigital.net>

Progetto indipendente, non affiliato a Canonical, Apple o Anthropic né approvato da loro. Ubuntu è un marchio registrato di Canonical Ltd. Mac è un marchio di Apple Inc. Claude e Anthropic sono marchi di Anthropic PBC. Gli altri marchi sono dei rispettivi proprietari.
