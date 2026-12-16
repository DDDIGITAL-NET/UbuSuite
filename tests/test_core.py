#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 DDDIGITAL
"""Logica senza finestra e regole dell'aiutante. Gira ovunque, senza privilegi, con HOME temporanea."""
import os
import json
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from importlib.machinery import SourceFileLoader
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
_tmp = tempfile.mkdtemp()
os.environ.update(HOME=_tmp, XDG_CONFIG_HOME=_tmp + "/c", XDG_DATA_HOME=_tmp + "/d", XDG_STATE_HOME=_tmp + "/s",
                  XDG_CACHE_HOME=_tmp + "/k", GSETTINGS_BACKEND="memory")
sys.path.insert(0, str(RADICE))
from ubusuite import core  # noqa: E402

aiutante = SourceFileLoader("aiutante", str(RADICE / "helper/ubusuite-helper")).load_module()


class Aiutante(unittest.TestCase):
    def test_elenco_uguale_alle_app(self):
        self.assertEqual(aiutante.ELENCO, {p for a in core.TUTTE for p in a.pacchetti} | {"ubusuite"}
                         | {core.BLUR, "ubudock", "ubuwidgets"})  # le vecchie app: l'aiutante le sa ancora nominare

    def test_voci_buone(self):
        self.assertEqual(aiutante.analizza(["ubudock", "-ubuscale", "+ubuthemes", "ubucleaner=0.6.1"]),
                         [("", "ubudock", None), ("-", "ubuscale", None), ("+", "ubuthemes", None), ("", "ubucleaner", "0.6.1")])

    def test_voci_rifiutate(self):
        for voce in ("bash", "-libc6", "./x.deb", "/tmp/ubudock.deb", "ubudock;id", "ubudock ubuscale", "ubudock-", "ubudock+",
                     "-oAPT::Get::AllowUnauthenticated=true", "--allow-unauthenticated", "ubudock=1 -y", "ubudock=../x",
                     "ubudock=", "ubudock/noble", "UbuDock", "ubudock*", "-ubudock=1", "ubudock=1\n", "ubudock\n"):
            with self.assertRaises(aiutante.Errore, msg=voce):
                aiutante.analizza([voce])
        with self.assertRaises(aiutante.Errore):
            aiutante.analizza(["ubudock", "-ubudock"])
        with self.assertRaises(aiutante.Errore):
            aiutante.analizza([])

    def test_sources_e_pin(self):
        t = aiutante.testo_sources("https://esempio.invalid/apt", "stable", "", "/etc/ubusuite/chiave.asc")
        self.assertIn("Signed-By: /etc/ubusuite/chiave.asc", t)
        self.assertNotIn("Trusted", t)
        p = aiutante.testo_pins("https://esempio.invalid:8443/apt")
        self.assertIn('Package: *\nPin: origin "esempio.invalid"\nPin-Priority: -1', p)

    def test_nessuna_scorciatoia_sulle_firme(self):
        sorgente = (RADICE / "helper/ubusuite-helper").read_text()
        for vietato in ("trusted=yes", "AllowUnauthenticated=true", "AllowInsecureRepositories=true", "--force-yes", "shell=True"):
            self.assertNotIn(vietato, sorgente)

    def test_non_root_rifiutato(self):
        self.assertEqual(aiutante.main(["apply", "ubudock"]), 1)


class Logica(unittest.TestCase):
    def test_icona_a_colori_per_ogni_app(self):
        for a in core.TUTTE:
            self.assertTrue((RADICE / "data/icone" / f"{a.id}.svg").is_file(), a.id)

    def test_ostacoli(self):
        u = lambda v: {"ID": "ubuntu", "VERSION_ID": v}
        core.installati = lambda: {}
        self.assertIsNone(core.ostacolo(u("24.04"), "46", "amd64"))
        self.assertIsNone(core.ostacolo(u("26.04"), "50", "amd64"))
        for v in ("22.04", "24.10", "25.04", "25.10"):
            self.assertEqual(core.ostacolo(u(v), "46", "amd64"), "ubuntu")
        self.assertEqual(core.ostacolo({"ID": "fedora"}, "46", "amd64"), "ubuntu")
        self.assertEqual(core.ostacolo(u("24.04"), "", "amd64"), "gnome")
        self.assertEqual(core.ostacolo(u("24.04"), "46", "arm64"), "arch")
        self.assertTrue(core.su_ubuos({"ID": "ubuntu"}, {"ubuos-centro": "1"}))

    def test_configurazione(self):
        etc = Path(tempfile.mkdtemp())
        core.ETC = etc
        self.assertFalse(core.configurazione()["pronto"])
        self.assertEqual(core.configurazione()["HOST_MAC"], "")
        (etc / "deposito.conf").write_text((RADICE / "data/deposito.conf").read_text())
        (etc / "chiave.asc").write_text("x")
        self.assertFalse(core.configurazione()["pronto"], "indirizzo vuoto nel file di serie")
        for url in ("", "javascript:alert(1)", "http://x.invalid"):
            (etc / "deposito.conf").write_text(f"HOST_MAC={url}\n")
            self.assertEqual(core.configurazione()["HOST_MAC"], "")
        (etc / "deposito.conf").write_text("URI=https://x.invalid\nSUITE=stable\n")
        self.assertTrue(core.configurazione()["pronto"])
        (etc / "chiave.asc").unlink()
        self.assertFalse(core.configurazione()["pronto"], "senza chiave non si installa")

    def test_istantanee(self):
        (core.CONFIG / "ubudecker").mkdir(parents=True, exist_ok=True)
        (core.CONFIG / "ubudecker/deck.json").write_text("prima")
        core.installati = lambda: {"ubucleaner": "0.6.1", "ubusuite": "1.0.0"}
        ist = core.Istantanee()
        for _n in range(5):
            ist.crea()
        self.assertEqual(len(ist.elenco()), 4)
        ist.pota()
        self.assertEqual(len(ist.elenco()), 3)
        s = ist.elenco()[0]
        self.assertEqual(s["cartella"].stat().st_mode & 0o777, 0o700)
        self.assertEqual(ist.voci(s, {"ubucleaner": "0.6.4", "ubudock-core": "1", "ubusuite": "2", "bash": "5"}),
                         ["-ubudock-core", "ubucleaner=0.6.1"])
        (core.CONFIG / "ubudecker/deck.json").write_text("dopo")
        ist.ripristina_impostazioni(s)
        self.assertEqual((core.CONFIG / "ubudecker/deck.json").read_text(), "prima")

    def test_cancella_impostazioni_non_segue_collegamenti(self):
        fuori = Path(tempfile.mkdtemp())
        (fuori / "f").write_text("x")
        core.CONFIG.mkdir(parents=True, exist_ok=True)
        (core.CONFIG / "ubuscale").symlink_to(fuori)
        core.cancella_impostazioni("scale")
        self.assertTrue((fuori / "f").exists())
        self.assertFalse((core.CONFIG / "ubuscale").is_symlink())
        core.cancella_impostazioni("../..")

    def test_preferenze_rovinate(self):
        core.DATA.mkdir(parents=True, exist_ok=True)
        (core.DATA / "preferenze.json").write_text('{"controlla": "sì", "aspetto": "scuro"}')
        self.assertIs(core.preferenze()["controlla"], True)
        self.assertEqual(core.preferenze()["aspetto"], "scuro")
        (core.DATA / "preferenze.json").write_text("[1]")
        self.assertEqual(core.preferenze()["aspetto"], "auto")

    def test_file_guasti(self):
        u = "??5?????? c /etc/x\nmissing     /usr/share/doc/p/a\nmissing     /usr/share/locale/de/p.mo\nmissing     /usr/share/p/a.py\n"
        self.assertEqual(core.file_guasti(u), ["missing     /usr/share/p/a.py"])

    def test_store_nel_dock(self):
        (core.DATA / "store-nel-dock").unlink(missing_ok=True)  # altre prove l'hanno già segnato
        scritti, vero = [], core.corri
        def finto(cmd, **kw):
            if cmd[1] == "get":
                return 0, "['firefox.desktop', 'snap-store_snap-store.desktop', 'org.gnome.Software.desktop']"
            scritti.append(cmd[4])
            return 0, ""
        core.corri, percorso, core.SOFTWARE = finto, core.SOFTWARE, __file__
        try:
            core.store_nel_dock()
            core.store_nel_dock()  # aggiornamento: App Center rimesso dall'utente resta
        finally:
            core.corri, core.SOFTWARE = vero, percorso
        self.assertEqual(scritti, ["['firefox.desktop', 'org.gnome.Software.desktop']"])

    def test_vetro_spento_prima_di_togliere_il_blur(self):
        chiamate, vero = [], core.corri
        core.corri = lambda cmd, **kw: chiamate.append(cmd) or (0, "")
        os.environ["UBUSUITE_HELPER"] = "/bin/true"
        try:
            core.Aiutante(["-ubuthemes"], lambda *a: None).esegui()
            self.assertEqual(chiamate, [])
            core.Aiutante(["-ubuthemes", "-" + core.BLUR], lambda *a: None).esegui()
        finally:
            core.corri = vero
            del os.environ["UBUSUITE_HELPER"]
        self.assertEqual(chiamate, [["python3", "-c", core.VETRO_SPENTO]])

    def test_vetro_riacceso_se_non_si_toglie_niente(self):
        chiamate, vero = [], core.corri
        core.corri = lambda cmd, **kw: chiamate.append(cmd) or (0, "liquid\n")
        os.environ["UBUSUITE_HELPER"] = "/bin/false"
        try:
            core.Aiutante(["-" + core.BLUR], lambda *a: None).esegui()
        finally:
            core.corri = vero
            del os.environ["UBUSUITE_HELPER"]
        self.assertEqual(chiamate[-1], ["python3", "-c", core.VETRO_RIACCESO, "liquid"])
        self.assertIn("apply(sys.argv[1])", core.VETRO_RIACCESO)

    def test_ripristina_aspetto(self):
        scritti, vero = [], (core.corri, core.DATA, core.CONFIG)
        with tempfile.TemporaryDirectory() as tmp:
            core.DATA, core.CONFIG = Path(tmp, "share/ubusuite"), Path(tmp, "config")
            core.corri = lambda cmd, **kw: scritti.append(cmd[2:]) if cmd[1] == "set" else (0, "'x'")
            try:
                for nome, quando, icone in (("b", 2, "'UbuOS'"), ("a", 1, "'Yaru'")):
                    d = Path(tmp, "share/ubuthemes/backups", nome)
                    d.mkdir(parents=True)
                    (d / "profile.json").write_text(json.dumps({"created": quando, "settings": {
                        "org.gnome.desktop.interface": {"icon-theme": icone}, "org.gnome.shell": {"x": "1"}}}))
                core.ripristina_aspetto()  # niente di Ubu sul desktop: non si tocca
                self.assertEqual(scritti, [])
                css = core.CONFIG / "gtk-4.0/gtk.css"
                css.parent.mkdir(parents=True)
                css.write_text('@import url("file:///x/gtk-oceano.css"); /* ubuos-accento */\n')
                core.ripristina_aspetto()
                self.assertFalse(css.exists())
                # le scelte fatte dopo UbuThemes si ritrovano: copia di com'era prima di rimettere il backup
                copia, = core.DATA.glob("aspetto-prima-di-rimozione-*")
                self.assertIn("ubuos-accento", (copia / "gtk.css").read_text())
                self.assertEqual(json.loads((copia / "impostazioni.json").read_text()),
                                 {"org.gnome.desktop.interface": {"icon-theme": "'x'"}})
            finally:
                core.corri, core.DATA, core.CONFIG = vero
        self.assertEqual(scritti, [["org.gnome.desktop.interface", "icon-theme", "'Yaru'"]])

    def test_dopo_rimozione(self):
        dock, ding, ubuntu = core.ESTENSIONI["dock"], "ding@rastersoft.com", "ubuntu-dock@ubuntu.com"
        liste, comandi, veri = {}, [], (core.corri, core.time.sleep)

        def finto(cmd, **kw):
            comandi.append(cmd)
            if cmd[:2] == ["gsettings", "get"]:
                return 0, str(liste[cmd[3]])
            if cmd[:2] == ["gsettings", "set"]:
                liste[cmd[3]] = [x.strip(" '") for x in cmd[4].strip("[]").split(",") if x]
            return 0, ""

        def parti(accese, spente):
            liste.update({"enabled-extensions": accese, "disabled-extensions": spente, "favorite-apps": []})
            comandi.clear()

        core.corri, core.time.sleep = finto, lambda s: None
        try:
            # UbuDock era il dock in uso: tolto lui torna quello di Ubuntu, anche se il suo prerm l'ha già spento
            for accese in ([dock, ding], [ding]):
                parti(accese, [ubuntu, "altra"])
                core.dopo_rimozione(["themes"], True)
                self.assertEqual(liste, {"enabled-extensions": [ding], "disabled-extensions": ["altra"], "favorite-apps": []})
            # non era in uso («Nessun dock»), o c'è Dash to Dock: il dock di Ubuntu resta com'è
            for accese, era in (([ding], False), ([dock, "dash-to-dock@micxgx.gmail.com"], True)):
                parti(accese, [ubuntu])
                core.dopo_rimozione(["themes"], era)
                self.assertIn(ubuntu, liste["disabled-extensions"])
            copia = core.DATA.parent / "gnome-shell/extensions" / core.ESTENSIONI["widgets"]
            copia.mkdir(parents=True)
            parti([core.ESTENSIONI["widgets"]], [])
            core.dopo_rimozione([])
            self.assertTrue(copia.exists(), "niente di rimosso, niente toccato")
            core.dopo_rimozione(["themes", "decker"])
            self.assertFalse(copia.exists())
            self.assertEqual(liste["enabled-extensions"], [])
            self.assertIn(["systemctl", "--user", "disable", "--now", "ubudecker.service"], comandi)
            core.dopo_rimozione(["remote"])
            self.assertIn(["systemctl", "--user", "disable", "--now", "uburemote.service"], comandi)
            # rimozione (col «spento» dei prerm) e reinstallazione: dock e widget tornano accesi
            widgets = core.ESTENSIONI["widgets"]
            parti([], [dock, widgets])
            core.dopo_rimozione(["themes"], True)
            self.assertEqual(liste["disabled-extensions"], [])
            core.dopo_installazione(["themes"])
            self.assertIn(dock, liste["enabled-extensions"])
            self.assertTrue(any(c[0] == "python3" for c in comandi), comandi)
            # spenti dall'utente prima di rimuovere: restano spenti
            parti([], [dock, widgets])
            core.dopo_rimozione(["themes"], False, [dock, widgets])
            core.dopo_installazione(["themes"])
            self.assertEqual(liste, {"enabled-extensions": [], "disabled-extensions": [dock, widgets], "favorite-apps": []})
            # widget spenti dall'utente: installando UbuThemes restano spenti
            parti([], [core.ESTENSIONI["widgets"]])
            core.dopo_installazione(["themes"])
            self.assertFalse(any(c[0] == "python3" for c in comandi), comandi)
            self.assertEqual(liste["enabled-extensions"], [dock])
            # UbuDock spento dall'utente o Dash to Dock in uso: l'installazione non lo accende
            for accese, spente in [([], [dock])] + [([u], []) for u in core.ALTRI_DOCK]:
                parti(accese, spente)
                core.accendi_dock()
                self.assertNotIn(dock, liste["enabled-extensions"])
            # un dock di terzi installato ma spento non blocca UbuDock
            parti(list(core.ALTRI_DOCK), list(core.ALTRI_DOCK))
            core.accendi_dock()
            self.assertIn(dock, liste["enabled-extensions"])
            parti([], [])
            core.dopo_installazione(["themes"])
            self.assertTrue(any(c[0] == "python3" for c in comandi), comandi)
        finally:
            core.corri, core.time.sleep = veri

    def test_togli_preferiti(self):
        nostra, resta, altra = "io.github.ubuthemes.UbuScale.desktop", "io.github.ubuthemes.UbuSuite.desktop", "x.desktop"
        prima = [altra, nostra, resta, "net.dddigital.UbuRemote.desktop"]
        comandi, veri = [], (core.corri, core.APPLICAZIONI)
        core.corri = lambda cmd, **kw: (comandi.append(cmd), (0, str(prima)))[1]
        try:
            with tempfile.TemporaryDirectory() as d:
                core.APPLICAZIONI = Path(d)
                (Path(d) / resta).touch()
                core.togli_preferiti()
        finally:
            core.corri, core.APPLICAZIONI = veri
        self.assertEqual(comandi[-1][-1], str([altra, resta]))

    def test_nove_app(self):
        self.assertEqual(len(core.APPS), 9)
        self.assertEqual(core.PER_ID["themes"].pacchetti, ("ubuthemes", "ubudock-core", "ubuwidgets-core"))
        self.assertIn(core.BLUR, core.da_togliere(core.PER_ID["themes"], {}))
        for sistema in ("ubu-desktop", "ubuos-centro"):
            self.assertNotIn(core.BLUR, core.da_togliere(core.PER_ID["themes"], {sistema: "1"}))
        self.assertEqual(core.da_togliere(core.PER_ID["remote"], {}), ("uburemote",))
        r = core.PER_ID["remote"]
        self.assertEqual(r.pacchetti, ("uburemote",))
        self.assertIn("remote", core.NON_PRESCELTE)
        self.assertEqual(core.desktop_id("remote"), "net.dddigital.UbuRemote")
        self.assertTrue(r.avviso and r.nota)
        from importlib.machinery import SourceFileLoader
        elenco = SourceFileLoader("h", str(Path(__file__).resolve().parent.parent / "helper/ubusuite-helper")).load_module().ELENCO
        for a in core.APPS:
            for p in a.pacchetti:
                self.assertIn(p, elenco)

    def test_codici_aiutante(self):
        finto = Path(tempfile.mkdtemp()) / "h"
        for corpo, atteso in (("exit 126", "password"), ("echo '@fine'", ""), ("echo '@errore rete x'; exit 1", "rete"),
                              ("echo ciao; exit 1", "interno")):
            finto.write_text("#!/bin/sh\n" + corpo + "\n")
            finto.chmod(0o755)
            os.environ["UBUSUITE_HELPER"] = str(finto)
            self.assertEqual(core.Aiutante(["ubudock"], lambda *a: None).esegui(), atteso, corpo)
        del os.environ["UBUSUITE_HELPER"]
        self.assertEqual(core.comando_aiutante(), ["pkexec", "/usr/libexec/ubusuite/ubusuite-helper"])

    def test_deposito_timer_e_finestra_insieme(self):
        """Il timer e la finestra usano la stessa cartella: un aggiornamento per volta, collegamenti mai tolti."""
        conf = {"pronto": True, "URI": "file:///x", "SUITE": "./", "chiave": "/k"}
        veri, dentro, sovrapposti = (core.configurazione, core.corri), [0], []

        def lento(*_a, **_k):
            sovrapposti.append(dentro[0])
            dentro[0] += 1
            time.sleep(0.2)
            dentro[0] -= 1
            return 0, ""

        core.configurazione, core.corri = lambda: conf, lento
        try:
            fili = [threading.Thread(target=core.Deposito().aggiorna) for _i in range(2)]
            [f.start() for f in fili]
            [f.join() for f in fili]
            self.assertEqual(sovrapposti, [0, 0])
            r = core.Deposito().radice / "sources"
            (r.parent / "lists/vecchio").symlink_to("/dev/null")
            prima = (r / "ubusuite.sources").stat().st_ino
            with mock.patch.object(Path, "unlink", autospec=True, side_effect=Path.unlink) as tolti:
                core.Deposito()._prepara()
            # chi sta leggendo non vede sparire niente di buono: si toglie solo il collegamento non più valido
            self.assertEqual([c.args[0].name for c in tolti.call_args_list], ["vecchio"])
            self.assertNotEqual((r / "ubusuite.sources").stat().st_ino, prima)  # scambiato intero, non riscritto
        finally:
            core.configurazione, core.corri = veri


if __name__ == "__main__":
    unittest.main()
