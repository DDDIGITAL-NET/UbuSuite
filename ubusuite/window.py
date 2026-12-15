# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 DDDIGITAL
"""La finestra: una schermata alla volta, nell'ordine dei mockup."""
import math
import shutil
import subprocess
import threading
import time

from . import VERSION, core
from .core import APPS, N_, PER_ID, TERMINALI, TUTTE, _, peso
from .stile import (ATTIVO, DATA, Adw, Gdk, Gio, GLib, Gtk, box, corto, gufo, icona, installa, molla, riga, scheda, segno, tasto, tessera_segno, testo)

SCHEDE = ("mie", "aggiornamenti", "impostazioni")
ASPETTI = ("auto", "chiaro", "scuro")


def chiudi_con_esc(finestra):
    """Adw.Window non si chiude con Esc: serve la scorciatoia."""
    c = Gtk.ShortcutController()
    c.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("Escape"), Gtk.NamedAction.new("window.close")))
    finestra.add_controller(c)


class Finestra(Adw.ApplicationWindow):
    def __init__(self, app, arch=None):
        super().__init__(application=app, title="UbuSuite", default_width=960, default_height=680)
        self.set_size_request(360, 500)
        installa(self)
        self.pref = core.preferenze()
        self.dep = core.Deposito()
        self.istantanee = core.Istantanee()
        self.arch = arch or core.corri(["dpkg", "--print-architecture"])[1].strip()
        self.pc, self.catalogo, self.presenti = {}, {}, {}
        self.scelte, self.selezionata = set(), None
        self.operazione = None
        self.stretta = False
        self.pagina, self.ridisegna = "", None
        self._rete = None
        self._aspetto()

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220,
                               vexpand=True, hhomogeneous=False, vhomogeneous=False)
        self.set_content(box(self._testata(), self.stack,
                             box(gufo(16), testo("Wise by Design.", "firma", wrap=False), spazio=7, halign=Gtk.Align.CENTER,
                                 margin_top=6, margin_bottom=8), v=True))
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640px"))
        bp.connect("apply", lambda *_a: self._misura(True))
        bp.connect("unapply", lambda *_a: self._misura(False))
        self.add_breakpoint(bp)
        self.connect("close-request", self._chiusura)

    # ---- cornice

    def _testata(self):
        dots = box(spazio=10, halign=Gtk.Align.START, valign=Gtk.Align.CENTER)
        for segno_, nome, cb in (("✕", _("Chiudi"), self.close), ("–", _("Riduci"), self.minimize),
                                 ("□", _("Ingrandisci"), lambda: self.unmaximize() if self.is_maximized() else self.maximize())):
            b = tasto(segno_, cb=cb, tooltip_text=nome)
            b.set_css_classes(["tondo"])
            b.update_property([Gtk.AccessibleProperty.LABEL], [nome])
            dots.append(b)
        menu = Gio.Menu()
        menu.append(_("Le mie app"), "win.mie")
        menu.append(_("Rifai la scansione"), "win.scansione")
        menu.append(_("Informazioni e licenza"), "win.info")
        for nome, cb in (("mie", self.vai_mie), ("scansione", self.scansiona), ("info", self.informazioni)):
            a = Gio.SimpleAction.new(nome, None)
            a.connect("activate", lambda _a, _p, f=cb: None if self.operazione else f())
            self.add_action(a)
        m = Gtk.MenuButton(menu_model=menu, icon_name="open-menu-symbolic", css_classes=["quad"], halign=Gtk.Align.END,
                           valign=Gtk.Align.CENTER, tooltip_text=_("Menu"))
        marca = box(gufo(24), testo("UbuSuite", "marca", wrap=False), spazio=10, halign=Gtk.Align.CENTER)
        centro = Gtk.CenterBox(start_widget=dots, center_widget=marca, end_widget=m, margin_top=12, margin_start=14,
                               margin_end=14, margin_bottom=4)
        return Gtk.WindowHandle(child=centro)

    def informazioni(self):
        """Autore e licenze; i testi completi sono nel pacchetto, si leggono senza rete."""
        w = Adw.Window(transient_for=self, modal=True, title=_("Informazioni e licenza"), default_width=620, default_height=680)
        chiudi_con_esc(w)
        w.set_size_request(340, 400)
        titolo = box(gufo(56), testo("UbuSuite", "m", wrap=False), testo(f"{VERSION} · Wise by Design.", "s", wrap=False),
                     testo("© 2026 DDDIGITAL", "t", wrap=False), v=True, spazio=4, halign=Gtk.Align.CENTER)
        gpl = scheda(
            riga("priv", _("Programma: GPL-3.0-or-later"), _("Software libero, senza alcuna garanzia"),
                 tasto(_("Testo GPL"), cb=lambda: self.leggi_file("LICENSE", "GPL-3.0"))),
            riga("griglia", _("Grafica: CC BY-SA 4.0"), _("Icone e disegni"),
                 tasto(_("Testo CC"), cb=lambda: self.leggi_file("LICENSE.CC-BY-SA-4.0", "CC BY-SA 4.0"))),
            riga("pc", "dddigital.net", _("Il sito di DDDIGITAL"),
                 tasto(_("Visita"), "pri", cb=lambda: Gtk.show_uri(w, "https://dddigital.net", 0))),
            riga("file", "github.com/DDDIGITAL-NET", _("Codice e novità"),
                 tasto(_("Apri GitHub"), cb=lambda: Gtk.show_uri(w, "https://github.com/DDDIGITAL-NET", 0))),
            riga("file", "info@dddigital.net", _("Contatto"),
                 tasto(_("Scrivi"), cb=lambda: Gtk.show_uri(w, "mailto:info@dddigital.net", 0))), margin_top=16)
        comune = "GPL-3.0-or-later"
        licenze = [(a.id, _(a.nome), {"decker": "AGPL-3.0-or-later",
                                      "beam": _("GPL-3.0-or-later, con librerie di terzi a licenza libera"),
                                      "themes": _("GPL-3.0-or-later; estensione GPL-3.0, da un progetto di terzi")}.get(a.id, comune))
                   for a in APPS]
        self.licenze_app = {i: v for i, _n, v in licenze}
        corpo = box(titolo, gpl, testo(_("Licenze delle app Ubu"), "sotto", margin_top=18),
                    scheda(*[riga(*r) for r in licenze], margin_top=8),
                    testo(_("Progetto indipendente, non affiliato né approvato da Canonical, Apple o Anthropic. Tutti i marchi appartengono ai rispettivi proprietari."), "sotto", margin_top=14), v=True, margin_top=4, margin_bottom=20,
                    margin_start=16, margin_end=16)
        w.set_content(box(Adw.HeaderBar(decoration_layout="close:"),
                          Gtk.ScrolledWindow(child=corpo, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER), v=True))
        self._vesti(w)
        w.present()
        self.finestra_info = w

    def _vesti(self, w):
        for c in self.get_css_classes():
            if c in ("su", "scuro", "chiaro", "contrasto"):
                w.add_css_class(c)

    def leggi_file(self, nome, titolo):
        try:
            contenuto = (DATA.parent / nome).read_text(encoding="utf-8")
        except OSError:
            contenuto = _("Testo non trovato. È anche in /usr/share/common-licenses/GPL-3.")
        self.finestra_testo = self._finestra_testo(titolo, contenuto)

    def _finestra_testo(self, titolo, contenuto):
        vista = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=12, right_margin=12)
        vista.get_buffer().set_text(contenuto)
        w = Adw.Window(transient_for=self, modal=True, title=titolo, default_width=720, default_height=560)
        chiudi_con_esc(w)
        w.set_content(box(Adw.HeaderBar(decoration_layout="close:"), Gtk.ScrolledWindow(child=vista, vexpand=True), v=True))
        w.present()
        return w

    def _aspetto(self):
        Adw.StyleManager.get_default().set_color_scheme(
            {"chiaro": Adw.ColorScheme.FORCE_LIGHT, "scuro": Adw.ColorScheme.FORCE_DARK}.get(
                self.pref["aspetto"], Adw.ColorScheme.DEFAULT))

    def _misura(self, stretta):
        self.stretta = stretta
        (self.add_css_class if stretta else self.remove_css_class)("stretta")
        if self.ridisegna and not self.operazione:
            self.ridisegna()

    def _chiusura(self, *_a):
        if self.operazione:  # mai lasciare dpkg senza chi lo segue
            self._avviso(_("Un momento"), _("Sto ancora lavorando: potrai chiudere appena finito."))
            return True
        return False

    def mostra(self, nome, corpo, barra=None, tab=None, ridisegna=None):
        pagina = box(v=True)
        if tab is not None:
            t = box(spazio=6, halign=Gtk.Align.CENTER, margin_top=6)
            for i, et in enumerate((_("Le mie app"), _("Aggiorna") if self.stretta else _("Aggiornamenti"),
                                    _("Altro") if self.stretta else _("Impostazioni"))):
                b = Gtk.ToggleButton(label=et, active=i == tab, css_classes=["scheda-tab"])
                b.connect("clicked", lambda _b, i=i: (self.vai_mie, self.vai_aggiornamenti, self.vai_impostazioni)[i]())
                t.append(b)
            pagina.append(t)
        clamp = Adw.Clamp(child=corpo, maximum_size=760, tightening_threshold=760, margin_start=16, margin_end=16,
                          margin_top=6, margin_bottom=14)
        pagina.append(Gtk.ScrolledWindow(child=clamp, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        if barra:
            pagina.append(Adw.Clamp(child=barra, maximum_size=760, tightening_threshold=760, margin_start=16, margin_end=16))
        vecchia = self.stack.get_visible_child()
        stessa = nome == self.pagina
        self.pagina, self.ridisegna = nome, ridisegna
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE if stessa else Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_child(pagina)
        self.stack.set_visible_child(pagina)
        if vecchia:
            GLib.timeout_add(300, lambda: vecchia.get_parent() is self.stack and self.stack.remove(vecchia) and False)

    def sfondo(self, lavoro, fine):
        """lavoro() in un thread, fine(risultato) nella finestra."""
        def corri():
            try:
                esito = lavoro()
            except core.ErroreDeposito as e:
                esito = e
            except Exception as e:  # una schermata d'errore, mai una finestra ferma
                core.registra(f"errore interno: {e!r}")
                esito = core.ErroreDeposito("interno", repr(e))
            GLib.idle_add(lambda: fine(esito) and False)
        threading.Thread(target=corri, daemon=True).start()

    def _avviso(self, titolo, corpo, extra=None, azione=None, stile=Adw.ResponseAppearance.SUGGESTED, cb=None):
        d = Adw.MessageDialog(transient_for=self, heading=titolo, body=corpo, extra_child=extra)
        # stesso vestito della finestra (fondo viola, carattere, chiaro o scuro) al posto del grigio di libadwaita
        for classe in ("su", "scuro", "chiaro", "contrasto"):
            if self.has_css_class(classe):
                d.add_css_class(classe)
        d.add_response("no", _("Annulla") if azione else _("Chiudi"))
        if azione:
            d.add_response("si", azione)
            d.set_response_appearance("si", stile)
            d.connect("response", lambda _d, r: r == "si" and cb())
        d.set_close_response("no")
        d.present()
        self.dialogo = d
        return d

    # ---- avvio

    def avvia(self):
        presenti = core.installati()
        release = core.os_release()
        if core.su_ubuos(release, presenti):
            return self.errore("ubuos")
        if self.pref["avviato"] and any(a.principale in presenti for a in TUTTE):
            return self.scansiona(poi=self.vai_mie)
        self.apertura()

    def _sistema(self, centro, accese, size=76, scala=1.0):
        w, h = (360, 300) if self.stretta else (760, int(400 * scala))
        rx, ry = (140, 116) if self.stretta else (262, 166 * scala)
        size = 52 if self.stretta else size
        f = Gtk.Fixed(width_request=w, height_request=h, halign=Gtk.Align.CENTER)
        for d in (360, 236):
            d = int(d * (h / 400))
            f.put(Gtk.Box(css_classes=["anello"], width_request=d, height_request=d), (w - d) / 2, (h - d) / 2)
        icone = []
        tutte = TUTTE   # nel cerchio anche la decima, Terminale a Colori
        for i, a in enumerate(tutte):
            ang = math.radians((i + .5) * 360 / len(tutte) - 90)
            ic = icona(a.id, size, spenta=i >= accese)
            f.put(ic, w / 2 + rx * math.cos(ang) - size / 2, h / 2 + ry * math.sin(ang) - size / 2)
            icone.append(ic)
        c = box(centro, classi=["cuore"], halign=Gtk.Align.CENTER)
        centro.set_hexpand(True)
        centro.set_halign(Gtk.Align.CENTER)
        d = 100 if self.stretta else 132
        centro.set_size_request(d, d)
        f.put(c, (w - d) / 2, (h - d) / 2)
        return f, icone

    def apertura(self):
        orbita, _i = self._sistema(gufo(76), len(TUTTE))
        self.mostra("apertura", box(
            orbita, testo(_("Dieci app. Un solo gesto."), "g"),
            testo(_("Prima guardo il tuo computer. Non cambio niente finché non lo dici tu."), "sotto", margin_top=8),
            tasto(_("Inizia"), "pri", "grande", cb=self.scansiona, halign=Gtk.Align.CENTER, margin_top=24), v=True),
            ridisegna=self.apertura)

    # ---- scansione

    def _fatto(self, ico, chiave, valore):
        i = tessera_segno(ico)
        v = corto(valore or "…", "t")
        if self.stretta:  # nella colonna stretta «Ubuntu 24.04» e «100 GB di 500 GB» andavano troncati
            v.set_ellipsize(0)
            v.set_wrap(True)
            v.set_max_width_chars(14)
        c = box(i, box(corto(chiave, "s"), v, v=True, valign=Gtk.Align.CENTER), spazio=14,
                classi=["vetro", "fatto"] + ([] if valore else ["attesa"]), hexpand=True)
        return c, v

    def _griglia(self, figli, colonne, spazio=12, **p):
        g = Gtk.Grid(column_spacing=spazio, row_spacing=spazio, column_homogeneous=True, **p)
        for i, f in enumerate(figli):
            g.attach(f, i % colonne, i // colonne, 1, 1)
        return g

    def _voci_pc(self):
        libero, totale = self.pc.get("spazio") or (0, 0)
        v = self.pc.get
        return [("pc", _("Sistema"), v("sistema")), ("griglia", _("Desktop"), v("desktop")),
                ("disco", _("Spazio libero"), _("{libero} di {totale}").format(libero=peso(libero), totale=peso(totale)) if totale else None),
                ("ram", _("Memoria"), v("memoria")), ("chip", _("Grafica"), v("grafica")), ("est", _("Estensioni"), v("est"))]

    def scansiona(self, poi=None):
        self.pc = {}
        centro = testo("0/6", wrap=False)
        orbita, icone = self._sistema(centro, 0, 64, 0.78)
        fatti = [self._fatto(i, k, None) for i, k, _v in self._voci_pc()]
        self.mostra("scansione", box(orbita, testo(_("Sto guardando il tuo computer…"), "m", margin_top=8),
                                     self._griglia([f for f, _v in fatti], 2 if self.stretta else 3, margin_top=18), v=True))

        def passi():
            rel = core.os_release()
            yield "sistema", f"{rel.get('NAME', 'Linux')} {rel.get('VERSION_ID', '')}"
            g = core.gnome()
            self.pc["gnome"] = g
            yield "desktop", f"GNOME {g}" if g else _("Non GNOME")
            yield "spazio", core.spazio()
            yield "memoria", core.memoria()
            yield "grafica", core.grafica()
            n = core.estensioni()
            yield "est", _("{n} attive").format(n=n)

        def lavoro():
            for i, (chiave, valore) in enumerate(passi()):
                GLib.idle_add(segna, i, chiave, valore)
            return core.installati(), core.os_release()

        def segna(i, chiave, valore):
            self.pc[chiave] = valore
            fatti[i][1].set_label(self._voci_pc()[i][2])
            fatti[i][0].remove_css_class("attesa")
            centro.set_label(f"{i + 1}/6")
            for j in range(len(icone)):
                if j < round((i + 1) * len(TUTTE) / 6) and icone[j].has_css_class("spenta"):
                    icone[j].remove_css_class("spenta")
                    molla(icone[j], .35, 1)

        def fine(esito):
            if isinstance(esito, Exception):
                return self.errore("interno")
            self.presenti, release = esito
            ostacolo = core.ostacolo(release, self.pc.get("gnome"), self.arch)
            if ostacolo:
                return self.errore(ostacolo)
            (poi or self.computer)()

        self.sfondo(lavoro, fine)

    def computer(self):
        miei = [a for a in TUTTE if a.principale in self.presenti]
        righe = [riga(a.id, _("{app} {v} è già installata").format(app=_(a.nome), v=self.presenti[a.principale]),
                      _("Le tue scelte restano"), testo(_("Presente"), "s", wrap=False)) for a in miei[:3]]
        app = [a for a in miei if a is not TERMINALI]  # non è un'app: si dice a parte
        if len(app) > 3:
            righe.append(riga("griglia", _("E altre {n}").format(n=len(app) - 3), _("Le trovi in «Le mie app»")))
        rete = Gio.NetworkMonitor.get_default().get_network_available()
        righe.append(riga("rete", _("Rete collegata") if rete else _("Rete assente"), _("Serve per scaricare le app"),
                          testo(_("A posto") if rete else _("Da collegare"), "s", wrap=False)))
        frase = (_("Va tutto bene. App Ubu già presenti: {n}.").format(n=len(app)) if app else
                 _("Ubuntu e GNOME vanno bene per le app Ubu."))
        if TERMINALI in miei:
            frase += " " + _("Funzione in più già presente: Terminale a Colori.")
        corpo = box(testo(_("Il tuo computer è pronto."), "m", margin_top=18),
                    testo(frase, "sotto", margin_top=6),
                    self._griglia([self._fatto(i, k, v)[0] for i, k, v in self._voci_pc()], 2 if self.stretta else 3, margin_top=18),
                    scheda(*righe, margin_top=12),
                    box(tasto(_("Rifai la scansione"), "grande", cb=self.scansiona),
                        # senza deposito non c'è niente da scegliere: con le app già presenti si va lì
                        (tasto(_("Le mie app"), "pri", "grande", cb=self.vai_mie) if app and self.senza_deposito()
                         else tasto(_("Scegli le app"), "pri", "grande", cb=self.cerca_app)),
                        spazio=12, halign=Gtk.Align.CENTER, margin_top=26, v=self.stretta), v=True)
        self.mostra("computer", corpo, ridisegna=self.computer)

    # ---- scelta

    def leggi_catalogo(self, poi):
        """Indice firmato aggiornato, poi poi(). Senza chiave o senza rete: schermata d'errore."""
        def lavoro():
            self.dep.aggiorna()
            return self.dep.catalogo(self.pc.get("gnome") or core.gnome()), core.installati()

        def fine(esito):
            if isinstance(esito, core.ErroreDeposito):
                return self.errore(esito.codice, riprova=lambda: self.leggi_catalogo(poi))
            self.catalogo, self.presenti = esito
            poi()

        self.sfondo(lavoro, fine)

    def cerca_app(self):
        self._attesa(_("Leggo il deposito Ubu…"))
        self.leggi_catalogo(self.prima_scelta)

    def _attesa(self, t):
        s = Gtk.Spinner(spinning=True, width_request=48, height_request=48, halign=Gtk.Align.CENTER, margin_top=180)
        self.mostra("attesa", box(s, testo(t, "sotto", margin_top=18), v=True))

    def _da_fare(self, a):
        """'installa', 'aggiorna' o '' (c'è già ed è aggiornata)."""
        if a.principale not in self.presenti:
            return "installa"
        info = self.catalogo.get(a.id)
        return "aggiorna" if info and core.confronta(info["versione"], self.presenti[a.principale]) else ""

    def prima_scelta(self):
        buone = {i for i, d in self.catalogo.items() if d["ok"]}
        salvata = set(self.pref["scelta"]) & buone
        self.scelte = salvata or {a.id for a in APPS if a.id in buone and a.id not in core.NON_PRESCELTE and self._da_fare(a)}
        self.scelta()

    def _tag(self, a):
        info = self.catalogo.get(a.id)
        if not info:
            return _("Non ancora disponibile"), "att"
        if not info["ok"]:
            return info["motivo"], "att"
        cosa = self._da_fare(a)
        if cosa == "aggiorna":
            return _("Aggiorna da {v}").format(v=self.presenti[a.principale]), "att"
        if not cosa:
            return _("Già installata"), "ok"
        if a.nota:
            return _(a.nota), "att" if a.id == "beam" else ""
        return _("Compatibile"), "ok"

    def _spunta(self, on):
        c = box(classi=["chk"] + (["on"] if on else []), valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        if on:
            s = segno("ok", 18)
            sm = Adw.StyleManager.get_default()
            colore = (ATTIVO[1]["light"]["accent-bg"] if ATTIVO else "#33348a") if sm.get_dark() else "#ffffff"
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="{colore}" '
                   f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>')
            s.set_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode())))
            s.set_hexpand(True)
            c.append(s)
        return c

    def _carta(self, a, aggiorna_barra, larga=False):
        info = self.catalogo.get(a.id)
        attiva = bool(info and info["ok"] and self._da_fare(a))
        if not attiva:
            self.scelte.discard(a.id)
        tag, classe = self._tag(a)
        sotto = _(a.frase) + (f" · {peso(info['peso'])}" if info else "")
        t = box(corto(_(a.nome), "t"), corto(sotto, "s"), v=True, valign=Gtk.Align.CENTER, hexpand=True)
        if a.avviso:
            t.append(testo(_(a.avviso), "piccolo", centro=False, max_width_chars=34))
        etichetta = corto(tag, "tag", *([classe] if classe else []))
        etichetta.set_halign(Gtk.Align.START)
        etichetta.set_margin_top(3)
        t.append(etichetta)
        posto = box(valign=Gtk.Align.CENTER)
        if attiva:
            posto.append(self._spunta(a.id in self.scelte))
        b = Gtk.ToggleButton(child=box(icona(a.id, 36 if self.stretta or larga else 54), t, posto, spazio=14),
                             css_classes=["carta"], active=a.id in self.scelte, sensitive=attiva, hexpand=True)
        b.update_property([Gtk.AccessibleProperty.LABEL], [f"{_(a.nome)}, {sotto}, {tag}"])

        def cambia(*_a):
            (self.scelte.add if b.get_active() else self.scelte.discard)(a.id)
            posto.remove(posto.get_first_child())
            posto.append(self._spunta(b.get_active()))
            aggiorna_barra()

        b.connect("toggled", cambia)
        return b

    def scelta(self):
        buone = [a for a in APPS if self.catalogo.get(a.id, {}).get("ok")]
        conto = testo("", "forte", wrap=False)
        peso_l = testo("", wrap=False)
        avanti = tasto(_("Continua"), "pri", cb=self.prepara_riepilogo)

        def aggiorna_barra():
            n = len(self.scelte)
            conto.set_label(_("{n} app").format(n=n))
            peso_l.set_label(" · " + _("circa {peso}").format(peso=peso(sum(self.catalogo[i]["peso"] for i in self.scelte))))
            avanti.set_sensitive(n > 0)

        carte = {a.id: self._carta(a, aggiorna_barra) for a in APPS}

        def tutte():
            for a in APPS:
                if carte[a.id].get_sensitive():
                    carte[a.id].set_active(True)

        excluse = [a for a in APPS if a.id in self.catalogo and not self.catalogo[a.id]["ok"]]
        corpo = box(testo(_("Quali vuoi?") if not excluse else _("App adatte a questo computer: {n} su {tot}.").format(n=len(buone), tot=len(APPS)), "m"), v=True)
        if excluse:
            corpo.append(testo(_("Le app spente hanno scritto il motivo: restano così, il resto va."), "sotto"))
        # due colonne: righe tutte alte uguali (le carte con l'avviso, Beam e Remote, erano più alte delle altre)
        corpo.append(self._griglia(carte.values(), 1 if self.stretta else 2, 10, margin_top=12, row_homogeneous=not self.stretta))
        t = self._carta(TERMINALI, aggiorna_barra, larga=True)
        t.set_margin_top(10)
        corpo.append(t)
        barra = box(box(conto, peso_l, hexpand=True), None if self.stretta else tasto(_("Tutte"), cb=tutte), avanti,
                    spazio=12, classi=["barra"])
        aggiorna_barra()
        self.mostra("scelta", corpo, barra, ridisegna=self.scelta)

    # ---- riepilogo

    def prepara_riepilogo(self, ids=None):
        ids = [a.id for a in TUTTE if a.id in (self.scelte if ids is None else ids)]
        self.pref["scelta"] = ids
        core.salva_preferenze(self.pref)
        self._attesa(_("Faccio i conti…"))
        richieste = [p for i in ids for p in PER_ID[i].pacchetti]

        def lavoro():
            presenti = core.installati()
            scarica, occupa, nuovi = self.dep.pesi(richieste, presenti)
            senza = [f"{_(PER_ID[i].nome)} {presenti[PER_ID[i].principale]}" for i in ids
                     if PER_ID[i].principale in presenti and presenti[PER_ID[i].principale] not in self.dep.versioni(PER_ID[i].principale)]
            return presenti, scarica, occupa, senza

        def fine(esito):
            if isinstance(esito, core.ErroreDeposito):
                return self.errore(esito.codice, riprova=lambda: self.prepara_riepilogo(ids))
            self.presenti, scarica, occupa, senza = esito
            libero = core.spazio()[0]
            serve = core.spazio_richiesto(scarica, occupa)
            if libero < serve:
                return self.errore("spazio", serve=serve, libero=libero, riprova=lambda: self.prepara_riepilogo(ids))
            self.riepilogo(ids, scarica, occupa, libero, senza)

        self.sfondo(lavoro, fine)

    def riepilogo(self, ids, scarica, occupa, libero, senza=()):
        apps = [PER_ID[i] for i in ids]
        nuove = [a for a in apps if a.principale not in self.presenti]
        agg = len(apps) - len(nuove)
        parti = []
        if nuove:
            parti.append(_("App da installare: {n}").format(n=len(nuove)))
        if agg:
            parti.append(_("da aggiornare: {n}").format(n=agg))
        righe = [riga("griglia", ", ".join(parti), _("Dal deposito Ubu, firmato")),
                 riga("disco", _("Da scaricare {a}, occupa {b}").format(a=peso(scarica), b=peso(occupa)),
                      _("Compresi i componenti di Ubuntu. Restano {libero} liberi").format(libero=peso(libero - occupa)))]
        est = ["UbuDock", "UbuWidgets"] if "themes" in ids else []
        if est:
            righe.append(riga("est", _("Aggiungo le estensioni di: {nomi}").format(nomi=", ".join(est)),
                              _("Il tuo dock di ora resta finché non lo cambi tu")))
        beam = PER_ID["beam"]
        if "beam" in ids:
            url = core.configurazione()["HOST_MAC"]
            link = tasto(_("UbuBeam Host…"), cb=lambda: Gtk.show_uri(self, url, 0)) if url else None
            righe.append(riga("mac", "UbuBeam", _(beam.avviso), link))
        if senza:
            righe.append(riga("avv", _("Senza ritorno: {nomi}").format(nomi=", ".join(senza)),
                              _("La versione di ora non è più nel deposito: se qualcosa fallisce non posso rimetterla")))
        righe.append(riga("priv", _("Non tocco tema, sfondo, avvio o file"),
                          _("Aggiungo solo il deposito Ubu. Le app si rimuovono da qui")))
        sw = Gtk.Switch(active=self.pref["istantanea"], valign=Gtk.Align.CENTER)
        sw.connect("notify::active", lambda s, _p: self._imposta("istantanea", s.get_active()))
        sw.update_property([Gtk.AccessibleProperty.LABEL], [_("Istantanea prima di iniziare")])
        icone = box(*[icona(a.id, 32 if self.stretta else 56) for a in apps], spazio=4 if self.stretta else 16,
                    halign=Gtk.Align.CENTER, margin_top=14)
        corpo = box(testo(_("Ecco cosa succede."), "m"), icone, scheda(*righe, margin_top=14),
                    scheda(riga("ist", _("Istantanea prima di iniziare"), _("Elenco dei pacchetti e impostazioni"), sw),
                           margin_top=10), v=True)
        voci = [p for a in apps for p in a.pacchetti]
        avvia = lambda: self.opera(voci, ids, "installa", annulla=lambda: self.riepilogo(ids, scarica, occupa, libero, senza))
        barra = box(testo(_("Chiederò la password una volta sola."), centro=False, hexpand=True),
                    tasto(_("Indietro"), cb=self.scelta), tasto(_("Installa"), "pri", cb=avvia), spazio=12, classi=["barra"])
        self.mostra("riepilogo", corpo, barra, ridisegna=lambda: self.riepilogo(ids, scarica, occupa, libero, senza))

    # ---- esecuzione

    def _imposta(self, chiave, valore):
        self.pref[chiave] = valore
        core.salva_preferenze(self.pref)

    def opera(self, voci, ids, tipo, poi=None, annulla=None, istantanea=None):
        """Una sola richiesta all'aiutante. tipo: installa | rimuovi | ripara | ripristina."""
        if self.operazione:
            return
        presenti = core.installati()
        aggiornate = {i for i in ids if PER_ID[i].principale in presenti}
        titoli = {"installa": _("Si stanno accendendo."), "rimuovi": _("Sto rimuovendo."),
                  "ripara": _("Sto riparando."), "ripristina": _("Torno indietro.")}
        stati, tessere = {}, []
        for i in ids:
            s = corto(_("In attesa"), "s", centro=True)
            ic = icona(i, 56, spenta=tipo == "installa", nostra=tipo == "rimuovi")
            stati[i] = (s, ic)
            tessere.append(box(ic, corto(_(PER_ID[i].nome), "t", centro=True), s, v=True, spazio=6, classi=["vetro", "fatto"]))
        barra = Gtk.ProgressBar(margin_top=22, margin_start=60, margin_end=60)
        fase = testo(_("Chiedo la password…"), "sotto", margin_top=10)
        registro = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, css_classes=["dettagli"],
                                left_margin=10, right_margin=10)
        dettagli = Gtk.Revealer(child=Gtk.ScrolledWindow(child=registro, height_request=130, margin_top=12))
        stop = tasto(_("Interrompi e ripristina"))
        mostra_d = tasto(_("Mostra dettagli"), cb=lambda: dettagli.set_reveal_child(not dettagli.get_reveal_child()))
        corpo = box(testo(titoli[tipo], "m", margin_top=18), testo(_("Puoi continuare a usare il computer."), "sotto"),
                    self._griglia(tessere, 2 if self.stretta else min(3, max(1, len(tessere))), margin_top=24), barra, fase,
                    box(mostra_d, stop, spazio=12, halign=Gtk.Align.CENTER, margin_top=12), dettagli, v=True)
        self.mostra("installazione", corpo)

        def app_di(pkg):
            return next((i for i in ids if pkg.split(":")[0] in PER_ID[i].pacchetti), None)

        def evento(parola, resto):
            pkg, _s, pct = resto.partition(" ")
            if parola == "fase":
                fase.set_label({"indice": _("Leggo il deposito…"), "scarica": _("Scarico…"), "installa": _("Rimozione…") if tipo == "rimuovi" else _("Installo…"),
                                "ripristino": _("Qualcosa non va: rimetto tutto com’era…")}.get(resto, resto))
                if resto == "scarica":
                    barra.set_fraction(.05)
                if resto in ("installa", "ripristino"):
                    stop.set_sensitive(False)
                    stop.set_tooltip_text(_("Non si interrompe a metà di un’installazione"))
                    if resto == "installa":
                        for i in stati:
                            if tipo == "installa":
                                stati[i][0].set_label(_("Scaricata"))
            elif parola in ("scarica", "installa"):
                try:
                    p = min(float(pct) / 100, 1)
                except ValueError:
                    return
                barra.set_fraction(p * .4 if parola == "scarica" else .4 + p * .6)
                i = app_di(pkg)
                if i and parola == "installa":
                    stati[i][0].set_label(_("Rimozione…") if tipo == "rimuovi" else _("Installazione…"))
                    if stati[i][1].has_css_class("spenta"):
                        stati[i][1].remove_css_class("spenta")
                        molla(stati[i][1], .35, 1)

        def riga_registro(parola, resto):
            registro.get_buffer().insert(registro.get_buffer().get_end_iter(), f"@{parola} {resto}\n")
            evento(parola, resto)

        aiutante = core.Aiutante(voci, lambda p, r: GLib.idle_add(lambda: riga_registro(p, r) and False))
        self.operazione = aiutante
        fermato = []

        def ferma():
            fermato.append(True)
            aiutante.ferma()
            stop.set_sensitive(False)
            fase.set_label(_("Mi fermo…"))

        stop.connect("clicked", lambda *_a: ferma())

        def lavoro():
            ist = None
            if self.pref["istantanea"] and tipo != "ripristina":
                ist = self.istantanee.crea()
            dock_acceso = core.ESTENSIONI["dock"] in core.impostazione_shell("enabled-extensions")
            spente_prima = core.impostazione_shell("disabled-extensions")
            codice = aiutante.esegui()
            fermo = codice in ("password", "annullato")  # niente è cambiato: non si tocca niente
            if not codice:
                if tipo == "installa":
                    core.dopo_installazione(ids)
                    core.controllo_periodico(self.pref["controlla"])
            elif tipo == "rimuovi" and ist and not fermo:  # il prerm di un pacchetto può aver cambiato le impostazioni
                self.istantanee.ripristina_impostazioni(self.istantanee.elenco()[0])
            if tipo in ("rimuovi", "ripristina") and not fermo:
                ora = core.installati()
                core.dopo_rimozione([a.id for a in TUTTE if a.principale in presenti and a.principale not in ora],
                                    dock_acceso, spente_prima)
            if not codice and tipo == "ripristina" and istantanea:
                self.istantanee.ripristina_impostazioni(istantanea)
            # dopo il ripristino qui sopra, che legge proprio questa istantanea
            if ist and fermo:  # l'istantanea non serve
                shutil.rmtree(ist, ignore_errors=True)
            else:
                self.istantanee.pota()
            return codice, ist, core.installati()

        def fine(esito):
            self.operazione = None
            if isinstance(esito, core.ErroreDeposito):
                return self.errore("interno")
            codice, ist, self.presenti = esito
            if codice in ("password", "annullato"):
                (annulla or self.vai_mie)()
                return self._avviso(_("Non ho cambiato niente."), _("Autorizzazione annullata.") if codice == "password"
                                    else _("Ti sei fermato prima dell’installazione."))
            if codice:
                return self.errore(codice, causa=getattr(aiutante, "causa", ""), istantanea=ist, presenti=presenti,
                                   riprova=lambda: self.opera(voci, ids, tipo, poi, annulla, istantanea))
            self._imposta("avviato", True)
            self._imposta("scelta", [])
            if poi:
                poi()
            else:
                self.fine(ids, aggiornate)

        self.sfondo(lavoro, fine)

    def fine(self, ids, aggiornate):
        n_agg = len(aggiornate)
        parti = []
        if len(ids) - n_agg:
            parti.append(_("App installate: {n}").format(n=len(ids) - n_agg))
        if n_agg:
            parti.append(_("aggiornate: {n}").format(n=n_agg))
        corpo = box(box(*[icona(i, 48 if self.stretta else 92 if len(ids) < 7 else 72) for i in ids], spazio=10,
                        halign=Gtk.Align.CENTER, margin_top=54),
                    testo(_("Tutto acceso."), "g", margin_top=34), testo(", ".join(parti) + ".", "sotto", margin_top=8), v=True)
        accese = core.impostazione_shell("enabled-extensions")
        vedrai = [n for n, e in (("UbuDock", "dock"), ("UbuWidgets", "widgets"))
                  if "themes" in ids and core.ESTENSIONI[e] in accese]
        spento = "themes" in ids and "UbuDock" not in vedrai  # UbuSuite non cambia il dock: non si promette
        if vedrai or spento:
            titolo = (_("Esci e rientra per vedere: {nomi}").format(nomi=", ".join(vedrai))
                      if vedrai else _("Esci e rientra, poi accendi UbuDock da UbuThemes"))
            sotto = (_("Il resto si apre subito") if not spento else _("UbuDock è spento: accendilo da UbuThemes")
                     if vedrai else _("Il tuo dock di ora resta finché non lo cambi tu"))
            corpo.append(scheda(riga("avvio", titolo, sotto, tasto(_("Esci ora"), cb=self.esci_sessione)), margin_top=30))
        corpo.append(box(tasto(_("Più tardi"), "grande", cb=self.close), tasto(_("Le mie app"), "pri", "grande", cb=self.vai_mie),
                         spazio=12, halign=Gtk.Align.CENTER, margin_top=30))
        self.mostra("fine", corpo)

    def esci_sessione(self):
        subprocess.Popen(["gnome-session-quit", "--logout"])  # GNOME chiede conferma

    # ---- le mie app

    SCARICA = N_("Per installare o aggiornare le app scarica il nuovo installatore UbuSuite e avvialo.")

    def senza_deposito(self):
        """Suite arrivata con l'installatore unico: nessun deposito apt, si aggiorna con un installatore nuovo."""
        return not core.configurazione().get("URI")

    def vai_mie(self):
        self.presenti = core.installati()
        self.mie()
        # aggiornamenti: si aggiunge il pallino quando il deposito risponde; senza deposito la pagina resta usabile
        if core.configurazione()["pronto"] and not self.catalogo:
            def lavoro():
                self.dep.aggiorna()
                return self.dep.catalogo(core.gnome())

            def fine(esito):
                if not isinstance(esito, Exception):
                    self.catalogo = esito
                    if self.pagina == "mie":
                        self.mie()

            self.sfondo(lavoro, fine)

    def _scegli(self, i):
        self.selezionata = i
        if PER_ID[i].principale not in self.presenti:
            return self.proponi(i)
        self.mie()

    def proponi(self, i):
        def avanti():
            self.scelte = {i}
            self._attesa(_("Leggo il deposito Ubu…"))
            self.leggi_catalogo(lambda: self.prepara_riepilogo([i]) if self.catalogo.get(i, {}).get("ok") else self.scelta())

        self._avviso(_("Installare {app}?").format(app=_(PER_ID[i].nome)), _(PER_ID[i].avviso or PER_ID[i].frase),
                     azione=_("Continua"), cb=avanti)

    def mie(self):
        apps = list(APPS) + ([TERMINALI] if TERMINALI.principale in self.presenti else [])
        agg = {a.id for a in core.aggiornabili(self.catalogo, self.presenti)}
        senza = self.senza_deposito()
        if self.selezionata and PER_ID[self.selezionata].principale not in self.presenti:
            self.selezionata = None
        barra = None
        if self.stretta:
            righe = []
            for a in apps:
                v = self.presenti.get(a.principale)
                if v:
                    primo = (tasto(_("Aggiorna"), "pri", cb=lambda a=a: self.aggiorna([a.id])) if a.id in agg
                             else tasto(_("Apri"), cb=lambda a=a: self.apri(a.id)))
                    # figlio invece dell'etichetta: così niente freccina accanto ai tre punti
                    altro = Gtk.MenuButton(child=Gtk.Label(label="⋯"), css_classes=["quad"], popover=self._menu_app(a), valign=Gtk.Align.CENTER,
                                           tooltip_text=_("Altre azioni per {app}").format(app=_(a.nome)))
                    coda = box(primo, altro, spazio=6)
                else:
                    coda = tasto(_("Installa"), cb=lambda a=a: self.proponi(a.id))
                stato = (_("{v} · da aggiornare").format(v=v) if a.id in agg else v) or _("Non installata")
                r = riga(a.id, _(a.nome), stato, coda)
                righe.append(r)
            corpo = box(scheda(*righe, margin_top=8), v=True)
        else:
            tessere = []
            for a in apps:
                v = self.presenti.get(a.principale)
                ov = Gtk.Overlay(child=box(icona(a.id, 64, spenta=not v), corto(_(a.nome), "t", centro=True),
                                           corto(v or _("Non installata"), "s", centro=True), v=True, spazio=6,
                                           valign=Gtk.Align.CENTER))
                if a.id in agg:
                    ov.add_overlay(Gtk.Box(css_classes=["punto"], halign=Gtk.Align.END, valign=Gtk.Align.START,
                                           margin_top=6, margin_end=6, tooltip_text=_("C’è un aggiornamento")))
                b = Gtk.Button(child=ov, css_classes=["tessera"] + (["scelta"] if a.id == self.selezionata else []))
                b.connect("clicked", lambda _b, i=a.id: self._scegli(i))
                b.update_property([Gtk.AccessibleProperty.LABEL], [
                    f"{_(a.nome)}, {v or _('Non installata')}" + (", " + _("C’è un aggiornamento") if a.id in agg else "")])
                tessere.append(b)
            corpo = box(self._griglia(tessere, 4, 14, margin_top=16), v=True)
            if self.selezionata:
                i = self.selezionata
                barra = box(icona(i, 40), box(corto(_(PER_ID[i].nome), "forte"), corto(self.presenti[PER_ID[i].principale], "s"),
                                             v=True, valign=Gtk.Align.CENTER, hexpand=True),
                            tasto(_("Apri"), "pri", cb=lambda: self.apri(i), sensitive=i != "terminali"),
                            # senza deposito non c'è da dove aggiornare o reinstallare: niente Aggiorna e Ripara
                            *([] if senza else [tasto(_("Aggiorna"), cb=lambda: self.aggiorna([i]), sensitive=i in agg),
                                                tasto(_("Ripara"), cb=lambda: self.diagnosi(i))]),
                            tasto(_("Rimuovi"), cb=lambda: self.rimuovi(i)),
                            spazio=12, classi=["barra"])
            else:
                corpo.append(testo(_("Scegli un’app per aprirla o rimuoverla.") if senza else
                                   _("Scegli un’app per aprirla, ripararla o rimuoverla."), "sotto", margin_top=20))
        if senza:
            corpo.append(testo(_(self.SCARICA), "sotto", margin_top=12))
        self.mostra("mie", corpo, barra, tab=0, ridisegna=self.mie)

    def _menu_app(self, a):
        pop = Gtk.Popover()
        v = box(v=True, spazio=4)
        for t, cb in ((_("Apri"), self.apri), *([] if self.senza_deposito() else [(_("Ripara"), self.diagnosi)]),
                      (_("Rimuovi"), self.rimuovi)):
            b = Gtk.Button(label=t, css_classes=["flat"])
            b.connect("clicked", lambda _b, f=cb: (pop.popdown(), f(a.id)))
            v.append(b)
        pop.set_child(v)
        return pop

    def apri(self, i):
        voluta = core.desktop_id(i) + ".desktop"
        info = next((a for a in Gio.AppInfo.get_all() if a.get_id() == voluta), None)
        try:
            if not info or not info.launch([], None):
                raise GLib.Error("manca il file .desktop")
        except GLib.Error as e:
            core.registra(f"apri {i}: {e.message}")
            self._avviso(_("{app} non si apre").format(app=_(PER_ID[i].nome)), _(self.SCARICA) if self.senza_deposito() else _("Prova con «Ripara»."))

    def aggiorna(self, ids):
        voci = [p for i in ids for p in PER_ID[i].pacchetti]

        def poi():
            self.catalogo = {}
            self.vai_aggiornamenti()

        self.opera(voci, ids, "installa", poi=poi, annulla=self.vai_aggiornamenti)

    def rimuovi(self, i):
        sw = Gtk.Switch(valign=Gtk.Align.CENTER)
        sw.update_property([Gtk.AccessibleProperty.LABEL], [_("Cancella anche le impostazioni")])
        extra = box(testo(_("Cancella anche le impostazioni"), wrap=False), sw, spazio=12, halign=Gtk.Align.CENTER) \
            if i != "terminali" else None

        def vai():
            togli = extra is not None and sw.get_active()
            voci = ["-" + p for p in core.da_togliere(PER_ID[i], self.presenti) if p in self.presenti]

            def poi():
                if togli:
                    core.cancella_impostazioni(i)
                self.selezionata = None
                self.vai_mie()

            self.opera(voci, [i], "rimuovi", poi=poi)

        self._avviso(_("Rimuovere {app}?").format(app=_(PER_ID[i].nome)),
                     _("Le impostazioni restano: se la reinstalli le ritrovi."), extra, _("Rimuovi"),
                     Adw.ResponseAppearance.DESTRUCTIVE, vai)
        self.interruttore = sw

    # ---- ripara

    def diagnosi(self, i):
        self._attesa(_("Controllo {app}…").format(app=_(PER_ID[i].nome)))
        self.sfondo(lambda: core.diagnosi(PER_ID[i], core.gnome()),
                    lambda r: self.errore("interno") if isinstance(r, Exception) else self.ripara(i, r))

    def ripara(self, i, righe):
        guasti = [r for r in righe if not r[3]]
        correzioni = {r[4] for r in righe if r[4]}
        coda = lambda r: testo("✓" if r[3] else _("Da riparare") if r[4] else _("Da sapere"), "s", wrap=False)
        corpo = box(testo(_("Ho trovato cosa non va.") if guasti else _("Va tutto bene."), "m"),
                    box(icona(i, 96), halign=Gtk.Align.CENTER, margin_top=20),
                    scheda(*[riga("ok" if r[3] else "avv", r[1], r[2], coda(r)) for r in righe], margin_top=18), v=True)

        def correggi():
            presenti = core.installati()
            voci = [("+" if p in presenti else "") + p for p in PER_ID[i].pacchetti]
            self.opera(voci, [i], "ripara", poi=lambda: self.diagnosi(i))

        tasti = box(tasto(_("Annulla") if correzioni else _("Indietro"), "grande", cb=self.vai_mie), spazio=12,
                    halign=Gtk.Align.CENTER, margin_top=24)
        if correzioni:
            tasti.append(tasto(_("Ripara"), "pri", "grande", cb=correggi))
        corpo.append(tasti)
        self.mostra("ripara", corpo, ridisegna=lambda: self.ripara(i, righe))

    # ---- aggiornamenti

    def vai_aggiornamenti(self):
        if self.senza_deposito():
            self.presenti = core.installati()
            corpo = box(testo(_("Gli aggiornamenti arrivano con l’installatore."), "m"),
                        testo(_(self.SCARICA), "sotto", margin_top=8), v=True)
            pronte = [a for a in TUTTE if a.principale in self.presenti]
            if pronte:
                corpo.append(scheda(*[riga(a.id, _(a.nome), self.presenti[a.principale]) for a in pronte], margin_top=14))
            return self.mostra("aggiornamenti", corpo, tab=1, ridisegna=self.vai_aggiornamenti)
        self._attesa(_("Cerco aggiornamenti…"))
        self.leggi_catalogo(self.aggiornamenti)

    def aggiornamenti(self):
        agg = core.aggiornabili(self.catalogo, self.presenti)
        proprio = self._aggiornamento_suite()
        n = len(agg) + bool(proprio)
        corpo = box(testo(_("Un aggiornamento.") if n == 1 else _("Aggiornamenti: {n}.").format(n=n) if n else
                          _("Tutto aggiornato."), "m"), v=True)
        righe = [riga(a.id, f"{_(a.nome)} {self.presenti[a.principale]} → {self.catalogo[a.id]['versione']}",
                      peso(self.catalogo[a.id]["peso"]), tasto(_("Aggiorna"), "pri", cb=lambda a=a: self.aggiorna([a.id])))
                 for a in agg]
        if proprio:
            righe.append(riga("agg", f"UbuSuite {self.presenti['ubusuite']} → {proprio}", _("Riapri UbuSuite al termine"),
                              tasto(_("Aggiorna"), "pri", cb=self.aggiorna_suite)))
        if righe:
            corpo.append(scheda(*righe, margin_top=14))
        if len(agg) > 1:
            corpo.append(tasto(_("Aggiorna tutto"), "pri", "grande", cb=lambda: self.aggiorna([a.id for a in agg]),
                               halign=Gtk.Align.CENTER, margin_top=16))
        pronte = [a for a in TUTTE if a.principale in self.presenti and a not in agg]
        if pronte:
            corpo.append(testo(_("Già aggiornate"), "sotto", margin_top=22))
            corpo.append(scheda(*[riga(a.id, _(a.nome), self.presenti[a.principale], testo("✓", "s", wrap=False)) for a in pronte],
                                margin_top=8))
        self.mostra("aggiornamenti", corpo, tab=1, ridisegna=self.aggiornamenti)

    def _aggiornamento_suite(self):
        v = self.presenti.get("ubusuite")
        nuova = v and self.dep.candidati(["ubusuite"]).get("ubusuite")
        return nuova if nuova and core.confronta(nuova, v) else None

    def aggiorna_suite(self):
        def poi():
            self.vai_mie()
            self._avviso(_("UbuSuite è aggiornata"), _("Chiudila e riaprila per usare la versione nuova."))

        self.opera(["ubusuite"], [], "installa", poi=poi)

    # ---- impostazioni

    def _interruttore(self, chiave, nome, cb=None):
        sw = Gtk.Switch(active=self.pref[chiave], valign=Gtk.Align.CENTER)
        sw.update_property([Gtk.AccessibleProperty.LABEL], [nome])

        def cambia(s, _p):
            self._imposta(chiave, s.get_active())
            if cb:
                cb(s.get_active())

        sw.connect("notify::active", cambia)
        return sw

    def vai_impostazioni(self):
        elenco = self.istantanee.elenco()
        quando = lambda t: time.strftime("%d/%m, %H:%M", time.localtime(t))
        aspetto = tasto({"auto": _("Automatico"), "chiaro": _("Chiaro"), "scuro": _("Scuro")}[self.pref["aspetto"]],
                        cb=self.cambia_aspetto)
        t1, t2 = _("Cerca aggiornamenti da sola"), _("Istantanea prima di ogni modifica")
        corpo = box(
            scheda(*([] if self.senza_deposito() else [riga("agg", t1, _("Una volta al giorno, installa solo se lo dici tu"),
                        self._interruttore("controlla", t1, core.controllo_periodico))]),
                   riga("ist", t2, _("Tengo le ultime 3"), self._interruttore("istantanea", t2)),
                   riga("ist", _("Ripristina un’istantanea"),
                        _("Ultima: {quando}").format(quando=quando(elenco[0]["quando"])) if elenco else _("Ancora nessuna"),
                        tasto(_("Scegli…"), cb=self.scegli_istantanea, sensitive=bool(elenco))),
                   riga("griglia", _("Aspetto"), _("Segue il sistema") if self.pref["aspetto"] == "auto" else _("Scelto da te"), aspetto),
                   riga("file", _("Registro delle operazioni"), _("Resta sul computer, non viene inviato"),
                        tasto(_("Apri"), cb=self.apri_registro)),
                   riga("cerca", _("Rifai la scansione del computer"), _("Utile dopo un aggiornamento di Ubuntu"),
                        tasto(_("Scansiona"), cb=self.scansiona)),
                   riga("priv", _("Informazioni e licenza"), "© 2026 DDDIGITAL · GPL-3.0-or-later",
                        tasto(_("Mostra"), cb=self.informazioni)), margin_top=14),
            scheda(riga("cestino", _("Rimuovi UbuSuite"), _("Le app possono restare"),
                        tasto(_("Rimuovi…"), cb=self.rimuovi_suite)), margin_top=10), v=True)
        self.mostra("impostazioni", corpo, tab=2, ridisegna=self.vai_impostazioni)

    def cambia_aspetto(self):
        self._imposta("aspetto", ASPETTI[(ASPETTI.index(self.pref["aspetto"]) + 1) % 3]
                      if self.pref["aspetto"] in ASPETTI else "auto")
        self._aspetto()
        self.vai_impostazioni()

    def apri_registro(self):
        try:
            contenuto = core.LOG.read_text(encoding="utf-8")[-60000:]
        except OSError:
            contenuto = _("Il registro è vuoto.")
        self.finestra_registro = self._finestra_testo(_("Registro delle operazioni"), contenuto)

    def scegli_istantanea(self):
        elenco = self.istantanee.elenco()
        lista = box(v=True, spazio=6)
        gruppo = None
        scelte = []
        for s in elenco:
            r = Gtk.CheckButton(label=time.strftime("%d/%m/%Y, %H:%M:%S", time.localtime(s["quando"])), group=gruppo, active=not scelte)
            gruppo = gruppo or r
            scelte.append((r, s))
            lista.append(r)
        self._avviso(_("Ripristina un’istantanea"), _("Rimette le app Ubu e le loro impostazioni com’erano in quel momento."),
                     lista, _("Ripristina"), cb=lambda: self.ripristina(next(s for r, s in scelte if r.get_active())))

    def ripristina(self, s):
        voci = self.istantanee.voci(s)
        ids = [a.id for a in TUTTE if any(v.lstrip("-").split("=")[0] in a.pacchetti for v in voci)]
        fatto = lambda: (self.vai_mie(), self._avviso(_("Istantanea ripristinata"), _("Esci e rientra se usi Dock o Widgets.")))
        if voci:
            self.opera(voci, ids, "ripristina", poi=fatto, istantanea=s)
        else:
            self.istantanee.ripristina_impostazioni(s)
            fatto()

    def rimuovi_suite(self):
        sw = Gtk.Switch(valign=Gtk.Align.CENTER)
        sw.update_property([Gtk.AccessibleProperty.LABEL], [_("Rimuovi anche le app Ubu")])

        def vai():
            presenti = core.installati()
            ids = [a.id for a in TUTTE if sw.get_active() and a.principale in presenti]
            voci = ["-" + p for i in ids for p in core.da_togliere(PER_ID[i], presenti) if p in presenti] + ["-ubusuite"]
            core.controllo_periodico(False)

            self.opera(voci, ids, "rimuovi", poi=self.rimossa, annulla=self.vai_impostazioni)

        self._avviso(_("Rimuovere UbuSuite?"), _("Le app restano, ma senza UbuSuite non si aggiornano da qui."),
                     box(testo(_("Rimuovi anche le app Ubu"), wrap=False), sw, spazio=12, halign=Gtk.Align.CENTER),
                     _("Rimuovi"), Adw.ResponseAppearance.DESTRUCTIVE, vai)
        self.interruttore = sw

    def rimossa(self):
        """Pagina finale: niente icone di app (tolte coi pacchetti) e niente «Rimozione…» rimasto."""
        self.mostra("rimossa", box(segno("ok", 64), testo(_("UbuSuite è stata rimossa"), "g", margin_top=18),
                                   testo(_("Puoi chiudere questa finestra."), "sotto", margin_top=8),
                                   tasto(_("Chiudi"), "pri", "grande", cb=self.close, halign=Gtk.Align.CENTER, margin_top=24),
                                   v=True, margin_top=90))
        # anche il gufo di testata e firma sta nei file appena tolti: al prossimo ridisegno uscirebbe l'icona rotta
        da_vedere = [self]
        while da_vedere:
            w = da_vedere.pop()
            if w.has_css_class("gufo"):
                w.set_visible(False)
            figlio = w.get_first_child()
            while figlio:
                da_vedere.append(figlio)
                figlio = figlio.get_next_sibling()

    # ---- errori

    def errore(self, codice, riprova=None, serve=0, libero=0, causa="", istantanea=None, presenti=None):
        core.registra(f"schermata d’errore: {codice} {causa}")
        rel = core.os_release()
        riprova = riprova or self.scansiona
        chiudi = (_("Chiudi"), self.close)
        torna = (_("Le mie app"), self.vai_mie)
        extra, classe, ico = None, "", "avv"
        cause = {"occupato": (_("Causa: un altro programma stava installando"), _("Chiudi il gestore aggiornamenti e riprova")),
                 "spazio": (_("Causa: il disco si è riempito"), _("Libera spazio e riprova")),
                 "rete": (_("Causa: lo scaricamento si è interrotto"), _("Controlla la rete e riprova")),
                 "firma": (_("Causa: la firma del deposito non torna"), _("Non installo pacchetti che non posso verificare")),
                 "dipendenze": (_("Causa: i componenti non si accordano"), _("Aggiorna Ubuntu e riprova")),
                 }.get(causa or codice, (_("Causa: un pacchetto non si è installato"), _("Il rapporto tecnico dice quale")))
        rapporto = riga("file", _("Rapporto tecnico"), _("Senza dati personali"), tasto(_("Apri"), cb=self.apri_registro))
        if codice == "ubuos":
            ico, titolo = "ok", _("Su UbuOS non serve.")
            corpo = _("Le app Ubu le gestisce già il Centro di UbuOS.\nNon ho cambiato niente.")
            tasti = [chiudi]
        elif codice in ("ubuntu", "gnome", "arch"):
            titolo = {"ubuntu": _("Serve Ubuntu 24.04 o 26.04."), "gnome": _("Serve il desktop GNOME."),
                      "arch": _("Serve un computer a 64 bit (amd64).")}[codice]
            corpo = _("Questo computer ha {nome} {v}.\nNon ho cambiato niente.").format(
                nome=rel.get("NAME", "Linux"), v=rel.get("VERSION_ID", ""))
            manca = {"ubuntu": _("Versione non supportata"), "gnome": _("Il desktop GNOME non c’è"),
                     "arch": _("Processore non supportato")}[codice]
            extra = scheda(riga("x", f"{rel.get('NAME', 'Linux')} {rel.get('VERSION_ID', '')}", manca),
                           riga("ok", _("Ubuntu 24.04 o 26.04 con GNOME"), _("Tutte le dieci app")))
            tasti = [chiudi, (_("Come aggiornare Ubuntu"), lambda: Gtk.show_uri(self, "https://ubuntu.com/tutorials/upgrading-ubuntu-desktop", 0))]
            if codice != "ubuntu":
                tasti = [chiudi]
        elif codice == "spazio" and serve:
            ico, titolo = "disco", _("Mancano {n}.").format(n=peso(serve - libero))
            corpo = _("Servono {serve}, compresi 500 MB di margine per Ubuntu.\nNe hai {libero}. Non ho cambiato niente.").format(
                serve=peso(serve), libero=peso(libero))
            tot = core.spazio()[1] or 1
            barra = Gtk.ProgressBar(fraction=max(0, min(1, 1 - libero / tot)))
            barra.update_property([Gtk.AccessibleProperty.LABEL], [_("Disco occupato")])
            extra = box(barra, testo(_("{libero} liberi").format(libero=peso(libero)), "s"), v=True, spazio=8, margin_start=60, margin_end=60)
            if "ubucleaner" in core.installati():
                extra.append(scheda(riga("cleaner", _("Hai già UbuCleaner"), _("Può mostrarti cosa occupa il disco"),
                                         tasto(_("Apri"), cb=lambda: self.apri("cleaner")))))
            tasti = [(_("Ricontrolla"), riprova), (_("Libera spazio"), self.libera_spazio)]
        elif codice == "rete":
            ico, titolo = "rete", _("Non c’è rete.")
            corpo = _("Per scaricare le app serve internet. La tua scelta è salva:\nriparto da sola appena la rete torna.")
            extra = box(*[icona(i, 32 if self.stretta else 56, spenta=True) for i in (self.pref["scelta"] or [a.id for a in APPS])], spazio=4 if self.stretta else 12, halign=Gtk.Align.CENTER)
            tasti = [(_("Impostazioni di rete"), self.impostazioni_rete), (_("Riprova"), riprova)]
            self._aspetta_rete(riprova)
        elif codice == "configurazione" and self.senza_deposito():
            titolo = _("Serve il nuovo installatore.")
            corpo = _("Questa copia di UbuSuite non ha un deposito da cui scaricare.") + "\n" + _(self.SCARICA)
            tasti = [torna]
        elif codice == "configurazione":
            ico, titolo = "chiave", _("Il deposito Ubu non è configurato.")
            corpo = _("Mancano l’indirizzo o la chiave di firma, in /etc/ubusuite.\nSenza chiave non installo niente.")
            tasti = [torna, (_("Ricontrolla"), riprova)]
        elif codice == "firma":
            classe, titolo = "rosso", _("La firma non torna.")
            corpo = _("Il deposito non è firmato con la chiave attesa.\nNon ho installato niente.")
            extra = scheda(rapporto)
            tasti = [chiudi, (_("Riprova"), riprova)]
        elif codice == "ripristinato":
            classe, ico, titolo = "verde", "agg", _("Ho rimesso tutto com’era.")
            corpo = _("L’operazione non è riuscita, quindi ho annullato anche il resto.")
            quando = time.strftime("%H:%M", time.localtime())
            extra = scheda(riga("avv", *cause), riga("ok", _("Tornato allo stato di prima ({ora})").format(ora=quando),
                                                     _("Nessuna app aggiunta o cambiata"), testo("✓", "s", wrap=False)), rapporto)
            tasti = [chiudi, (_("Riprova"), riprova)]
        elif codice == "ripristino-fallito":
            classe, titolo = "rosso", _("Non sono riuscita a rimettere tutto.")
            corpo = _("Qualcosa è rimasto a metà. Non spegnere il computer prima di aver letto il rapporto.\n"
                      "Per riparare, in un terminale: sudo dpkg --configure -a && sudo apt-get -f install")
            extra = scheda(riga("avv", *cause), rapporto)
            tasti = [torna, (_("Riprova"), riprova)]
        else:
            titolo = _("Non è andata.")
            if codice in ("occupato", "spazio", "dipendenze", "download"):
                corpo = _("Non ho cambiato niente.")
                extra = scheda(riga("avv", *cause), rapporto)
            else:
                corpo = _("Un errore inatteso. Il rapporto dice cosa è successo.")
                extra = scheda(rapporto)
            tasti = [torna, (_("Riprova"), riprova)]
        bollo = box(segno(ico, 50, bianco=True), classi=["bollo"] + ([classe] if classe else []), halign=Gtk.Align.CENTER,
                    margin_top=14)
        bollo.get_first_child().set_size_request(104, 104)
        pagina = box(bollo, testo(titolo, "m", margin_top=20), testo(corpo, "sotto", margin_top=8), v=True)
        if extra:
            extra.set_margin_top(20)
            pagina.append(extra)
        fila = box(spazio=12, halign=Gtk.Align.CENTER, margin_top=26, v=self.stretta)
        for n, (t, cb) in enumerate(tasti):
            fila.append(tasto(t, "grande", *(["pri"] if n == len(tasti) - 1 and n else []), cb=cb))
        pagina.append(fila)
        self.mostra("errore-" + codice, pagina)

    def _aspetta_rete(self, riprova):
        rete = Gio.NetworkMonitor.get_default()
        if self._rete:
            rete.disconnect(self._rete)

        def cambiata(_m, disponibile):
            if disponibile and self.pagina == "errore-rete":
                rete.disconnect(self._rete)
                self._rete = None
                riprova()

        self._rete = rete.connect("network-changed", cambiata)

    def impostazioni_rete(self):
        if shutil.which("gnome-control-center"):
            subprocess.Popen(["gnome-control-center", "network"])

    def libera_spazio(self):
        if "ubucleaner" in core.installati():
            return self.apri("cleaner")
        if shutil.which("baobab"):
            return subprocess.Popen(["baobab"])
        self._avviso(_("Libera spazio"), _("Svuota il cestino e togli i file grandi, poi premi «Ricontrolla»."))


class Applicazione(Adw.Application):
    def __init__(self, flags=Gio.ApplicationFlags.DEFAULT_FLAGS):
        super().__init__(application_id="io.github.ubuthemes.UbuSuite", flags=flags)

    def do_activate(self):
        w = self.get_active_window()
        if not w:
            w = Finestra(self)
            w.avvia()
        w.present()
