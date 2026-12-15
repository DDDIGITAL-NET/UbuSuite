# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pagina di UbuFlow (collegamento, disposizione, abbinamento, permessi), come «Beam on Mac» del Centro.
Qui solo widget e collegamento al socket; la logica è in flow.py. Il backend si può sostituire nei test."""
import threading
import time

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, GLib, Graphene, Gsk, Gtk  # noqa: E402

from . import flow as fl, stile  # noqa: E402
from .i18n import _  # noqa: E402


class FlowBackend:
    """Tutto quello che tocca sistema, systemd e socket del motore."""

    def load_mode(self):
        return fl.load_mode()

    def save_mode(self, mode):
        fl.save_mode(mode)

    def exe(self):
        return fl.lan_mouse_exe()

    def start(self, exe):
        return fl.start_mouse(exe)

    def stop(self):
        # servizio mai scritto: «disable» fallirebbe e non c'è nulla da disabilitare
        return (fl.stop_mouse() or not fl.unit_path().exists()) and fl.wait_stopped()

    def firewall_on(self):
        return fl.firewall_on()

    def firewall_allow(self, host, port):
        return fl.firewall_allow(host, port)

    def service_state(self):
        return fl.service_state()

    def link(self):
        return fl.Link()


def row(title, subtitle='', end=()):
    r = Adw.ActionRow(title=title, subtitle=subtitle, use_markup=False, subtitle_lines=0)
    for w in end:
        r.add_suffix(w)
    return r


def caption(text):
    return Gtk.ListBoxRow(child=stile.label(text, 'uc-cap', xalign=0, wrap=True), activatable=False, focusable=False,
                          css_classes=['uc-caprow'])


def dot(state):
    text, cls = {'granted': (_('Granted'), 'success'), 'pending': (_('Waiting for your answer'), 'warning'),
                 'denied': (_('Denied'), 'error'), 'unknown': (_('To be granted'), 'warning')}[state]
    box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
    box.append(Gtk.Label(label='●', css_classes=[cls]))
    box.append(Gtk.Label(label=text, css_classes=['uc-s']))
    return box


class Desk(Gtk.Widget):
    """Disposizione degli schermi: il Mac si trascina e si aggancia a un lato; con la tastiera, le frecce."""
    H, GAP = 72, 6
    ARROWS = {Gdk.KEY_Left: 'left', Gdk.KEY_Right: 'right', Gdk.KEY_Up: 'top', Gdk.KEY_Down: 'bottom'}

    def __init__(self, choose):
        super().__init__(hexpand=True)
        self.choose, self.side, self.drag, self.grabbed = choose, 'left', (0, 0), False
        self.me = stile.label(_('This computer'), 'uc-me', wrap=True)
        self.mac = Gtk.Button(label='Mac', css_classes=['uc-screen'])
        self.me.set_parent(self)
        self.mac.set_parent(self)
        keys = Gtk.EventControllerKey()
        keys.connect('key-pressed', self.on_key)
        self.mac.add_controller(keys)
        drag = Gtk.GestureDrag(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        drag.connect('drag-begin', self.on_begin)
        drag.connect('drag-update', self.on_update)
        drag.connect('drag-end', self.on_end)
        self.add_controller(drag)
        self.set_side('left')

    def set_side(self, side):
        self.side = side
        name = _('Mac: {}. Move it with the arrow keys.').format(_(dict(fl.POSITIONS)[side]))
        self.mac.set_tooltip_text(name)
        self.mac.update_property([Gtk.AccessibleProperty.LABEL], [name])
        self.queue_allocate()

    def pick_side(self, side):
        if side != self.side:
            self.set_side(side)
            self.choose(side)

    def on_key(self, _c, key, _code, _state):
        if key not in self.ARROWS:
            return False
        self.pick_side(self.ARROWS[key])
        return True

    def places(self, width):
        """(larghezza di uno schermo, posto di questo computer, posto del Mac)."""
        w = min(190, (width - 2 * self.GAP) // 3)
        x, low = (width - w) // 2, self.H + self.GAP
        y = {'top': low, 'bottom': 0}.get(self.side, low // 2)
        step = w + self.GAP
        mac = {'left': (x - step, y), 'right': (x + step, y), 'top': (x, 0), 'bottom': (x, low)}[self.side]
        return w, (x, y), mac

    def do_measure(self, orientation, _for_size):
        size = (240, 240) if orientation == Gtk.Orientation.HORIZONTAL else (2 * self.H + self.GAP,) * 2
        return (*size, -1, -1)

    def do_size_allocate(self, width, _height, _baseline):
        w, me, mac = self.places(width)
        for child, (x, y) in ((self.me, me), (self.mac, (mac[0] + self.drag[0], mac[1] + self.drag[1]))):
            child.measure(Gtk.Orientation.HORIZONTAL, -1)
            child.allocate(w, self.H, -1, Gsk.Transform().translate(Graphene.Point().init(x, y)))

    def on_begin(self, _g, px, py):
        w, _me, (x, y) = self.places(self.get_width())
        self.grabbed = x <= px <= x + w and y <= py <= y + self.H

    def on_update(self, gesture, dx, dy):
        if self.grabbed and abs(dx) + abs(dy) > 6:
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            self.drag = (dx, dy)
            self.queue_allocate()

    def on_end(self, _g, _dx, _dy):
        dx, dy = self.drag
        self.drag = (0, 0)
        if dx or dy:
            w, (x, y), (mx, my) = self.places(self.get_width())
            rx, ry = (mx + dx - x) / w, (my + dy - y) / self.H
            self.pick_side(('left' if rx < 0 else 'right') if abs(rx) > abs(ry) else ('top' if ry < 0 else 'bottom'))
        self.queue_allocate()


class Flow:
    def __init__(self, backend, host, address_row, toast, changed, stopped, head):
        """host() -> indirizzo salvato; changed() aggiorna la scheda del collegamento (head);
        stopped() = il motore si è chiuso."""
        self.backend, self.host = backend, host
        self.toast, self.changed, self.stopped = toast, changed, stopped
        self.fst, self.link, self.gen, self.on = fl.new_state(), None, 0, False
        self.asked = {'capture': False, 'emulation': False}   # permessi chiesti con un clic, mai da soli
        self.creating, self.refresh_id, self.fp_row = False, 0, None
        self.allowed = set()   # regole aggiunte da qui: la scheda si ridisegna e il pulsante lo ricorda
        self.address = address_row()
        self.box_top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.box_rest = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        # disposizione e indirizzo restano gli stessi widget: un evento non toglie il fuoco
        self.desk = Desk(self.on_position)
        self.desk_card = stile.Glass('uc-pad', spacing=8)
        self.desk_card.body.append(stile.label(_('Arrangement'), 'uc-t2', xalign=0, wrap=True))
        self.desk_card.body.append(stile.label(_('Drag the Mac to where it is'), 'uc-s', xalign=0, wrap=True))
        self.desk_card.body.append(self.desk)
        self.page = stile.page(head, self.box_top, self.desk_card, stile.card(self.address), self.box_rest, stile.label(
            _('Preview: UbuFlow is still in testing. The clipboard is not shared.'), 'uc-s', wrap=True), maxw=660)

    # ---- acceso / spento
    def start(self):
        self.stop()
        self.on = True
        self.fill()
        threading.Thread(target=self.watch_loop, args=(self.gen,), daemon=True).start()

    def stop(self):
        self.gen += 1   # il vecchio collegamento al socket si ferma
        self.on = False
        link, self.link = self.link, None
        if link:
            link.close()
        if self.refresh_id:
            GLib.source_remove(self.refresh_id)
            self.refresh_id = 0
        self.fst, self.creating = fl.new_state(), False
        self.asked = {'capture': False, 'emulation': False}

    # ---- stato per la scheda del collegamento: (titolo, dettaglio, collegato)
    def status(self):
        host = self.host()
        if self.fst['error']:   # il testo del motore non si mostra: è in inglese e usa un altro nome
            return _('UbuFlow reported a problem:'), _('turn it off and on again'), False
        if not host:
            return _('Enter the Mac’s address.'), _('It also applies to the Mac apps.'), False
        if not self.link:
            return _('Starting UbuFlow…'), _('It works in the background, without windows.'), False
        if fl.connection(self.fst, host) == 'connected':
            return _('Shared mouse'), _(fl.EDGE_TEXT[fl.mac_position(self.fst, host)]), True
        return _('Waiting for the Mac.'), _('On the Mac open UbuBeam Host and choose “UbuFlow”'), False

    def confirm_remove(self, widget, fp, desc):
        dlg = Adw.AlertDialog(heading=_('Remove the device?'),
                              body=_('{} will no longer be able to connect until you authorize it again.').format(
                                  desc or _('Authorized device')))
        dlg.add_response('cancel', _('Cancel'))
        dlg.add_response('ok', _('Remove'))
        dlg.set_response_appearance('ok', Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.connect('response', lambda _d, r: r == 'ok' and self.send(fl.req_unauthorize(fp), fl.SAVE))
        dlg.present(widget.get_root())
        return dlg

    def fill(self):
        self.refresh_id = 0
        typed = self.fp_row.get_text() if self.fp_row else ''   # un evento non cancella ciò che si sta scrivendo
        for box in (self.box_top, self.box_rest):
            while box.get_first_child():
                box.remove(box.get_first_child())
        host, st = self.host(), self.fst
        self.desk.set_side(fl.mac_position(st, host))
        self.desk.set_sensitive(bool(self.link and host))

        port = st['port'] or fl.PORT
        net = stile.card(
            row(_('Take back control'), _('Press the four left-hand keys together') + '\n' + ' + '.join(_(k) for k in fl.RELEASE_KEYS)),
            row(_('UDP port {}').format(port), _('Only devices you have authorized can connect')))
        if self.backend.firewall_on():
            ip = fl.firewall_source(host)
            b = stile.button(_('Allow…'))
            b.connect('clicked', lambda *_a: self.allow(b, host, port))
            self.firewall_row = row(_('The firewall is on'),
                                    (_('If the Mac cannot reach this computer, allow port {port} only from {ip}. '
                                       'You will be asked for the password.').format(port=port, ip=ip) if ip else
                                     _('If the Mac cannot reach this computer, allow port {port} from the whole network. '
                                       'You will be asked for the password.').format(port=port)), (b,))
            if (host, port) in self.allowed:
                b.set_label(_('Allowed'))
                b.set_sensitive(False)
            self.firewall_button = b
            net.list.append(self.firewall_row)
        perms = stile.card(caption(_('Permissions on this computer')))
        self.perm_rows = {}
        for key, title, sub, req in (
                ('emulation', _('Receive mouse and keyboard from the Mac'), _('The Mac can move the pointer and type here.'),
                 fl.ENABLE_EMULATION),
                ('capture', _('Send mouse and keyboard to the Mac'),
                 _('GNOME asks for confirmation in its own window. Only you can allow it. Pressed keys are never recorded.'),
                 fl.ENABLE_CAPTURE)):
            state = fl.permission(st[key], self.asked[key])
            end = [dot(state)]
            if state != 'granted':
                b = stile.button(_('Allow'), 'uc-pri', sensitive=bool(self.link) and state != 'pending')
                b.connect('clicked', lambda _b, k=key, q=req: self.ask(k, q))
                end.append(b)
            self.perm_rows[key] = (state, end)
            perms.list.append(row(title, sub, end))
        perms.list.append(caption(_('Permissions on the Mac')))
        perms.list.append(row(_('System Settings, Privacy & Security'),
                              _('Turn on Accessibility (and Input Monitoring, if asked) for UbuBeam Host. '
                                'Only you can allow it.')))

        pair = stile.card(caption(_('Pairing · only devices whose fingerprint you authorize can connect: '
                                  'compare it on both screens')))
        self.paired = []
        for fp in st['attempts']:
            b = stile.button(_('Authorize'), 'uc-pri')
            b.connect('clicked', lambda _b, f=fp: self.authorize(f))
            pair.list.append(row(_('A device wants to connect'),
                                 _('Fingerprint {}: authorize it only if the Mac shows the same').format(fl.short_fp(fp)), (b,)))
        for fp, desc in sorted(st['authorized'].items()):
            b = stile.button(_('Remove'), 'destructive-action')
            b.connect('clicked', lambda b, f=fp, d=desc: self.confirm_remove(b, f, d))
            self.paired.append(fp)
            pair.list.append(row(desc or _('Authorized device'),
                                 _('Authorized') + ' · ' + _('Fingerprint {}').format(fl.short_fp(fp)), (b,)))
        mine = st['fingerprint']
        end = ()
        if mine:
            b = stile.button(_('Copy'))
            b.connect('clicked', lambda *_a: self.copy(mine))
            end = (b,)
        pair.list.append(row(_('This computer'), _('Fingerprint {}, to authorize on the Mac').format(fl.short_fp(mine)) if mine
                             else _('Fingerprint not available yet'), end))
        self.fp_row = Adw.EntryRow(title=_('Authorize the Mac’s fingerprint'), show_apply_button=True,
                                   sensitive=bool(self.link))
        self.fp_row.set_text(typed)
        self.fp_row.connect('apply', lambda r: self.authorize(r.get_text()))
        pair.list.append(self.fp_row)
        # permessi mancanti in alto, dove si vedono; concessi, in fondo
        missing = any(state != 'granted' for state, _end in self.perm_rows.values())
        if missing:
            self.box_top.append(perms)
        for c in (pair, net) if missing else (pair, net, perms):
            self.box_rest.append(c)
        self.changed()
        return False

    def queue_fill(self):
        if self.on and not self.refresh_id:
            self.refresh_id = GLib.timeout_add(150, self.fill)

    # ---- azioni
    def ask(self, key, req):
        """Solo dopo un clic: UbuFlow chiede di nuovo a GNOME, che mostra la sua finestra."""
        self.asked[key] = True
        self.send(req)
        self.queue_fill()

    def authorize(self, text):
        fp = fl.normalize_fp(text)
        if not fp:
            self.toast(_('This is not a valid fingerprint'))
            return False
        self.send(fl.req_authorize(self.host() or 'Mac', fp), fl.SAVE)
        if self.fp_row:
            self.fp_row.set_text('')
        return True

    def allow(self, button, host, port):
        button.set_sensitive(False)

        def done(code):
            button = self.firewall_button   # nel frattempo la scheda può essersi ridisegnata
            if code == 0:
                self.allowed.add((host, port))
                button.set_label(_('Allowed'))
                self.toast(_('Port allowed in the firewall'))
            else:
                button.set_sensitive(True)
                if code not in (126, 127):   # 126/127: richiesta di password chiusa, nulla da dire
                    self.toast(_('The firewall was not changed'))
            return False
        threading.Thread(target=lambda: GLib.idle_add(done, self.backend.firewall_allow(host, port)),
                         daemon=True).start()

    def copy(self, text):
        disp = Gdk.Display.get_default()
        if disp:
            disp.get_clipboard().set(text)
            self.toast(_('Copied'))

    def on_position(self, key):
        h = fl.mac_client(self.fst, self.host())
        if h is not None:
            self.send(fl.req_position(h, key), fl.SAVE)

    def send(self, *reqs):
        try:
            for r in reqs:
                if self.link:
                    self.link.send(r)
        except OSError:
            self.toast(_('UbuFlow is not responding'))

    def ensure_client(self):
        """Il Mac configurato in UbuFlow: lo crea se manca, poi indirizzo, posizione e attivazione."""
        host = self.host()
        if not host or not self.link:
            return
        h = fl.mac_client(self.fst, host)
        if h is None:
            free = [k for k, (c, _s) in sorted(self.fst['clients'].items()) if not c.get('hostname')]
            if not free:
                if not self.creating:
                    self.creating = True
                    self.send(fl.CREATE)
                return
            h = free[0]
        self.send(*fl.setup_requests(self.fst, h, host, fl.mac_position(self.fst, host)))

    # ---- collegamento al socket (thread)
    def watch_loop(self, gen, pause=0.5, max_misses=20):
        misses = 0
        while gen == self.gen:
            try:
                link = self.backend.link().connect()
            except OSError:
                misses += 1
                state = self.backend.service_state()
                if state == 'failed' or (misses > max_misses and state != 'active'):
                    GLib.idle_add(lambda: gen == self.gen and self.stopped() and False)
                    return
                time.sleep(pause)
                continue
            misses = 0
            GLib.idle_add(self.linked, gen, link)
            try:
                link.send(fl.SYNC)
            except OSError:
                pass
            for ev in link.read_events():
                if gen != self.gen:
                    break
                GLib.idle_add(self.on_event, gen, ev)
            link.close()
            GLib.idle_add(self.unlinked, gen)
            time.sleep(pause)

    def linked(self, gen, link):
        if gen != self.gen:
            link.close()
        else:
            self.link = link
            self.queue_fill()
        return False

    def unlinked(self, gen):
        if gen == self.gen:
            self.link = None
            self.queue_fill()
        return False

    def on_event(self, gen, ev):
        if gen != self.gen:
            return False
        fl.apply(self.fst, ev)
        if ev[0] in ('Enumerate', 'Created'):
            if ev[0] == 'Created':
                self.creating = False
            self.ensure_client()
        self.queue_fill()
        return False
