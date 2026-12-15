# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 DDDIGITAL
"""Vetro, sfondo e pezzi comuni (come nelle altre app Ubu)."""
import os
import re
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"


def stile_ubuos():
    """Stile UbuOS scelto nel Centro (riga «ubuos-accento» di gtk.css): None per Midnight Galaxy, che è già il disegno
    di questa app, o senza tema; altrimenti (chiave, {"light": colori, "dark": colori}) da gtk-<chiave>.css."""
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    try:
        m = re.search(r'@import url\("(file://[^"]*/gtk-([a-z]+)\.css)"\);\s*/\* ubuos-accento \*/',
                      Path(config, "gtk-4.0/gtk.css").read_text())
        if not m or m[2] == "galassia":
            return None
        # il file è quello importato: su UbuOS in /usr/share, su Ubuntu la copia nella HOME
        blocks = Path(GLib.filename_from_uri(m[1])[0]).read_text().split("@media (prefers-color-scheme: dark)")
    except (OSError, GLib.Error):
        return None
    light, dark = (dict(re.findall(r"--([a-z-]+)-color:\s*(#[0-9a-fA-F]{6})", b)) for b in (blocks[0], blocks[-1]))
    dark = {**light, **dark}  # il blocco scuro ridefinisce solo ciò che cambia
    need = {"window-bg", "window-fg", "sidebar-bg", "card-bg", "accent", "accent-bg", "accent-fg"}
    return (m[2], {"light": light, "dark": dark}) if need <= light.keys() else None


ATTIVO = stile_ubuos()


ATTIVO = stile_ubuos()

SEGNI = {
    "pc": '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M9 21h6M12 17v4"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
    "est": '<path d="M10 4a2 2 0 014 0v2h4v4h-1a2 2 0 000 4h1v5h-5v-1a2 2 0 00-4 0v1H5v-5H4a2 2 0 010-4h1V6h5z"/>',
    "rete": '<path d="M4 9a12 12 0 0116 0M7 13a8 8 0 0110 0M10 16.5a4 4 0 014 0M12 19.5h.01"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>', "avv": '<path d="M12 4l9 16H3zM12 10v4M12 17h.01"/>',
    "chiave": '<circle cx="8" cy="14" r="4"/><path d="M11 11l8-8M16 6l3 3"/>',
    "cestino": '<path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/>',
    "griglia": '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/>',
    "file": '<path d="M3 6h7l2 2h9v11H3z"/>', "cerca": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    "priv": '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/>',
    "disco": '<rect x="3" y="6" width="18" height="12" rx="3"/><path d="M7 14h.01M11 14h6"/>',
    "ram": '<rect x="3" y="7" width="18" height="9" rx="2"/><path d="M7 16v3M12 16v3M17 16v3M8 10v3M12 10v3M16 10v3"/>',
    "avvio": '<path d="M12 3v8M7 6.5a8 8 0 1010 0"/>', "agg": '<path d="M20 11a8 8 0 10-2 6M20 5v6h-6"/>',
    "ist": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "ok": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "mac": '<rect x="4" y="5" width="16" height="11" rx="2"/><path d="M2 19h20"/>',
}


def segno(nome, size=22, bianco=False):
    img = Gtk.Image(pixel_size=size, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
    sm = Adw.StyleManager.get_default()

    def disegna(*_a):
        colore = "#ffffff" if bianco or sm.get_dark() else "#1d1838"
        if ATTIVO and not bianco:
            colore = ATTIVO[1]["dark" if sm.get_dark() else "light"]["window-fg"]
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size * 2}" height="{size * 2}" viewBox="0 0 24 24" fill="none" '
               f'stroke="{colore}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{SEGNI[nome]}</svg>')
        img.set_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode())))

    disegna()
    if not bianco:
        h = sm.connect("notify::dark", disegna)
        img.connect("destroy", lambda *_a: sm.disconnect(h))
    return img


def gufo(size, *classes):
    img = Gtk.Image(gicon=Gio.FileIcon.new(Gio.File.new_for_path(str(DATA / "gufo-symbolic.svg"))), pixel_size=size)
    for c in ("gufo", *classes):
        img.add_css_class(c)
    return img


BETA = ("beam", "remote", "padlock")


def icona(app_id, size, spenta=False, nostra=False):
    # per nome se c'è (il set del tema le tinge come nel dock), sennò il disegno nostro (app non installata)
    nome = {"remote": "net.dddigital.UbuRemote", "terminali": "io.github.ubuthemes.TerminaleColori"}.get(
        app_id, f"io.github.ubuthemes.Ubu{app_id.capitalize()}")
    # nostra: il disegno letto subito dal file; l'icona del tema diventa rotta se il pacchetto si toglie intanto
    if not nostra and Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).has_icon(nome):
        img = Gtk.Image.new_from_icon_name(nome)
    else:
        img = Gtk.Image.new_from_file(str(DATA / "icone" / f"{app_id}.svg"))
    img.set_pixel_size(size)
    img.set_halign(Gtk.Align.CENTER)
    img.add_css_class("ai")
    if spenta:
        img.add_css_class("spenta")
    if app_id not in BETA:
        return img
    # targhetta «BETA» sopra l'icona: le classi restano sul contenitore, come per le altre
    for c in ("ai", "spenta"):
        img.remove_css_class(c)
    over = Gtk.Overlay(child=img, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    over.add_css_class("ai")
    if spenta:
        over.add_css_class("spenta")
    over.add_overlay(Gtk.Label(label="BETA", css_classes=["targa-beta"], halign=Gtk.Align.END, valign=Gtk.Align.START))
    return over


def testo(t, *classes, centro=True, **p):
    p.setdefault("wrap", True)
    if p["wrap"]:
        p.setdefault("max_width_chars", 70)
        p.setdefault("natural_wrap_mode", Gtk.NaturalWrapMode.WORD)
    return Gtk.Label(label=t, css_classes=list(classes), xalign=.5 if centro else 0,
                     justify=Gtk.Justification.CENTER if centro else Gtk.Justification.LEFT, **p)


def corto(t, *classes, centro=False):
    return Gtk.Label(label=t, css_classes=list(classes), xalign=.5 if centro else 0, ellipsize=Pango.EllipsizeMode.END)


def tasto(t, *classes, cb=None, **p):
    p.setdefault("valign", Gtk.Align.CENTER)
    b = Gtk.Button(label=t, css_classes=["btn-u", *classes], **p)
    if cb:
        b.connect("clicked", lambda *_a: cb())
    return b


def box(*figli, v=False, spazio=0, classi=(), **p):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if v else Gtk.Orientation.HORIZONTAL, spacing=spazio,
                css_classes=list(classi), **p)
    for f in figli:
        if f is not None:
            b.append(f)
    return b


def tessera_segno(nome):
    """Quadratino col segno al centro; hexpand=False esplicito, o quello del segno allarga tutta la riga."""
    s = segno(nome)
    s.set_hexpand(True)
    return box(s, classi=["ico"], valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER, hexpand=False)


def riga(ico, titolo, sotto, coda=None):
    """Riga di una scheda: icona (segno o app), titolo, spiegazione, qualcosa a destra."""
    i = tessera_segno(ico) if ico in SEGNI else icona(ico, 40)
    t = box(testo(titolo, "t", centro=False), testo(sotto, "s", centro=False), v=True, hexpand=True, valign=Gtk.Align.CENTER)
    return box(i, t, coda, spazio=16, classi=["riga"])


def scheda(*righe, **p):
    b = box(v=True, classi=["vetro", "scheda"], **p)
    for i, r in enumerate(righe):
        if i:
            b.append(Gtk.Box(css_classes=["sep"]))
        b.append(r)
    return b


def molla(widget, da, a):
    """Accensione senza rimbalzo, dal valore attuale; con le animazioni spente libadwaita salta alla fine."""
    anim = Adw.SpringAnimation.new(widget, da, a, Adw.SpringParams.new(1.0, 1.0, 180),
                                   Adw.CallbackAnimationTarget.new(widget.set_opacity))
    anim.play()


BASE = """
@define-color accent_bg_color #595fb8;
@define-color accent_fg_color #ffffff;
window.su { font-family: 'Ubuntu Sans', 'Ubuntu', sans-serif; }
window.su button { box-shadow: none; text-shadow: none; }
window.su button:active { transform: scale(.97); }
window.su .btn-u { min-height: 42px; padding: 0 20px; border-radius: 13px; font-weight: 700; font-size: 11.5pt; }
window.su .btn-u.grande { min-height: 50px; padding: 0 30px; border-radius: 14px; font-size: 13pt; }
window.su .btn-u.pri { background: #595fb8; color: #fff; border: 1px solid #ffffff22; }
window.su .btn-u.pri:hover { background: #666cc6; }
window.su .btn-u.rosso { background: #b4455a; color: #fff; border: 1px solid #ffffff22; }
window.su .btn-u:disabled { opacity: .45; }
window.su .tondo { min-width: 28px; min-height: 28px; padding: 0; border-radius: 99px; border: none; font-size: 9pt; }
window.su .quad { min-width: 34px; min-height: 32px; padding: 0; border-radius: 9px; border: none; }
window.su .marca { font-size: 13pt; font-weight: 800; }
window.su .scheda-tab { min-height: 30px; padding: 0 16px; border-radius: 10px; border: none; background: none; font-weight: 700; font-size: 10pt; }
window.su .g { font-size: 34pt; font-weight: 700; letter-spacing: -0.6px; }
window.su .m { font-size: 23pt; font-weight: 700; letter-spacing: -0.3px; }
window.su.stretta .g { font-size: 22pt; }
window.su.stretta .m { font-size: 19pt; }
window.su .sotto { font-size: 12.5pt; }
window.su .firma { font-size: 9pt; }
window.su .vetro { border-radius: 22px; box-shadow: 0 8px 20px rgba(8,4,34,.22); }
window.su .scheda { padding: 4px 22px; }
window.su .riga { min-height: 64px; }
window.su.stretta .scheda { padding: 2px 14px; }
window.su .sep { min-height: 1px; }
window.su .t { font-size: 12pt; font-weight: 700; }
window.su .s { font-size: 10pt; }
window.su .piccolo { font-size: 9pt; }
window.su .ico { min-width: 42px; min-height: 42px; border-radius: 13px; }
window.su .fatto { padding: 14px 18px; min-height: 52px; }
window.su .fatto.attesa { opacity: .45; }
window.su .carta { padding: 8px 16px; min-height: 76px; border-radius: 22px; border: 1px solid; font-weight: 400; }
/* filter: none toglie il velo di libadwaita sui pulsanti spenti: sommato al nostro, «Già installata» non si leggeva */
window.su .carta:disabled { opacity: .72; filter: none; }
window.su .carta:disabled .ai { filter: grayscale(1); }
window.su .tag { font-size: 9pt; font-weight: 700; padding: 1px 8px; border-radius: 99px; }
window.su .chk { min-width: 24px; min-height: 24px; border-radius: 7px; border: 2px solid; }
window.su .chk.on { background: #fff; border-color: #fff; }
window.su.chiaro .chk.on { background: #595fb8; border-color: #595fb8; }
window.su .ai { -gtk-icon-shadow: 0 8px 12px rgba(0,0,0,.35); }
window.su .ai.spenta { filter: grayscale(1) opacity(.35); }
window.su .targa-beta { background: #ffb340; color: #1c1b2e; border-radius: 999px; padding: 1px 5px; font-size: 7pt; font-weight: 800; }
window.su .anello { border-radius: 999px; border: 1px solid; }
window.su .cuore { min-width: 132px; min-height: 132px; border-radius: 999px; color: #fff; background: linear-gradient(150deg, #7d82dc, #4a3a94);
  box-shadow: 0 0 80px rgba(143,140,255,.5), inset 0 1px rgba(255,255,255,.4); }
window.su .cuore label { font-size: 25pt; font-weight: 700; color: #fff; }
window.su .cuore image { color: #fff; }
window.su .barra { min-height: 62px; padding: 0 9px 0 20px; border-radius: 20px; border: 1px solid; font-size: 11pt; }
window.su .tessera { min-height: 138px; padding: 6px; border-radius: 24px; border: 1px solid; font-weight: 400; }
window.su .tessera.scelta { border: 2px solid #a9adff; }
window.su .punto { min-width: 12px; min-height: 12px; border-radius: 99px; background: #ffc457; }
window.su progressbar > trough, window.su progressbar > trough > progress { min-height: 8px; border-radius: 5px; }
window.su .bollo { min-width: 104px; min-height: 104px; border-radius: 999px; background: linear-gradient(150deg, #e5a84c, #8c5424); box-shadow: 0 0 60px rgba(229,168,76,.33); }
window.su .bollo.rosso { background: linear-gradient(150deg, #d9697c, #7d2a49); box-shadow: 0 0 60px rgba(217,105,124,.33); }
window.su .bollo.verde { background: linear-gradient(150deg, #4fbf92, #276b62); box-shadow: 0 0 60px rgba(79,191,146,.33); }
window.su .dettagli { border-radius: 14px; font-size: 9pt; }
window.su .dettagli, window.su .dettagli text { background: rgba(0,0,0,.3); color: #fff; }
"""

# testo, secondario, velatura, bordo, fondo delle barre, sfondo pieno, sfumatura
MODI = {
    "scuro": ("#ffffff", "#cdc8ee", "rgba(255,255,255,.09)", "rgba(255,255,255,.16)", "rgba(20,14,48,.62)", "#221c4d",
              "radial-gradient(circle at 82% 128%, rgba(75,45,130,.95) 0%, rgba(75,45,130,.95) 46%, rgba(178,140,235,.42) 50%, rgba(120,80,190,0) 57%), "
              "radial-gradient(circle at 27% 42%, rgba(98,84,230,.34), rgba(98,84,230,0) 17%), "
              "linear-gradient(115deg, #34348d, #29256a 45%, #1b1540)"),
    "chiaro": ("#201a44", "#59527f", "rgba(255,255,255,.72)", "rgba(59,47,128,.14)", "rgba(255,255,255,.82)", "#e9e6fb",
               "radial-gradient(circle at 82% 128%, rgba(205,196,246,.95) 0%, rgba(205,196,246,.95) 46%, rgba(255,255,255,.7) 50%, rgba(255,255,255,0) 57%), "
               "linear-gradient(135deg, #f1eefe, #dfdaf8)"),
}


def css():
    out, modi = BASE, MODI
    if ATTIVO:  # stile UbuOS: superfici piene con i colori del tema, niente sfumature viola
        c = ATTIVO[1]
        a = c["light"]["accent-bg"]
        modi = {m: (k["window-fg"], f"alpha({k['window-fg']}, .8)", k["card-bg"], f"alpha({k['window-fg']}, .14)",
                    k["sidebar-bg"], k["window-bg"], "none") for m, k in (("scuro", c["dark"]), ("chiaro", c["light"]))}
    for modo, (fg, fg2, velo, bordo, barra, base, immagine) in modi.items():
        w = f"window.su.{modo}"
        out += f"""
{w}.background {{ color: {fg}; background-color: {base}; background-image: {immagine}; }}
{w} .s, {w} .sotto, {w} .firma, {w} .piccolo, {w} .scheda-tab, {w} .barra {{ color: {fg2}; }}
{w} .barra .forte {{ color: {fg}; font-weight: 700; }}
{w} .vetro, {w} .carta, {w} .tessera {{ background-color: {velo}; border: 1px solid {bordo}; color: {fg}; }}
{w} .tessera.scelta {{ border: 2px solid #a9adff; }}
{w} .carta:hover:not(:disabled), {w} .tessera:hover {{ background-color: {bordo}; }}
{w} .barra {{ background-color: {barra}; border-color: {bordo}; }}
{w} .btn-u:not(.pri):not(.rosso), {w} .tondo, {w} .quad, {w} .ico, {w} .tag, {w} .scheda-tab:checked {{ background-color: {f"alpha({fg}, .12)" if ATTIVO else velo if modo == 'scuro' else 'rgba(89,95,184,.14)'}; color: {fg}; }}
{w} .btn-u:not(.pri):not(.rosso):hover, {w} .tondo:hover, {w} .quad:hover {{ background-color: {bordo}; }}
{w} .sep, {w} .anello {{ border-color: {bordo}; }}
{w} .sep {{ background-color: {bordo}; }}
{w} .chk:not(.on) {{ border-color: {fg2}; }}
"""
    out += """
window.su.scuro .tag.ok { background-color: rgba(52,168,115,.28); color: #a5f0cb; }
window.su.scuro .tag.att { background-color: rgba(224,165,59,.28); color: #ffdc9c; }
window.su.chiaro .tag.ok { background-color: rgba(52,168,115,.2); color: #14603f; }
window.su.chiaro .tag.att { background-color: rgba(224,165,59,.25); color: #7a4d00; }
window.su.contrasto.background { background-image: none; }
/* barra del titolo dei dialoghi: lascia il fondo viola del corpo (col Vetro il fondo di sistema è semitrasparente e vira al verde) */
window.su headerbar { background: none; box-shadow: none; }
window.su.contrasto .vetro, window.su.contrasto .carta, window.su.contrasto .tessera, window.su.contrasto .barra { border: 1px solid currentColor; }
"""
    if not ATTIVO:
        return out
    # via i viola scritti a mano, poi ciò che cambia tra chiaro e scuro
    for vecchio, nuovo in (("#595fb8", a), ("#666cc6", f"shade({a}, 1.1)"), ("#7d82dc", f"shade({a}, 1.25)"),
                           ("#4a3a94", f"shade({a}, .85)"), ("#a9adff", c["dark"]["accent"])):
        out = out.replace(vecchio, nuovo)
    out = re.sub(r"rgba\(143,140,255,([.\d]+)\)", rf"alpha({a}, \1)", out).replace("rgba(8,4,34,", "rgba(0,0,0,")
    for modo, k in (("scuro", c["dark"]), ("chiaro", c["light"])):
        w = f"window.su.{modo}"
        out += f"""
{w} .tessera.scelta {{ border-color: {k["accent"]}; }}
{w} progressbar > trough > progress {{ background-color: {k["accent"]}; }}
"""
    return out


def installa(win):
    prov = Gtk.CssProvider()
    prov.load_from_data(css().encode())
    # sopra il gtk.css dell'utente (il Vetro colora window.background di tutte le app)
    Gtk.StyleContext.add_provider_for_display(win.get_display(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    sm = Adw.StyleManager.get_default()
    win.add_css_class("su")

    def aggiorna(*_a):
        for nome, on in (("scuro", sm.get_dark()), ("chiaro", not sm.get_dark()), ("contrasto", sm.get_high_contrast())):
            (win.add_css_class if on else win.remove_css_class)(nome)

    sm.connect("notify::dark", aggiorna)
    sm.connect("notify::high-contrast", aggiorna)
    aggiorna()
