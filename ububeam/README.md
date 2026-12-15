# UbuBeam

Client per Ubuntu che apre le app di un Mac come finestre sul computer Linux (**Beam**) e permette di usare un solo mouse e una sola tastiera su entrambi (**UbuFlow**). Versione 0.4.13, sperimentale: video, mouse e tastiera possono non funzionare bene.

**Serve UbuBeam Host in esecuzione sul Mac.** Da solo questo programma non fa nulla.

- Collegamento diretto (rete locale o rete privata come Tailscale), senza server intermedi. Porta predefinita di UbuBeam Host: UDP 39581.
- La prima volta si inserisce il codice mostrato dal Mac.
- UbuFlow richiede [lan-mouse](https://github.com/feschber/lan-mouse) (programma separato, GPL-3.0-or-later), porta UDP 4242.
- Requisiti: Ubuntu 24.04 o successivo (amd64), GTK 4, libadwaita, GStreamer (elenco completo in `packaging/build-deb.sh`, riga `Depends`).

## Compilare

Servono Rust (cargo) e i sorgenti del core [OpenUU](https://github.com/onekb/OpenUU) (MIT), con il commit `7151001`, in `../OpenUU` oppure nella cartella indicata da `OPENUU_SRC`.
La compilazione usa cargo in modalità `--offline`: i crate di `ffi/Cargo.lock` devono essere già in cache.

```sh
sh packaging/build-ffi.sh      # libreria nativa (applica packaging/openuu-direct.patch)
python3 run.py                 # avvio dai sorgenti
sh packaging/build-deb.sh      # pacchetti .deb in dist/
```

Prove: `python3 tests/test_*.py`, una alla volta (`test_window.py` richiede una sessione grafica).

## Licenze

Codice: GPL-3.0-or-later (`LICENSE`). Grafica e icone: CC BY-SA 4.0 (`LICENSE.CC-BY-SA-4.0`). Il core OpenUU e i crate Rust mantengono le proprie licenze.

© 2026 DDDIGITAL, https://dddigital.net. Progetto indipendente, non affiliato né approvato da Canonical, Apple o Anthropic.

---

## English

Ubuntu client that opens a Mac's apps as windows on your Linux computer (**Beam**) and shares one mouse and keyboard between the two (**UbuFlow**). Experimental.

**It needs UbuBeam Host running on the Mac.** It does nothing on its own.

Direct connection only (local or private network). Build with `packaging/build-ffi.sh` then `packaging/build-deb.sh`; you need the OpenUU core sources at commit `7151001` in `../OpenUU` or `OPENUU_SRC`. Code GPL-3.0-or-later, artwork CC BY-SA 4.0.
