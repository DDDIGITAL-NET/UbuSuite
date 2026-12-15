# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stile «Vetro» di UbuOS, incorporato (preso da UbuCleaner): non serve UbuOS né il Centro.

Lo sfondo è un'immagine fissa (data/bg-*.jpg), quindi il vetro è la stessa immagine già sfocata
(data/glass-*.jpg) ritagliata nel riquadro: GTK 4.14 non ha backdrop-filter. Le regole sono doppie
(.ubu-dark / .ubu-light) e con l'alto contrasto il vetro sparisce.
Le misure in pt sono i px del disegno × 0,75: così seguono il «testo grande» di GNOME.
"""
import json
import os
import re
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gsk, Gtk, Pango  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"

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


def tinta(viola, chiaro_scuro):
    """Il colore del disegno (usato nelle immagini SVG), o il testo del tema UbuOS scelto."""
    return ATTIVO[1][chiaro_scuro]["window-fg"] if ATTIVO else viola


def _tema(out):
    """Toglie ogni viola dal CSS: al suo posto i colori del tema UbuOS, chiaro e scuro."""
    light, dark = ATTIVO[1]["light"], ATTIVO[1]["dark"]
    a, fg = light["accent-bg"], light["window-fg"]
    mezzo = ATTIVO[1][theme()]["accent"]  # @define-color è unico: install() lo ricarica al cambio chiaro/scuro
    out = out.replace("@define-color accent_color #a9adff", f"@define-color accent_color {mezzo}")
    rgb = {"13,9,32": dark["sidebar-bg"], "42,31,90": fg, "28,26,102": "#000000", "5,2,20": "#000000"}
    out = re.sub(r"rgba\((13,9,32|42,31,90|28,26,102|5,2,20),(\.\d+)\)", lambda m: f"alpha({rgb[m[1]]}, {m[2]})", out)
    for viola, nuovo in (("#14102a", dark["window-bg"]), ("#1b1638", dark["window-bg"]), ("#e9e6f5", light["window-bg"]),
                         ("#332c63", dark["card-bg"]), ("#595fb8", a), ("#7a7fe0", a), ("#666cc6", f"shade({a}, 1.1)"),
                         ("#a9adff", dark["accent"]), ("#9a96ae", "#929292"), ("#1d1838", fg),
                         ("#4a4468", f"alpha({fg}, .85)"), ("#dcd8ee", f"alpha({dark['window-fg']}, .85)")):
        out = out.replace(viola, nuovo)
    for mode, k in (("ubu-dark", dark), ("ubu-light", light)):
        w = f"window.uc.{mode}"
        out += f"""
{w} {{ color: {k["window-fg"]}; }}
{w}:not(.uc-contrast) .uc-glass {{ background-image: none; background-color: {k["card-bg"]}; }}
{w} button.uc-tile.sel {{ border-color: {k["accent"]}; }}
"""
    return out


def follow_theme(widget, fn):
    """Chiama fn() al cambio chiaro/scuro finché il widget è in vista (niente collegamenti che restano appesi)."""
    sm = Adw.StyleManager.get_default()
    ids = []

    def mapped(*_a):
        ids.append(sm.connect("notify::dark", lambda *_b: fn()))
        fn()

    def unmapped(*_a):
        while ids:
            sm.disconnect(ids.pop())

    widget.connect("map", mapped)
    widget.connect("unmap", unmapped)


def art(svg, size, view="0 0 24 24", color=None):
    """Disegno in SVG; `currentColor` segue il testo del tema (chiaro/scuro), o la coppia color=(scuro, chiaro)."""
    image = Gtk.Image(pixel_size=size, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER,
                      accessible_role=Gtk.AccessibleRole.PRESENTATION)
    dark, light = color or ("#ffffff", "#1d1838")

    def paint():
        src = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size * 2}" height="{size * 2}" viewBox="{view}">{svg}</svg>'
               .replace("currentColor", tinta(dark if theme() == "dark" else light, theme())))
        image.set_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(src.encode())))

    follow_theme(image, paint)
    paint()
    return image


_textures = {}


def texture(name):
    if name not in _textures:
        _textures[name] = Gdk.Texture.new_from_filename(str(DATA / name))
    return _textures[name]


def theme():
    return "dark" if Adw.StyleManager.get_default().get_dark() else "light"


def cover(snapshot, name, w, h):
    """Disegna l'immagine come «background-size: cover; background-position: 50%» in un riquadro w×h."""
    if ATTIVO and name.startswith(("bg-", "glass-")):
        return  # con un altro stile le superfici sono piene, del colore del tema
    tex = texture(name)
    k = max(w / tex.get_width(), h / tex.get_height())
    tw, th = tex.get_width() * k, tex.get_height() * k
    snapshot.append_texture(tex, Graphene.Rect().init((w - tw) / 2, (h - th) / 2, tw, th))


class Background(Gtk.Widget):
    def __init__(self):
        super().__init__(can_target=False, hexpand=True, vexpand=True)
        follow_theme(self, self.queue_draw)

    def do_snapshot(self, snapshot):
        cover(snapshot, f"bg-{theme()}.jpg", self.get_width(), self.get_height())


class Glass(Gtk.Box):
    """Riquadro di vetro: sotto, il pezzo di sfondo sfocato che gli corrisponde; sopra, il riquadro CSS
    (`self.body`) con velatura, bordo e ombra."""

    def __init__(self, *classes, spacing=0, **props):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, **props)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, hexpand=True,
                            css_classes=["uc-glass", *classes])
        self.append(self.body)
        follow_theme(self, self.queue_draw)

    def do_snapshot(self, snapshot):
        root = self.get_root()
        if root is not None and not Adw.StyleManager.get_default().get_high_contrast():
            ok, p = self.compute_point(root, Graphene.Point().init(0, 0))
            if ok:
                radius = 24
                clip = Gsk.RoundedRect()
                clip.init_from_rect(Graphene.Rect().init(0, 0, self.get_width(), self.get_height()), radius)
                snapshot.push_rounded_clip(clip)
                snapshot.save()
                snapshot.translate(Graphene.Point().init(-p.x, -p.y))
                cover(snapshot, f"glass-{theme()}.jpg", root.get_width(), root.get_height())
                snapshot.restore()
                snapshot.pop()
        self.snapshot_child(self.body, snapshot)


def label(text, *classes, xalign=0.5, wrap=False, ellipsize=False):
    lb = Gtk.Label(label=text, xalign=xalign, wrap=wrap, css_classes=list(classes),
                   justify=Gtk.Justification.CENTER if xalign == .5 else Gtk.Justification.LEFT)
    if ellipsize:
        lb.set_ellipsize(Pango.EllipsizeMode.END)
    return lb


def button(text, *classes, **props):
    b = Gtk.Button(label=text, valign=Gtk.Align.CENTER, **props)
    for c in ("uc-btn", *classes):
        b.add_css_class(c)
    return b


def header(icon, title, names, gear):
    """Testata compatta: tasti finestra a sinistra, icona e nome al centro, ingranaggio a destra.
    names = (chiudi, riduci, ingrandisci), già tradotti."""
    bar = Gtk.CenterBox(margin_top=10, margin_start=14, margin_end=14)
    dots = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
    for text, action, name in zip(("✕", "–", "□"), ("window.close", "window.minimize", "window.toggle-maximized"), names):
        b = Gtk.Button(label=text, action_name=action, tooltip_text=name, css_classes=["uc-dot"])
        b.update_property([Gtk.AccessibleProperty.LABEL], [name])
        dots.append(b)
    mid = Gtk.Box(spacing=8, margin_start=6, margin_end=6)
    image = Gtk.Image(icon_name=icon.removesuffix(".svg"), pixel_size=24)
    mid.append(image)
    mid.append(label(title, "uc-h1"))
    bar.set_start_widget(dots)
    bar.set_center_widget(mid)
    bar.set_end_widget(gear)
    handle = Gtk.WindowHandle(child=bar)
    handle.icon = image
    return handle


def segmented(names, selected, on_change, *classes, label_for_reader=None):
    """Scelta a pastiglie: una sola attiva; on_change(indice)."""
    box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER, css_classes=list(classes))
    box.buttons = []
    for n, name in enumerate(names):
        b = Gtk.ToggleButton(label=name, css_classes=["uc-seg"], active=n == selected,
                             group=box.buttons[0] if box.buttons else None)
        b.connect("toggled", lambda b, n=n: b.get_active() and on_change(n))
        box.buttons.append(b)
        box.append(b)
    if label_for_reader:
        box.update_property([Gtk.AccessibleProperty.LABEL], [label_for_reader])
    return box


def card(*rows, **props):
    """Riquadro di vetro con righe libadwaita; le righe stanno in `.list`."""
    glass = Glass("uc-list", **props)
    glass.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["uc-rows"])
    for r in rows:
        glass.list.append(r)
    glass.body.append(glass.list)
    return glass


# ------------------------------------------------------------------ tre misure: stretta, normale, grande
_CLAMPS = []  # (clamp, larghezza normale, riquadro con i margini, è il contenuto di una pagina)


def remember(win, app, name="window.json"):
    """La finestra riapre con la misura e lo stato di prima. Da chiamare prima degli altri close-request."""
    path = Path(GLib.get_user_config_dir()) / app / name
    try:
        s = json.loads(path.read_text())
        win.set_default_size(s["w"], s["h"])
        if s["max"]:
            win.maximize()
        if s["full"]:
            win.fullscreen()
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        pass  # prima apertura o file rovinato: misura di default

    def save(*_a):
        w, h = win.get_default_size()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"w": w, "h": h, "max": win.is_maximized(), "full": win.is_fullscreen()}))
        except OSError:
            pass
        return False

    win.connect("close-request", save)
    # Ctrl+Q / app.quit non emette né close-request né unrealize: resta lo shutdown dell'app
    win.get_application().connect("shutdown", lambda *_a: win.get_realized() and save())


_DPI = []  # DPI di prima dello zoom: uno per processo, così non si moltiplica mai


def _zoom(on):
    st = Gtk.Settings.get_default()
    if on and not _DPI:
        _DPI.append(st.props.gtk_xft_dpi)
        st.props.gtk_xft_dpi = (_DPI[0] if _DPI[0] > 0 else 96 * 1024) * 3 // 2
    elif not on and _DPI:
        st.props.gtk_xft_dpi = _DPI.pop()


def sizes(win, head, on_narrow=None, on_wide=None):
    """Stretta (fino a 600sp), normale, grande (da 1800×1100 px: colonna 1680, testo ×1,5, icona 36)."""
    def narrow(on):
        (win.add_css_class if on else win.remove_css_class)("uc-narrow")
        head.icon.set_pixel_size(24)
        for _clamp, _w, box, _page in _CLAMPS:
            box.set_margin_start(12 if on else 18)
            box.set_margin_end(12 if on else 18)
        if on_narrow:
            on_narrow(on)

    def wide(on):
        _zoom(on)
        (win.add_css_class if on else win.remove_css_class)("uc-wide")
        head.icon.set_pixel_size(36 if on else 24)
        for clamp, width, _box, is_page in _CLAMPS:
            size = 1680 + width - 720 if on else width
            clamp.set_unit(Adw.LengthUnit.PX if on else Adw.LengthUnit.SP)  # in grande lo zoom non allarga la colonna
            clamp.set_maximum_size(size)
            clamp.set_tightening_threshold(size)
            if is_page:
                clamp.set_valign(Gtk.Align.CENTER if on else Gtk.Align.FILL)
        if on_wide:
            on_wide(on)

    _zoom(False)  # una finestra nuova parte dal testo normale
    # «grande» per ultimo (vince l'ultimo che corrisponde) e in px: lo zoom del testo cambierebbe il valore di sp
    for condition, fn in (("max-width: 600sp", narrow), ("min-width: 1800px and min-height: 1100px", wide)):
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(condition))
        bp.connect("apply", lambda *_a, fn=fn: fn(True))
        bp.connect("unapply", lambda *_a, fn=fn: fn(False))
        win.add_breakpoint(bp)
    return narrow, wide


def page(*children, maxw=720):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=16, margin_bottom=12,
                  margin_start=18, margin_end=18)
    for c in children:
        box.append(c)
    clamp = Adw.Clamp(maximum_size=maxw, tightening_threshold=maxw, child=box, hexpand=True)
    _CLAMPS.append((clamp, maxw, box, True))
    return Gtk.ScrolledWindow(child=clamp, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)


class Code(Gtk.Overlay):
    """Codice a caselle: sopra c'è un campo di testo invisibile, che resta il vero widget (tastiera, incolla,
    lettore di schermo). Il codice può essere più lungo di 6: le caselle crescono fino a 8."""

    def __init__(self, name, text=""):
        super().__init__(halign=Gtk.Align.CENTER, css_classes=["uc-code"])
        self.boxes = Gtk.Box(spacing=8)
        self.set_child(self.boxes)
        self.entry = Gtk.Entry(visibility=False, opacity=0, input_purpose=Gtk.InputPurpose.PASSWORD, width_chars=1,
                               max_width_chars=1, tooltip_text=name)
        self.entry.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.entry.connect("changed", lambda *_a: self.draw())
        self.add_overlay(self.entry)
        self.entry.set_text(text)
        self.draw()

    def draw(self):
        n = len(self.entry.get_text())
        while (c := self.boxes.get_first_child()):
            self.boxes.remove(c)
        for i in range(max(6, min(n, 8))):
            box = label("•", "uc-digit", *([] if i < n else ["empty"]))
            box.update_state([Gtk.AccessibleState.HIDDEN], [True])
            self.boxes.append(box)


def link_card(me, mac, action):
    """Scheda del collegamento: questo computer, la linea con stato e comando, il Mac. me = (nome, dettaglio)."""
    glass = Glass("uc-list", "uc-link")
    row = Gtk.Box(spacing=8)
    glass.body.append(row)

    def side(picture, name, sub):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER, css_classes=["uc-pc"])
        box.append(picture)
        box.append(label(name, "uc-t2", wrap=True))
        lb = label(sub, "uc-s", ellipsize=True)
        lb.set_max_width_chars(14)
        box.append(lb)
        return box, lb

    wire = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True, valign=Gtk.Align.CENTER)
    glass.title = label("", "uc-state", wrap=True)
    glass.line = Gtk.Box(css_classes=["uc-line"])
    glass.sub = label("", "uc-s", wrap=True)
    action.set_halign(Gtk.Align.CENTER)
    for w in (glass.title, glass.line, glass.sub, action):
        wire.append(w)
    left, _sub = side(art(OWL, 54, "0 0 16 16"), *me)
    right, glass.mac = side(art(MONITOR, 54), mac, "")
    for w in (left, wire, right):
        row.append(w)

    def update(title, sub, on, mac_sub):
        (glass.line.add_css_class if on else glass.line.remove_css_class)("on")
        glass.title.set_label(title)
        glass.sub.set_label(sub)
        glass.mac.set_label(mac_sub)
        glass.mac.set_tooltip_text(mac_sub)
    glass.update = update
    return glass


# gufo ufficiale di UbuOS (variante A, simbolico), CC BY-SA 4.0
OWL = ('<path fill="currentColor" fill-rule="evenodd" d="M2 6.5L1.00 1.80L2.40 3.00L2.80 0.80L4.80 3.80L11.2 3.8L13.20 0.80L13.60 3.00L15.00 1.80L14.00 6.50Q15.2 9 14.6 11.5Q13.4 15 8 15Q2.6 15 1.4 11.5Q.8 9 2 6.5ZM5.3 6.0A2.4 2.4 0 1 0 5.3 10.8A2.4 2.4 0 1 0 5.3 6.0ZM10.7 6.0A2.4 2.4 0 1 0 10.7 10.8A2.4 2.4 0 1 0 10.7 6.0ZM5.3 7.300000000000001A1.1 1.1 0 1 0 5.3 9.5A1.1 1.1 0 1 0 5.3 7.300000000000001ZM10.7 7.300000000000001A1.1 1.1 0 1 0 10.7 9.5A1.1 1.1 0 1 0 10.7 7.300000000000001ZM8 9.8L9.08 11Q8 12.3 6.92 11Z"/>')
MONITOR = ('<g fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round">'
           '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/></g>')
# le due illustrazioni di «Spento» (96×52, centrate in un quadrato)
ART_VIEW = "0 -22 96 96"
ART_BEAM = ('<g fill="none" stroke="currentColor" stroke-width="2"><rect x="10" y="4" width="62" height="40" rx="6"/>'
            '<path d="M10 14h62"/><path d="M62 24l10 6-10 6M74 24l10 6-10 6" stroke="#f08a4b"/></g>')
ART_FLOW = ('<g fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="8" width="40" height="30" rx="5"/>'
            '<rect x="52" y="8" width="40" height="30" rx="5"/></g><path d="M34 18l22 8-10 3-3 10z" fill="#f08a4b"/>')


def signature():
    """Firma discreta in fondo alla finestra. Il motto è uguale in tutte le lingue."""
    owl = art(OWL, 24, "0 0 16 16", ("#dcd8ee", "#4a4468"))
    box = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER, margin_top=10, margin_bottom=14, opacity=.85)
    box.append(owl)
    box.append(label("Wise by Design.", "uc-s", "uc-sign"))
    return box


def column(*children):
    """Sfondo e, sopra, le parti della finestra una sotto l'altra."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for c in children:
        box.append(c)
    box.append(signature())
    root = Gtk.Overlay(child=Background())
    root.add_overlay(box)
    root.set_measure_overlay(box, True)
    return root


BASE = """
window.uc.background { background-color: #14102a; font-family: "Ubuntu Sans", Ubuntu, Cantarell, sans-serif; }
window.uc.ubu-light.background { background-color: #e9e6f5; }
window.uc label.uc-h1 { font-size: 11.5pt; font-weight: 700; }
window.uc button.uc-dot { min-width: 28px; min-height: 28px; padding: 0; border-radius: 999px; font-size: 9pt; font-weight: 600; }
window.uc button.uc-gear { min-width: 32px; min-height: 32px; padding: 0; border-radius: 9px; box-shadow: none; }
window.uc button.uc-seg { font-size: 10pt; font-weight: 600; min-height: 0; padding: 6px 12px; border-radius: 11px; background: none; box-shadow: none; }
window.uc .uc-tabs button.uc-seg { font-size: 11pt; padding: 6px 18px; }
window.uc .uc-mode { padding: 4px; border-radius: 16px; border: 1px solid rgba(255,255,255,.2); background-color: rgba(13,9,32,.42); }
window.uc.ubu-light .uc-mode { background-color: rgba(255,255,255,.55); border-color: rgba(42,31,90,.15); }
window.uc .uc-mode button.uc-seg { min-width: 68px; }
window.uc.uc-narrow .uc-mode button.uc-seg { min-width: 48px; }
window.uc.ubu-dark .uc-mode button.uc-seg:checked, window.uc.ubu-light .uc-mode button.uc-seg:checked { background-color: #595fb8; color: #fff; }
window.uc label.uc-t2 { font-weight: 700; }
window.uc list.uc-rows > row.uc-caprow { min-height: 0; padding: 10px 12px 4px 12px; }
window.uc button.uc-btn { min-height: 34px; padding: 0 16px; border-radius: 11px; font-size: 10.5pt; font-weight: 700; box-shadow: none; }
window.uc button.uc-big { min-height: 50px; padding: 0 32px; border-radius: 14px; font-size: 13pt; }
window.uc button.uc-pri { background-color: #595fb8; color: #fff; box-shadow: 0 8px 22px rgba(28,26,102,.33), inset 0 1px rgba(255,255,255,.25); }
window.uc button.uc-pri:hover { background-color: #666cc6; }
window.uc button.uc-pri:disabled { opacity: .5; }
window.uc button.uc-btn:active, window.uc button.uc-seg:active, window.uc button.uc-dot:active, window.uc button.uc-screen:active { transform: scale(.97); }
window.uc .uc-glass { border-radius: 24px; border: 1px solid rgba(255,255,255,.17); border-top-color: rgba(255,255,255,.4);
  box-shadow: 0 24px 60px rgba(5,2,20,.4), 0 4px 14px rgba(0,0,0,.2); }
window.uc .uc-list { padding: 6px 10px; }
window.uc list.uc-rows { background: none; }
window.uc list.uc-rows > row { background: none; box-shadow: none; border-radius: 0; min-height: 48px; }
window.uc label.uc-t { font-size: 13pt; font-weight: 700; }
window.uc label.uc-s { font-size: 10pt; font-weight: 400; }
window.uc label.uc-cap { font-size: 9pt; font-weight: 700; }
window.uc label.uc-sign { font-size: 12pt; font-weight: 600; }
window.uc .uc-led { min-width: 6px; min-height: 6px; border-radius: 99px; }
window.uc .uc-led.on { background-color: #5fe0a0; }
window.uc .uc-pad { padding: 14px 16px; }
window.uc .uc-pick { padding: 22px 16px; }
window.uc .uc-art { margin: -22px 0; }
window.uc .uc-pc { min-width: 104px; }
window.uc.uc-narrow .uc-pc { min-width: 88px; }
window.uc.uc-narrow .uc-pc image { -gtk-icon-size: 32px; }
window.uc label.uc-state { font-size: 13pt; font-weight: 700; }
window.uc .uc-line { min-height: 0; border-top: 3px dashed alpha(currentColor, .15); }
window.uc .uc-line.on { border-top: 3px solid #5fe0a0; }
window.uc label.uc-digit { min-width: 42px; min-height: 52px; border-radius: 12px; font-size: 18pt; font-weight: 700; }
window.uc label.uc-digit.empty { color: alpha(currentColor, .4); }
window.uc.uc-narrow label.uc-digit { min-width: 30px; min-height: 42px; }
window.uc .uc-code:focus-within label.uc-digit { box-shadow: inset 0 0 0 2px #7a7fe0; }
window.uc button.uc-screen { min-height: 0; padding: 0 4px; border-radius: 12px; font-weight: 700; box-shadow: none; }
window.uc label.uc-me { border-radius: 12px; font-weight: 700; background-color: #595fb8; color: #fff; padding: 0 4px; }
window.uc .uc-deck { border-radius: 22px; padding: 12px; background-color: rgba(13,9,32,.42); }
window.uc button.uc-tile { min-width: 100px; min-height: 72px; padding: 4px 4px; border-radius: 14px; box-shadow: none; font-weight: 600; border: 1px solid transparent; }
window.uc button.uc-tile.sel { border: 2px solid #a9adff; }
window.uc button.uc-tile label { font-size: 9.5pt; }
window.uc button.uc-lib { background: none; box-shadow: none; padding: 6px 2px; border-radius: 14px; font-weight: normal; }
window.uc button.uc-lib label { font-size: 9pt; }
window.uc flowbox.uc-flow > flowboxchild { padding: 2px; }
window.uc.uc-narrow button.uc-tile { min-width: 40px; min-height: 66px; padding: 2px 0; }
window.uc.ubu-light .uc-deck { background-color: rgba(255,255,255,.45); }
window.uc.uc-narrow .uc-deck { padding: 2px; }
window.uc.uc-narrow .uc-tabs button.uc-seg { padding: 6px 10px; }
window.uc button.uc-accent { min-width: 26px; min-height: 26px; padding: 0; border-radius: 99px; border: 2px solid transparent; box-shadow: none; }
window.uc button.uc-accent.cur { border-color: #fff; }
window.uc.ubu-light button.uc-accent.cur { border-color: #1d1838; }
window.uc .uc-qr { background-color: #fff; border-radius: 14px; padding: 10px; }
window.uc label.uc-pin { font-size: 18pt; font-weight: 700; letter-spacing: 2px; font-feature-settings: "tnum"; }
window.uc label.uc-num { min-width: 22px; min-height: 22px; border-radius: 99px; font-size: 9pt; font-weight: 700; }
window.uc popover > contents { border-radius: 16px; padding: 10px; }
window.uc popover > contents, window.uc popover > arrow { background-color: #332c63; color: #fff; }
window.uc.ubu-light popover > contents, window.uc.ubu-light popover > arrow { background-color: #fff; color: #1d1838; }
@define-color accent_bg_color #7a7fe0;
@define-color accent_fg_color #ffffff;
@define-color accent_color #a9adff;
"""

# (testo, testo secondario, linea, tasto, velatura del vetro)
_MODES = {
    "ubu-dark": ("#ffffff", "#dcd8ee", "rgba(255,255,255,.12)", "rgba(255,255,255,.15)",
                 "linear-gradient(160deg, rgba(255,255,255,.14), rgba(255,255,255,.05) 55%, rgba(255,255,255,.08))"),
    "ubu-light": ("#1d1838", "#4a4468", "rgba(42,31,90,.11)", "rgba(42,31,90,.09)",
                  "linear-gradient(160deg, rgba(255,255,255,.85), rgba(255,255,255,.65) 55%, rgba(255,255,255,.75))"),
}


def css():
    out = BASE
    for mode, (fg, fg2, line, key, glass) in _MODES.items():
        w = f"window.uc.{mode}"
        out += f"""
{w} {{ color: {fg}; }}
{w} label.uc-s, {w} label.uc-cap, {w} button.uc-seg {{ color: {fg2}; }}
{w} button.uc-dot, {w} button.uc-gear, {w} label.uc-digit, {w} button.uc-screen, {w} button.uc-lib.open, {w} button.uc-btn:not(.uc-pri), {w} button.uc-seg:checked,
{w} button.uc-tile, {w} label.uc-num {{ background-color: {key}; color: {fg}; box-shadow: none; }}
{w} button.uc-seg:hover:not(:checked), {w} button.uc-lib:hover {{ background-color: {line}; }}
{w} button.uc-tile:hover {{ background-color: {key}; }}
{w} button.uc-tile.empty {{ background-color: transparent; border: 1px dashed {key}; }}
{w} button.uc-btn.destructive-action {{ color: {"#ffb4b4" if mode == "ubu-dark" else "#a1121f"}; }}
{w} .uc-glass {{ background-image: {glass}; background-color: transparent; }}
{w} list.uc-rows > row + row {{ border-top: 1px solid {line}; }}
"""
    # alto contrasto: niente vetro, superfici piene con un bordo netto
    for mode, solid in (("ubu-dark", "#1b1638"), ("ubu-light", "#ffffff")):
        w = f"window.uc.{mode}.uc-contrast"
        out += (f"\n{w} .uc-glass "
                f"{{ background-image: none; background-color: {solid}; border: 1px solid currentColor; }}"
                f"\n{w} .uc-line:not(.on) {{ border-top-color: currentColor; }}"
                f"\n{w} label.uc-digit, {w} button.uc-screen {{ border: 1px solid currentColor; }}")
    return _tema(out) if ATTIVO else out


def install(win):
    """CSS a priorità appena sopra quella dell'utente (il gtk.css del Vetro colora window.background di tutte le
    app) e classi chiaro/scuro/alto contrasto sulla finestra, aggiornate in tempo reale."""
    prov = Gtk.CssProvider()
    prov.load_from_data(css().encode())
    Gtk.StyleContext.add_provider_for_display(win.get_display(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    sm = Adw.StyleManager.get_default()
    win.add_css_class("uc")

    def update(*_a):
        for name, on in (("ubu-dark", sm.get_dark()), ("ubu-light", not sm.get_dark()),
                         ("uc-contrast", sm.get_high_contrast())):
            (win.add_css_class if on else win.remove_css_class)(name)
        if ATTIVO:
            prov.load_from_data(css().encode())
        win.queue_draw()

    sm.connect("notify::dark", update)
    sm.connect("notify::high-contrast", update)
    update()
