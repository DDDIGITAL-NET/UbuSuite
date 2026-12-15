#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""Ogni schermata e ogni tasto, con aiutante, apt e dpkg veri nella radice usa e getta; scatti in $SCATTI.
La finestra vive su gtk4-broadwayd senza browser: niente sullo schermo di nessuno."""
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

assert os.path.exists("/PROVA-USA-E-GETTA"), "solo nella radice usa e getta"
QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), "/usr/share/ubusuite"]
import deposito as dp  # noqa: E402

SCATTI = Path(os.environ["SCATTI"])
SCATTI.mkdir(parents=True, exist_ok=True)
T = Path(tempfile.mkdtemp())
(T / "repo/pool").mkdir(parents=True)
POOL = T / "repo/pool"
(T / "run").mkdir(mode=0o700)
os.environ.update(HOME=str(T / "home"), XDG_RUNTIME_DIR=str(T / "run"), XDG_CONFIG_HOME=str(T / "home/.config"),
                  XDG_DATA_HOME=str(T / "home/.local/share"), XDG_STATE_HOME=str(T / "home/.local/state"),
                  XDG_CACHE_HOME=str(T / "home/.cache"), GSETTINGS_BACKEND="memory", GDK_BACKEND="broadway",
                  BROADWAY_DISPLAY=":7", GSK_RENDERER="cairo", NO_AT_BRIDGE="1", GTK_A11Y="none",
                  UBUSUITE_HELPER="/usr/libexec/ubusuite/ubusuite-helper")
(T / "home").mkdir()
broadway = subprocess.Popen(["gtk4-broadwayd", ":7"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

from ubusuite import core  # noqa: E402
from ubusuite.window import Applicazione, Finestra  # noqa: E402
from ubusuite.stile import Adw, Gio, GLib, Gtk  # noqa: E402
from gi.repository import Graphene  # noqa: E402

# ---- deposito di prova
subprocess.run("dpkg -r ubudock-core ubuwidgets-core ubuscale ubuscale-core ubucleaner ubucleaner-core ubuthemes", shell=True, capture_output=True)
VERSIONI = {"beam": "0.4.3", "cleaner": "0.6.3", "decker": "0.4.3", "engine": "1.8.0", "scale": "1.5.0",
            "padlock": "0.9.0", "remote": "0.1.5", "shift": "1.0.0", "themes": "1.4.2"}


def app(i, v, **kw):
    if i in ("padlock", "remote", "shift"):
        return dp.pacchetto(POOL, f"ubu{i}", v, **kw)
    if i == "themes":  # con i nuclei di dock e widget
        for nucleo in ("ubudock-core", "ubuwidgets-core"):
            dp.pacchetto(POOL, nucleo, v)
        desktop = "usr/share/applications/io.github.ubuthemes.UbuThemes.desktop"
        return dp.pacchetto(POOL, "ubuthemes", v, f"ubudock-core (= {v}), ubuwidgets-core (= {v})",
                            extra={desktop: f"[Desktop Entry]\nType=Application\nName=UbuThemes\nExec=touch {T}/aperta-{i}\n"},
                            **kw)
    desktop = f"usr/share/applications/io.github.ubuthemes.Ubu{i.capitalize()}.desktop"
    dp.pacchetto(POOL, f"ubu{i}-core", v, **kw)
    dp.pacchetto(POOL, f"ubu{i}", v, f"ubu{i}-core (= {v})",
                 extra={desktop: f"[Desktop Entry]\nType=Application\nName=Ubu{i}\nExec=touch {T}/aperta-{i}\n"})


for i, v in VERSIONI.items():
    app(i, v, **({"postinst": "sleep 2"} if i == "themes" else {}))
app("cleaner", "0.6.1")
home, pub = dp.chiave(T)
dp.indicizza(T / "repo", home)
dp.configura(f"file://{T}/repo", pub, host_mac="https://x.invalid/host")
dp.esegui("dpkg", "-i", str(POOL / "ubucleaner-core_0.6.1_all.deb"), str(POOL / "ubucleaner_0.6.1_all.deb"))

# ---- guida della finestra
ctx = GLib.MainContext.default()
fatti, errori = [], []


def gira(s=0.05):
    fine = time.monotonic() + s
    while time.monotonic() < fine:
        ctx.iteration(False)
        time.sleep(0.005)


def prova(nome, vero, extra=""):
    fatti.append(bool(vero))
    print(("  ok   " if vero else "  NO   ") + nome + ("" if vero else f"  [{extra}]"), flush=True)


def attendi(cond, s=40, nome=""):
    fine = time.monotonic() + s
    while time.monotonic() < fine:
        gira(0.1)
        if cond():
            return True
    raise AssertionError(f"mai successo: {nome} (pagina: {w.pagina})")


def pagina(nome, s=40):
    attendi(lambda: w.pagina == nome and not w.operazione, s, nome)
    gira(0.5)


def tutti(widget):
    yield widget
    c = widget.get_first_child()
    while c:
        yield from tutti(c)
        c = c.get_next_sibling()


def radice():
    return w.stack.get_visible_child()


def testi(dove=None):
    return " | ".join(x.get_label() for x in tutti(dove or radice()) if isinstance(x, Gtk.Label) and not x.has_css_class("targa-beta"))


def tasti(testo, dove=None):
    return [x for x in tutti(dove or radice()) if isinstance(x, Gtk.Button) and x.get_label() == testo]


def clic(testo, n=0, dove=None):
    t = tasti(testo, dove)
    assert len(t) > n, f"manca il tasto {testo!r} in {w.pagina}: {testi(dove)}"
    assert t[n].get_sensitive(), f"tasto spento: {testo}"
    t[n].emit("clicked")
    gira(0.2)


def scatta(nome, finestra=None):
    f = finestra or w
    gira(0.7)
    for _n in range(30):
        lar, alt = f.get_width(), f.get_height()
        s = Gtk.Snapshot()
        Gtk.WidgetPaintable.new(f).snapshot(s, lar, alt)
        nodo = s.to_node()
        if nodo:  # senza browser collegato il disegno va a volte sollecitato
            break
        f.queue_draw()
        gira(0.2)
    assert nodo, f"niente da fotografare: {nome}"
    f.get_renderer().render_texture(nodo, Graphene.Rect().init(0, 0, lar, alt)).save_to_png(str(SCATTI / f"{nome}.png"))


def rispondi(r):
    w.dialogo.response(r)
    w.dialogo.close()
    gira(0.4)


application = Applicazione(Gio.ApplicationFlags.NON_UNIQUE)
application.register()
Gtk.Settings.get_default().set_property("gtk-enable-animations", False)
Gtk.Settings.get_default().set_property("gtk-xft-dpi", 96 * 1024)  # senza, in broadway gli sp di libadwaita valgono 0
Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
lanciati = []
core.controllo_periodico = lambda acceso: lanciati.append(("timer", acceso))


def finestra(tema="scuro", misura=None, **pref):
    p = core.preferenze()
    p.update(aspetto=tema, **pref)
    core.salva_preferenze(p)
    f = Finestra(application)
    f.esci_sessione = lambda: lanciati.append(("esci",))
    f.impostazioni_rete = lambda: lanciati.append(("rete",))
    if misura:  # senza browser la misura si dà prima di mostrare
        f.set_default_size(*misura)
    f.present()
    gira(0.8)
    return f


def flusso():
    global w
    w = finestra()
    w.avvia()
    prova("apertura", w.pagina == "apertura")
    scatta("01-apertura")
    memoria = core.memoria
    core.memoria = lambda: (time.sleep(2.5), memoria())[1]
    clic("Inizia")
    attendi(lambda: w.pagina == "scansione" and "3/6" in testi())
    scatta("02-scansione")
    pagina("computer")
    core.memoria = memoria
    prova("il computer: UbuCleaner 0.6.1 presente", "UbuCleaner 0.6.1 è già installata" in testi(), testi())
    scatta("03-computer")
    prova("il computer: conta le app, senza funzioni in più", "App Ubu già presenti: 1." in testi() and "Funzione in più" not in testi(), testi())
    # con i Terminale a Colori: le app restano una, i terminali si dicono a parte (non «2»)
    w.presenti = dict(w.presenti, **{core.TERMINALI.principale: "1.0.7"})
    w.computer()
    gira(0.3)
    prova("il computer: Terminale a Colori come funzione in più, fuori dal conto",
          "App Ubu già presenti: 1. Funzione in più già presente: Terminale a Colori." in testi(), testi())
    del w.presenti[core.TERMINALI.principale]
    w.computer()
    gira(0.3)
    clic("Rifai la scansione")
    pagina("computer")
    clic("Scegli le app")
    pagina("scelta")
    prova("preselezione senza Beam, Engine, Shift, Terminali", w.scelte == {"cleaner", "decker", "scale", "themes"}, w.scelte)
    prova("terminali: voce spenta finché il pacchetto manca", "Non ancora disponibile" in testi())
    prova("nota di UbuBeam nella scheda", "Serve anche UbuBeam Host sul Mac. In casa basta la stessa rete." in testi())
    prova("aggiornamento riconosciuto", "Aggiorna da 0.6.1" in testi())
    scatta("04-scelta")
    carte = [x for x in tutti(radice()) if isinstance(x, Gtk.ToggleButton) and x.has_css_class("carta")]
    carte[0].set_active(True)
    gira()
    prova("spunta Beam", "beam" in w.scelte and "5 app" in testi(w.stack.get_visible_child().get_parent()), testi())
    carte[0].set_active(False)
    clic("Tutte")
    prova("Tutte: nove, senza terminali", len(w.scelte) == 9, w.scelte)
    clic("Continua")
    pagina("riepilogo")
    prova("riepilogo: 8 da installare, 1 da aggiornare", "App da installare: 8, da aggiornare: 1" in testi(), testi())
    prova("riepilogo: nota Beam e collegamento Host", "UbuScale (e Tailscale sul Mac)" in testi() and tasti("UbuBeam Host…"), testi())
    clic("Indietro")
    for c in [x for x in tutti(radice()) if isinstance(x, Gtk.ToggleButton) and x.has_css_class("carta")]:
        if c.get_sensitive():
            nome = testi(c)
            c.set_active(not ("UbuBeam" in nome.split(" | ")[0] or "UbuEngine" in nome.split(" | ")[0]))
    clic("Continua")
    pagina("riepilogo")
    prova("senza Beam, niente collegamento", not tasti("UbuBeam Host…"))
    scatta("06-riepilogo")

    # password annullata
    vero = os.environ["UBUSUITE_HELPER"]
    finto = T / "annulla"
    finto.write_text("#!/bin/sh\nexit 126\n")
    finto.chmod(0o755)
    os.environ["UBUSUITE_HELPER"] = str(finto)
    clic("Installa")
    pagina("riepilogo")
    prova("password annullata: si torna al riepilogo", "Non ho cambiato niente." == w.dialogo.get_heading() and "ubudock-core" not in dp.stato())
    rispondi("no")
    os.environ["UBUSUITE_HELPER"] = vero

    clic("Installa")
    attendi(lambda: "Installazione…" in testi(), 60, "installazione")
    prova("durante dpkg non si interrompe", not tasti("Interrompi e ripristina")[0].get_sensitive())
    clic("Mostra dettagli")
    clic("Mostra dettagli")
    scatta("08-installazione")
    pagina("fine", 90)
    s = dp.stato()
    prova("sette app installate davvero", all(p in s for p in ("ubupadlock", "ubushift", "ubudock-core", "ubuthemes", "ubuwidgets-core", "ubuscale", "ubudecker", "uburemote"))
          and s["ubucleaner"] == "0.6.3" and "ububeam" not in s, s.keys())
    prova("fine: UbuDock spento non viene promesso", "vedere: UbuDock" not in testi() and "accendilo da UbuThemes" in testi() or "poi accendi UbuDock" in testi(), testi())
    prova("fine: conteggio ed esci", "App installate: 6, aggiornate: 1." in testi() and tasti("Esci ora"), testi())
    scatta("09-fine")
    clic("Esci ora")
    prova("Esci ora", ("esci",) in lanciati)
    prova("una sola istantanea (l'annullata non resta) e controllo giornaliero acceso", len(w.istantanee.elenco()) == 1 and ("timer", True) in lanciati)

    clic("Le mie app")
    pagina("mie")
    dock = [x for x in tutti(radice()) if isinstance(x, Gtk.Button) and x.has_css_class("tessera")]
    dock[8].emit("clicked")
    gira(0.5)
    prova("mie app: barra di UbuThemes", all(tasti(t) for t in ("Apri", "Ripara", "Rimuovi")) and not tasti("Aggiorna")[0].get_sensitive())
    scatta("10-mie-app")
    clic("Apri")
    attendi(lambda: (T / "aperta-themes").exists(), 5, "Apri")
    prova("Apri lancia l'app", True)

    # aggiornamento pubblicato
    app("themes", "1.4.3")
    dp.indicizza(T / "repo", home)
    clic("Aggiornamenti")
    pagina("aggiornamenti")
    prova("un aggiornamento", "Un aggiornamento." in testi() and "UbuThemes 1.4.2 → 1.4.3" in testi(), testi())
    scatta("11-aggiornamenti")
    clic("Aggiorna")
    pagina("aggiornamenti", 60)
    prova("aggiornata a 1.4.3", dp.stato()["ubuthemes"] == "1.4.3" and "Tutto aggiornato." in testi(), testi())

    # ripara
    Path("/usr/share/prova-ubudock-core/versione").unlink()
    clic("Le mie app")
    pagina("mie")
    w.selezionata = "themes"
    w.mie()
    clic("Ripara")
    pagina("ripara")
    prova("diagnosi: file mancanti", "Mancanti o modificati" in testi(), testi())
    scatta("12-ripara")
    clic("Ripara")
    attendi(lambda: Path("/usr/share/prova-ubudock-core/versione").exists() and w.pagina == "ripara" and not w.operazione,
            60, "ripara")
    gira(0.5)
    prova("riparata: file tornato", "Va tutto bene." in testi(), testi())
    clic("Annulla" if tasti("Annulla") else "Indietro")
    pagina("mie")

    # rimuovi
    (core.CONFIG / "ubuwidgets").mkdir(parents=True, exist_ok=True)
    (core.CONFIG / "ubuwidgets/w.json").write_text("{}")
    w.selezionata = "themes"
    w.mie()
    clic("Rimuovi")
    scatta("13-rimuovi", w.dialogo)
    scatta("13-rimuovi-sotto")
    rispondi("no")
    prova("Annulla non rimuove", "ubuthemes" in dp.stato())

    # password annullata in rimozione: prima dell'autorizzazione si può solo leggere
    corri, toccati = core.corri, []
    core.corri = lambda cmd, *a, **kw: (cmd[0] in ("python3", "systemctl", "gnome-extensions") or cmd[1] in ("set", "load", "reset")) \
        and toccati.append(cmd) or corri(cmd, *a, **kw)
    os.environ["UBUSUITE_HELPER"] = str(finto)
    for i in ("themes", "decker"):
        w.selezionata = i
        w.mie()
        clic("Rimuovi")
        rispondi("si")
        pagina("mie")
        prova(f"password annullata rimuovendo {i}: niente toccato",
              w.dialogo.get_heading() == "Non ho cambiato niente." and not toccati and f"ubu{i}" in dp.stato(), toccati)
        toccati.clear()
        rispondi("no")
    core.corri, os.environ["UBUSUITE_HELPER"] = corri, vero
    w.selezionata = "themes"
    w.mie()
    clic("Rimuovi")
    rispondi("si")
    attendi(lambda: "ubuthemes" not in dp.stato() and w.pagina == "mie" and not w.operazione, 60)
    prova("rimossa, impostazioni conservate", (core.CONFIG / "ubuwidgets/w.json").exists() and "ubuwidgets-core" not in dp.stato()
          and "ubudock-core" not in dp.stato())
    w.selezionata = "scale"
    w.mie()
    (core.CONFIG / "ubuscale").mkdir(parents=True, exist_ok=True)
    clic("Rimuovi")
    w.interruttore.set_active(True)
    rispondi("si")
    attendi(lambda: "ubuscale" not in dp.stato() and w.pagina == "mie" and not w.operazione, 60)
    gira(0.5)
    prova("rimossa con le impostazioni", not (core.CONFIG / "ubuscale").exists())

    # clic su un'app spenta: la propone
    spente = [x for x in tutti(radice()) if isinstance(x, Gtk.Button) and x.has_css_class("tessera") and "Non installata" in testi(x)]
    spente[0].emit("clicked")
    gira(0.5)
    prova("app non installata: proposta", w.dialogo.get_heading() == "Installare UbuBeam?", w.dialogo.get_heading())
    rispondi("si")
    pagina("riepilogo")
    prova("riepilogo della sola Beam", "App da installare: 1" in testi())
    scatta("06-riepilogo-beam")

    # impostazioni
    w.vai_mie()
    clic("Impostazioni")
    pagina("impostazioni")
    scatta("14-impostazioni")
    sw = [x for x in tutti(radice()) if isinstance(x, Gtk.Switch)]
    sw[0].set_active(False)
    prova("interruttore controllo: spegne il timer", ("timer", False) in lanciati and core.preferenze()["controlla"] is False)
    sw[0].set_active(True)
    sw[1].set_active(False)
    prova("interruttore istantanea", core.preferenze()["istantanea"] is False)
    sw[1].set_active(True)
    w._imposta("aspetto", "auto")
    w.vai_impostazioni()
    for atteso in ("chiaro", "scuro", "auto"):
        t = {"auto": "Automatico", "chiaro": "Chiaro", "scuro": "Scuro"}[core.preferenze()["aspetto"]]
        clic(t)
        prova(f"aspetto {atteso}", core.preferenze()["aspetto"] == atteso)
    w._imposta("aspetto", "scuro")
    w._aspetto()
    w.vai_impostazioni()
    clic("Apri")
    prova("registro", "aiutante: " in w.finestra_registro.get_content().get_last_child().get_child().get_buffer().props.text)
    w.finestra_registro.close()
    clic("Mostra")
    info = w.finestra_info
    t = testi(info)
    prova("informazioni e licenza", all(x in t for x in ("© 2026 DDDIGITAL", "Wise by Design.", "dddigital.net", "github.com/DDDIGITAL-NET",
                                                         "info@dddigital.net", "AGPL-3.0-or-later", "CC BY-SA 4.0")), t)
    scatta("23-informazioni", info)
    prova("Esc chiude le informazioni", any(isinstance(c, Gtk.ShortcutController) and any(s.get_trigger().to_string() == "Escape" for s in c) for c in info.observe_controllers()))
    for bottone, cerca in (("Testo GPL", "GNU GENERAL PUBLIC LICENSE"), ("Testo CC", "ShareAlike")):
        clic(bottone, dove=info)
        contenuto = w.finestra_testo.get_content().get_last_child().get_child().get_buffer().props.text
        prova(f"{bottone} senza rete", cerca.lower() in contenuto.lower() and len(contenuto) > 5000, contenuto[:100])
        w.finestra_testo.close()
    info.close()
    clic("Scansiona")
    pagina("computer")

    # istantanea: torna a prima dell'ultima modifica
    w.vai_impostazioni()
    clic("Scegli…")
    scatta("24-istantanee", w.dialogo)
    prima_di_scale = w.istantanee.elenco()[0]
    prova("ultime 3 istantanee", len(w.istantanee.elenco()) == 3)
    rispondi("si")
    attendi(lambda: "ubuscale" in dp.stato() and not w.operazione and w.pagina == "mie", 60)
    prova("ripristino istantanea: UbuScale torna con le impostazioni", (core.CONFIG / "ubuscale").exists())
    rispondi("no")

    # rimuovi UbuSuite: solo il dialogo (la rimozione vera è in test_sistema)
    w.vai_impostazioni()
    clic("Rimuovi…")
    scatta("25-rimuovi-ubusuite", w.dialogo)
    prova("rimuovi UbuSuite chiede conferma", "ubusuite" in dp.stato())
    rispondi("no")

    # rimozione in corso e finita: mai «Installo…», e alla fine niente «Rimozione…» né icone di app
    vero, passa = core.Aiutante, threading.Event()

    class Finto:
        def __init__(self, _voci, cb):
            self.cb = cb

        def esegui(self):
            self.cb("fase", "installa")
            self.cb("installa", "ubuscale 50")
            passa.wait(30)
            return ""

        def ferma(self):
            pass

    core.Aiutante = Finto
    w.rimuovi_suite()
    w.interruttore.set_active(True)
    rispondi("si")
    attendi(lambda: "Rimozione…" in testi())
    gira(0.5)
    prova("in rimozione non dice «Installo…»", "Installo…" not in testi(), testi())
    passa.set()
    attendi(lambda: w.pagina == "rimossa" and not w.operazione)
    gira(0.6)
    scatta("26-rimossa")
    prova("fine rimozione: solo «UbuSuite è stata rimossa»", "Rimozione…" not in testi() and "UbuSuite è stata rimossa" in testi(), testi())
    prova("fine rimozione: niente gufo dai file tolti", not [x for x in tutti(w) if x.has_css_class("gufo") and x.get_visible()])
    core.Aiutante = vero

    errori_schermate()
    chiaro_e_stretta()


def errori_schermate():
    global w
    vera = core.os_release
    core.os_release = lambda *a: {"ID": "ubuntu", "NAME": "Ubuntu", "VERSION_ID": "22.04"}
    w.scansiona()
    pagina("errore-ubuntu")
    scatta("15-errore-ubuntu")
    prova("Ubuntu 22.04: errore", "Serve Ubuntu 24.04 o 26.04." in testi())
    core.os_release = lambda *a: {"ID": "ubuos", "NAME": "UbuOS"}
    w.avvia()
    prova("su UbuOS avvisa", w.pagina == "errore-ubuos")
    scatta("26-errore-ubuos")
    core.os_release = vera

    spazio = core.spazio
    core.spazio = lambda: (440 * 10**6, 500 * 10**9)
    w.leggi_catalogo(lambda: w.prepara_riepilogo(["engine"]))
    pagina("errore-spazio")
    scatta("16-errore-spazio")
    prova("spazio: quanto manca", "Mancano" in testi() and tasti("Apri"))
    clic("Ricontrolla")
    pagina("errore-spazio")
    core.spazio = spazio
    clic("Ricontrolla")
    pagina("riepilogo")
    prova("spazio liberato: avanti", True)

    sposta = T / "repo/dists"
    sposta.rename(T / "via")
    w.pref["scelta"] = ["engine", "beam"]
    w.cerca_app()
    pagina("errore-rete")
    scatta("17-errore-rete")
    clic("Impostazioni di rete")
    (T / "via").rename(sposta)
    Gio.NetworkMonitor.get_default().emit("network-changed", True)
    pagina("scelta")
    prova("rete tornata: riparte da sola con la scelta salva", w.scelte == {"engine", "beam"}, w.scelte)

    h2, p2 = dp.chiave(T / "altra")
    dp.configura(f"file://{T}/repo", p2)
    w.cerca_app()
    pagina("errore-firma")
    scatta("27-errore-firma")
    prova("chiave sbagliata: schermata firma", "La firma non torna." in testi())
    dp.configura(f"file://{T}/repo", None)
    clic("Riprova")
    pagina("errore-configurazione")
    scatta("28-errore-configurazione")
    prova("senza chiave: non si installa", "Senza chiave non installo niente." in testi())
    clic("Le mie app")
    pagina("mie")
    prova("senza chiave «Le mie app» resta usabile e tiene Ripara (il deposito c'è)", not w.senza_deposito())
    # installatore unico: nessun deposito (URI vuoto). Niente Aggiorna e Ripara, e si dice di scaricare l'installatore
    dp.configura("", None)
    scarica = "Per installare o aggiornare le app scarica il nuovo installatore UbuSuite e avvialo."
    prima = dict(w.presenti)
    w.presenti = {a.principale: "1.0" for a in core.TUTTE}
    w.computer()
    gira(0.3)
    prova("senza deposito, app presenti: niente «Scegli le app» (vicolo cieco), c'è «Le mie app»",
          bool(tasti("Le mie app")) and not tasti("Scegli le app"), testi())
    prova("il computer: «E altre» conta le app, senza i Terminali", f"E altre {len(core.APPS) - 3}" in testi(), testi())
    w.presenti = prima
    w.selezionata = next(a.id for a in core.APPS if a.principale in core.installati())
    w.vai_mie()
    pagina("mie")
    prova("senza deposito: barra con Apri e Rimuovi, senza Aggiorna e Ripara",
          tasti("Apri") and tasti("Rimuovi") and not tasti("Aggiorna") and not tasti("Ripara"), testi())
    prova("senza deposito: «Le mie app» dice di scaricare l'installatore", scarica in testi())
    w.vai_aggiornamenti()
    pagina("aggiornamenti")
    scatta("28b-senza-deposito-aggiornamenti")
    prova("senza deposito: Aggiornamenti spiega, senza errore", "Gli aggiornamenti arrivano con l’installatore." in testi() and scarica in testi()
          and not tasti("Aggiorna"))
    w.cerca_app()
    pagina("errore-configurazione")
    scatta("28c-senza-deposito-installa")
    prova("senza deposito: installare chiede l'installatore, non «deposito non configurato»",
          "Serve il nuovo installatore." in testi() and "Il deposito Ubu non è configurato." not in testi())
    clic("Le mie app")
    pagina("mie")
    dp.configura(f"file://{T}/repo", pub, host_mac="")
    w.cerca_app()
    pagina("scelta")
    w.prepara_riepilogo(["beam"])
    pagina("riepilogo")
    prova("HOST_MAC vuoto: nessun collegamento", not tasti("UbuBeam Host…"))
    dp.configura(f"file://{T}/repo", pub, host_mac="https://x.invalid/host")

    # fallimento con ripristino
    app("engine", "1.8.0", postinst="exit 1")
    dp.indicizza(T / "repo", home)
    prima = dp.stato()
    w.cerca_app()
    pagina("scelta")
    w.prepara_riepilogo(["engine"])
    pagina("riepilogo")
    clic("Installa")
    pagina("errore-ripristinato", 90)
    scatta("18-errore-ripristino")
    prova("fallita e rimessa com'era", dp.stato() == prima and "Ho rimesso tutto com’era." in testi())
    clic("Apri")
    w.finestra_registro.close()
    clic("Riprova")
    pagina("errore-ripristinato", 90)
    prova("Riprova rilancia", dp.stato() == prima)
    for codice, nome in (("ripristino-fallito", "29-errore-ripristino-fallito"), ("occupato", "30-errore-occupato"), ("gnome", "31-errore-gnome")):
        w.errore(codice, causa="pacchetto")
        prova(f"schermata {codice}", w.pagina == "errore-" + codice)
        scatta(nome)

    # interrompi durante lo scaricamento
    finto = T / "lento"
    finto.write_text("#!/bin/sh\necho '@fase scarica'\nread x\n[ \"$x\" = stop ] && echo '@errore annullato' && exit 1\n")
    finto.chmod(0o755)
    vero = os.environ["UBUSUITE_HELPER"]
    os.environ["UBUSUITE_HELPER"] = str(finto)
    w.opera(["ubuengine", "ubuengine-core"], ["engine"], "installa", annulla=w.vai_mie)
    attendi(lambda: "Scarico…" in testi())
    prova("non si chiude a metà", w._chiusura() is True)
    rispondi("no")
    clic("Interrompi e ripristina")
    pagina("mie")
    prova("Interrompi: niente cambiato", w.dialogo.get_heading() == "Non ho cambiato niente.")
    rispondi("no")
    os.environ["UBUSUITE_HELPER"] = vero

    # compatibilità parziale
    app("themes", "9.0", postinst="true")
    dp.pacchetto(POOL, "ubudock-core", "9.0", "gnome-shell (<< 40)")
    dp.indicizza(T / "repo", home)
    subprocess.run("dpkg -r ubuthemes ubudock-core ubuwidgets-core", shell=True, capture_output=True)
    w.cerca_app()
    pagina("scelta")
    prova("GNOME non adatto: carte spente col motivo", "Non su GNOME" in testi() and "themes" not in w.scelte
          and "App adatte a questo computer: 8 su 9." in testi(), testi())
    scatta("05-compatibilita-parziale")
    w.close()


def chiaro_e_stretta():
    global w
    app("themes", "10.0")
    dp.indicizza(T / "repo", home)
    w = finestra("chiaro", scelta=[])
    w.apertura()
    scatta("19-chiaro-apertura")
    w.pc = {"gnome": core.gnome()}
    w.cerca_app()
    pagina("scelta")
    scatta("20-chiaro-scelta")
    w.vai_mie()
    w.selezionata = "themes" if "ubuthemes" in w.presenti else "cleaner"
    w.mie()
    scatta("21-chiaro-mie-app")
    w.close()
    w = finestra("scuro", (420, 740))
    w.pc = {"gnome": core.gnome()}
    w.cerca_app()
    pagina("scelta")
    prova("stretta riconosciuta", w.stretta and w.get_width() <= 460, w.get_width())
    scatta("22-stretta-scelta")
    w.vai_mie()
    gira(0.5)
    scatta("22-stretta-mie")
    prova("stretta: azioni dietro ⋯", any(isinstance(x, Gtk.MenuButton) and (x.get_tooltip_text() or "").startswith("Altre azioni") for x in tutti(radice())))
    altro = next(x for x in tutti(radice()) if isinstance(x, Gtk.MenuButton))
    prova("menu ⋯: Apri, Ripara, Rimuovi", [x.get_label() for x in tutti(altro.get_popover()) if isinstance(x, Gtk.Button)] == ["Apri", "Ripara", "Rimuovi"])
    for nome, f in (("22-stretta-apertura", w.apertura), ("22-stretta-impostazioni", w.vai_impostazioni)):
        f()
        scatta(nome)
        prova(f"{nome}: non si allarga", w.get_width() <= 460, w.get_width())
    w.close()


w = None
try:
    flusso()
except Exception:
    traceback.print_exc()
    errori.append(1)
    print(core.LOG.read_text()[-4000:] if core.LOG.exists() else "registro vuoto")
    if w:
        scatta("zz-errore")
finally:
    broadway.terminate()
print(f"{sum(fatti)}/{len(fatti)} riuscite")
sys.exit(0 if fatti and all(fatti) and not errori else 1)
