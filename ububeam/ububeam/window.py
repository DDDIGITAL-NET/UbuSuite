# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Finestra principale «UbuBeam» (libadwaita, stile «Vetro» in stile.py): in alto Spento / Beam / UbuFlow, una alla
volta; l'ingranaggio apre le impostazioni."""
import base64
import json
import os
import re
import socket
import threading
import time

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gio, GLib, Gdk, Gtk  # noqa: E402

from . import flow as fl, settings, stile
from .core import Core
from .i18n import N_, _, ngettext
from .flowpage import Flow, FlowBackend
from .keys import status_it
from .quality import plan
from .remote import RemoteWindow

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = 'io.github.ubuthemes.UbuBeam.svg'
CONF = os.path.expanduser('~/.config/ububeam')
HIDE = {'', 'com.apple.dock', 'com.apple.WindowManager', 'com.apple.notificationcenterui'}   # app di sistema senza senso da aprire
QUALITY = [N_('Auto'), N_('High'), N_('Balanced'), N_('Smooth'), N_('Low')]
QUALITY_SHOWN = [0, 1, 3]   # le tre del disegno; le altre compaiono solo se già salvate
MODES = list(fl.MODES)
RECENT_MAX = 6
MAXW = 660   # 624 di contenuto più i margini
CONNECT_TIMEOUT_S = 25
ICON_MAX_B64 = 700_000   # ~512 KiB di PNG: un'icona più grande non si decodifica
FIRST_TIMEOUT_S = 8   # il 1o collegamento a volte resta in 'waiting: Network is down': si ritenta una volta


def clean_apps(raw):
    """L'elenco delle app arriva dall'host: si tengono solo le voci ben formate, con i tipi giusti."""
    out = []
    for a in raw if isinstance(raw, list) else []:
        if not isinstance(a, dict) or not isinstance(a.get('bundle_id'), str):
            continue
        wins = a.get('windows')
        wins = [w for w in wins if isinstance(w, dict) and type(w.get('window_id')) is int] if isinstance(wins, list) else []
        name, n, icon = a.get('name'), a.get('window_count'), a.get('icon_png_b64')
        out.append({'bundle_id': a['bundle_id'], 'name': name if isinstance(name, str) and name.strip() else a['bundle_id'],
                    'window_count': n if type(n) is int and n > 0 else 0, 'windows': wins,
                    'icon_png_b64': icon if isinstance(icon, str) and len(icon) <= ICON_MAX_B64 else ''})
    return out


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, backend=None):
        super().__init__(application=app, title='UbuBeam', default_width=728, default_height=700,
                         width_request=360, height_request=500)
        stile.remember(self, 'ububeam')
        self.cfg, self.core, self.state = settings.load(), None, 'off'
        self.remote, self.closed, self.apps, self.names = {}, {}, [], {}
        self.icons, self.timeout = {}, 0
        self.conn, self.qtimer, self.qsent, self.retry = None, 0, None, False
        self.rtt = None          # ms, dal core (link_quality)
        self.backend = backend or FlowBackend()
        self.mode, self.busy, self.syncing, self.mac_name = 'off', False, False, ''
        self.beam_status = ('', '', False)
        stile.install(self)

        me = (_('This computer'), socket.gethostname())
        self.dis = stile.button(_('Disconnect'), visible=False)
        self.dis.connect('clicked', self.on_btn)
        self.beam_link = stile.link_card(me, 'Mac', self.dis)
        off = stile.button(_('Turn off'))
        off.connect('clicked', lambda *_a: self.set_mode('off'))
        self.flow_link = stile.link_card(me, 'Mac', off)
        self.toasts = Adw.ToastOverlay(vexpand=True)
        address = self.address_entry()
        self.hosts = [address]
        self.flow_ui = Flow(self.backend, lambda: self.cfg['host'].strip(), self.address_row, self.toast,
                            self.render_link, self.flow_stopped, self.flow_link)

        self.body = Adw.ViewStack(vexpand=True)
        self.body.add_named(self._page_off(), 'off')
        self.body.add_named(self._page_beam(address), 'apps')
        self.body.add_named(self.flow_ui.page, 'mouse')
        self.body.add_named(self._page_settings(), 'settings')
        self.toasts.set_child(self.body)
        self.mode_box = stile.segmented([_('Off'), 'Beam', 'UbuFlow'], 0, lambda i: self.set_mode(MODES[i]), 'uc-tabs',
                                        'uc-mode', label_for_reader=_('What do you want to use'))
        self.mode_box.set_halign(Gtk.Align.CENTER)
        self.mode_box.set_margin_top(10)
        for b in self.mode_box.buttons:   # anche sulla scelta già attiva: si esce dalle impostazioni
            b.connect('clicked', lambda *_a: self.body.set_visible_child_name(self.mode))
        if not self.backend.exe():
            self.mode_box.buttons[2].set_sensitive(False)
            self.mode_box.buttons[2].set_tooltip_text(_('UbuFlow is not available in this installation'))

        about = Gio.SimpleAction.new('about', None)
        about.connect('activate', lambda *_a: Adw.AboutDialog(
            application_name='UbuBeam', application_icon='io.github.ubuthemes.UbuBeam', developer_name='DDDIGITAL', copyright='© 2026 DDDIGITAL',
            website='https://dddigital.net', license_type=Gtk.License.GPL_3_0,
            comments='Progetto indipendente, non affiliato né approvato da Canonical, Apple o Anthropic. Tutti i marchi appartengono ai rispettivi proprietari.\n\nIndependent project, not affiliated with or endorsed by Canonical, Apple or Anthropic. All trademarks belong to their owners.').present(self))
        self.add_action(about)
        self.gear = Gtk.Button(icon_name='emblem-system-symbolic', tooltip_text=_('Settings'), css_classes=['uc-gear'],
                               valign=Gtk.Align.CENTER)
        self.gear.update_property([Gtk.AccessibleProperty.LABEL], [_('Settings')])
        self.gear.connect('clicked', lambda *_a: self.body.set_visible_child_name(
            self.mode if self.body.get_visible_child_name() == 'settings' else 'settings'))
        head = stile.header(LOGO, 'UbuBeam', (_('Close'), _('Minimize'), _('Maximize')), self.gear)
        self.set_content(stile.column(head, self.mode_box, self.toasts))
        self.set_narrow, self.set_wide = stile.sizes(self, head, on_narrow=lambda on: self.picks.set_orientation(
            Gtk.Orientation.VERTICAL if on else Gtk.Orientation.HORIZONTAL))
        self.connect('close-request', self.on_quit)
        self.connect('notify::is-active', lambda *_a: self.is_active() and self.sync_mode())
        self.set_state('off')
        mode = self.backend.load_mode()
        if mode != 'mouse' and self.backend.service_state() == 'active':
            mode = 'mouse'   # acceso davvero: la finestra non deve dire «Spento»
        self.show_mode(mode)
        if mode == 'apps' and os.path.exists(self.autoconnect_path()) and self.cfg['host'] and self.pin.entry.get_text():
            GLib.idle_add(lambda: self.on_btn() and False)

    # ---- Spento / Beam / UbuFlow
    def set_mode(self, new):
        """Scelta dell'utente: prima si spegne l'altro, poi si accende. In un thread: systemctl può attendere."""
        old = self.mode
        if self.syncing or self.busy or new == old:
            return
        exe = self.backend.exe()
        if new == 'mouse' and not exe:
            self.toast(_('UbuFlow is not included in this installation'))
            self.show_mode(old)
            return
        self.busy = True
        self.mode_box.set_sensitive(False)
        steps = fl.transition(old, new)
        if 'close_beam' in steps:
            self.disconnect()
        if 'stop_mouse' in steps:
            self.flow_ui.stop()

        def work():
            ok = True
            try:
                if 'stop_mouse' in steps:
                    ok = self.backend.stop()   # comprende l'attesa che sia fermo
                if ok and 'start_mouse' in steps:
                    ok = self.backend.start(exe)
            except OSError:   # servizio non scrivibile: senza mode_done la scelta resterebbe bloccata
                ok = False
            GLib.idle_add(self.mode_done, old, new, ok)
        threading.Thread(target=work, daemon=True).start()

    def mode_done(self, old, new, ok):
        self.busy = False
        self.mode_box.set_sensitive(True)
        if not ok:
            if old == 'mouse':
                self.toast(_('UbuFlow is still on: try again'))
                new = old
            else:
                self.toast(_('Could not start UbuFlow'))
                self.backend.stop()
                new = 'off'
        self.save_mode(new)
        self.banner.set_visible(False)
        self.show_mode(new)
        return False

    def save_mode(self, mode):
        try:
            self.backend.save_mode(mode)
        except OSError:
            self.toast(_('Could not save the settings'))

    def show_mode(self, mode):
        self.mode = mode
        self.syncing = True
        self.mode_box.buttons[MODES.index(mode)].set_active(True)
        self.syncing = False
        self.body.set_visible_child_name(mode)
        if mode == 'mouse':
            self.flow_ui.start()
        else:
            self.flow_ui.stop()
        self.render_link()

    def sync_mode(self):
        """Il Centro può aver cambiato la scelta (stesso file): la finestra si allinea, senza comandare nulla."""
        mode = self.backend.load_mode()
        if not self.busy and mode != self.mode and (self.mode != 'off' or mode == 'mouse'):
            if self.mode == 'apps':
                self.disconnect()
            self.show_mode(mode)

    def flow_stopped(self):
        if self.backend.load_mode() != 'mouse':   # spento di proposito dal Centro
            self.sync_mode()
            return
        self.backend.stop()
        self.save_mode('off')
        self.banner.set_visible(True)
        self.show_mode('off')

    def render_link(self):
        host = self.cfg['host']
        off = _('Not connected')
        self.beam_link.update(*self.beam_status, self.mac_name or host if self.state == 'on' else off)
        self.dis.set_visible(self.state != 'off')
        title, sub, on = self.flow_ui.status()
        self.flow_link.update(title, sub, on, host if on else off)

    # ---- indirizzo: lo stesso in Beam e UbuFlow
    def address_row(self):
        r = Adw.EntryRow(title=_('Mac address'), text=self.cfg['host'], show_apply_button=True)
        r.connect('apply', lambda r: self.save_host(r.get_text()))
        return r

    def address_entry(self):
        e = Gtk.Entry(text=self.cfg['host'], placeholder_text=_('Mac address'), width_chars=14, hexpand=True)
        e.update_property([Gtk.AccessibleProperty.LABEL], [_('Mac address')])
        e.connect('activate', self.on_btn)
        return e

    def save_host(self, text):
        host = text.strip()
        if any(c.isspace() for c in host):
            self.toast(_('The address cannot contain spaces'))
            return False
        self.cfg['host'] = host
        self.save_cfg()
        for r in (*self.hosts, self.flow_ui.address):
            if r.get_text() != host:
                r.set_text(host)
        self.show_mac()
        self.render_link()
        if self.mode == 'mouse':
            self.flow_ui.ensure_client()
            self.flow_ui.queue_fill()
        return True

    # ---- pagine
    def _page_off(self):
        self.banner = stile.card(Adw.ActionRow(title=_('UbuFlow stopped'),
                                               subtitle=_('It closed by itself. For safety, everything is now off.'),
                                               subtitle_lines=0), visible=False)
        flow_sub = (_('One mouse and one keyboard for both computers.') if self.backend.exe() else
                    _('Not available: this installation lacks the component that shares mouse and keyboard. '
                      'Beam still works.'))
        self.picks = Gtk.Box(spacing=14, homogeneous=True)
        for mode, title, picture, sub in (('apps', 'Beam', stile.ART_BEAM, _('Open the Mac’s apps as windows on this computer.')),
                                          ('mouse', 'UbuFlow', stile.ART_FLOW, flow_sub)):
            c = stile.Glass('uc-pick', spacing=10)
            image = stile.art(picture, 96, stile.ART_VIEW)
            image.add_css_class('uc-art')
            text = stile.label(sub, 'uc-s', wrap=True)
            text.set_vexpand(True)
            b = stile.button(_('Turn on'), 'uc-pri', halign=Gtk.Align.CENTER)
            b.update_property([Gtk.AccessibleProperty.LABEL], [_('Turn on {}').format(title)])
            b.connect('clicked', lambda _b, m=mode: self.set_mode(m))
            if mode == 'mouse' and not self.backend.exe():
                b.set_label(_('Not available'))
                b.remove_css_class('uc-pri')
                b.set_sensitive(False)
            for w in (image, stile.label(title, 'uc-t'), text, b):
                c.body.append(w)
            self.picks.append(c)
        self.picks.set_vexpand(False)   # le schede restano alte quanto il contenuto
        hint = stile.label(_('Choose the same thing on both computers.') + '\n' + _('The Mac needs UbuBeam Host.'), 'uc-s',
                           wrap=True)
        return stile.page(self.banner, self.picks, hint, maxw=MAXW)

    def _flowbox(self):
        box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, min_children_per_line=3, max_children_per_line=6,
                          column_spacing=4, row_spacing=4, homogeneous=True, valign=Gtk.Align.START, css_classes=['uc-flow'])
        box.set_filter_func(lambda c: self.search.get_text().lower() in c.get_child().app_name.lower())
        return box

    def _page_beam(self, address):
        self.host = address
        self.pin = stile.Code(_('PIN (only needed the first time)'), settings.pin_get(self.cfg['host']))
        self.pin.entry.connect('activate', self.on_btn)
        self.btn = stile.button(_('Connect'), 'uc-pri')
        self.btn.connect('clicked', self.on_btn)
        line = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        line.append(self.host)
        line.append(self.btn)
        self.pair = stile.Glass('uc-pad', spacing=10)
        self.pair.body.append(self.pin)
        self.pair.body.append(line)
        self.pair_hint = stile.label(_('The code is only needed the first time.'), 'uc-s', wrap=True)

        top = Gtk.Box(spacing=8)
        title = stile.label(_('Mac apps'), 'uc-t2', xalign=0, wrap=True)
        title.set_hexpand(True)
        self.search = Gtk.SearchEntry(placeholder_text=_('Search for an app'), width_chars=12, max_width_chars=18)
        top.append(title)
        top.append(self.search)
        self.recent_title = stile.label(_('Recent'), 'uc-cap', xalign=0)
        self.apps_title = stile.label('', 'uc-cap', xalign=0, wrap=True)
        self.recent_box, self.flow = self._flowbox(), self._flowbox()
        self.no_match = stile.label(_('No apps found'), 'uc-s')
        self.no_match.set_visible(False)
        self.search.connect('search-changed', lambda *_a: (self.flow.invalidate_filter(),
                                                           self.recent_box.invalidate_filter(), self.show_no_match()))
        self.apps_group = stile.Glass('uc-pad', spacing=6)
        for w in (top, self.recent_title, self.recent_box, self.apps_title, self.flow, self.no_match):
            self.apps_group.body.append(w)
        self.apps_note = stile.label(_('The green dot marks apps already open.') + '\n' +
                                     _('One click opens the app as a window. Closing it here does not close it on the Mac.'),
                                     'uc-s', wrap=True)

        self.open_group = stile.Glass('uc-list', visible=False)
        self.open_group.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=['uc-rows'])
        for w in (stile.label(_('Open windows'), 'uc-t2', xalign=0, wrap=True),
                  stile.label(_('Mouse, scrolling and keyboard go to the window you are using.'), 'uc-s', xalign=0, wrap=True)):
            w.set_margin_start(6)
            w.set_margin_top(6)
            self.open_group.body.append(w)
        self.open_group.body.append(self.open_group.list)
        return stile.page(self.beam_link, self.pair, self.pair_hint, self.apps_group, self.apps_note, self.open_group,
                          maxw=MAXW)

    def show_no_match(self):
        q = self.search.get_text().lower()
        self.no_match.set_visible(self.state == 'on' and bool(q) and not any(q in a['name'].lower() for a in self.apps))

    def _page_settings(self):
        auto = Adw.SwitchRow(title=_('Connect on startup'), active=os.path.exists(self.autoconnect_path()))
        auto.connect('notify::active', self.on_autoconnect)
        self.cmd = Adw.SwitchRow(title=_('Mac ⌘ on the Ctrl key'), subtitle=_('Like on the Mac keyboard'),
                                 active=self.cfg['cmd_as_ctrl'])
        self.cmd.connect('notify::active', self.on_cmd)
        shown = QUALITY_SHOWN + ([self.cfg['quality']] if self.cfg['quality'] not in QUALITY_SHOWN else [])
        self.quality = Adw.ComboRow(title=_('Video quality'), subtitle=_('Auto adapts to the window and the network'),
                                    subtitle_lines=0, model=Gtk.StringList.new([_(QUALITY[i]) for i in shown]),
                                    selected=shown.index(self.cfg['quality']))
        self.quality.connect('notify::selected', lambda r, _p: self.on_quality(shown[r.get_selected()]))
        soon = Adw.ActionRow(title=_('Mac sound and shared clipboard'))
        soon.add_suffix(stile.label(_('Coming soon'), 'uc-s'))

        self.mac_row = Adw.ActionRow(use_markup=False)
        self.forget = stile.button(_('Forget'), 'destructive-action')
        self.forget.connect('clicked', self.confirm_forget)
        self.mac_row.add_suffix(self.forget)
        self.port = Adw.EntryRow(title=_('Port'), text=str(self.cfg['port']))
        self.port.connect('changed', self.on_port)
        advanced = Adw.ExpanderRow(title=_('Advanced'), subtitle=_('Port'))
        advanced.add_row(self.port)
        about = Adw.ActionRow(title=_('About UbuBeam'), activatable=True, action_name='win.about')
        about.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))

        note = stile.label(_('Trial version: video from the Mac, mouse and keyboard may not work well.'), 'uc-s', wrap=True)
        done = stile.button(_('Done'), 'uc-pri', halign=Gtk.Align.CENTER)
        done.connect('clicked', lambda *_a: self.body.set_visible_child_name(self.mode))
        self.show_mac()
        return stile.page(stile.card(auto, self.cmd, self.quality, soon), stile.card(self.mac_row, advanced, about),
                          note, done, maxw=MAXW)

    def show_mac(self):
        host = self.cfg['host']
        self.mac_row.set_visible(bool(host))
        self.mac_row.set_title('Mac')
        self.mac_row.set_subtitle(host)

    def confirm_forget(self, widget):
        host = self.cfg['host']
        dlg = Adw.AlertDialog(heading=_('Forget this Mac?'), body=_('The saved address and PIN of {} are removed.').format(host))
        dlg.add_response('cancel', _('Cancel'))
        dlg.add_response('ok', _('Forget'))
        dlg.set_response_appearance('ok', Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.connect('response', lambda _d, r: r == 'ok' and self.forget_mac(host))
        dlg.present(self)
        return dlg

    def forget_mac(self, host):
        settings.pin_set(host, '')
        self.pin.entry.set_text('')
        self.save_host('')

    def on_port(self, row):
        text = row.get_text()
        if text.isdigit() and 0 < int(text) < 65536:
            self.cfg['port'] = int(text)
            try:
                settings.save(self.cfg)
            except OSError:
                self.toast(_('Could not save the settings'))

    def autoconnect_path(self):
        # file a parte: il Centro riscrive settings.json con le sole chiavi che conosce
        return os.path.join(CONF, 'autoconnect')

    def on_autoconnect(self, row, _p):
        try:
            if row.get_active():
                os.makedirs(CONF, exist_ok=True)
                open(self.autoconnect_path(), 'w').close()
            elif os.path.exists(self.autoconnect_path()):
                os.remove(self.autoconnect_path())
        except OSError:
            self.toast(_('Could not save the settings'))

    # ---- stato
    def set_state(self, state, title=None, sub=None):
        self.state = state
        on = state == 'on'
        self.btn.set_visible(state == 'off')
        for w in (self.host, self.port, self.pin, self.forget):
            w.set_sensitive(state == 'off')
        for w in (self.pair, self.pair_hint):
            w.set_visible(not on)
        for w in (self.apps_group, self.apps_note):
            w.set_visible(on)
        if on:
            self.beam_status = (_('Connected'), _('Direct connection'), True)
        elif state == 'connecting':
            self.beam_status = (_('Connecting…'), sub or '', False)
        else:
            self.beam_status = (title or _('Connect the Mac'), sub or _('Enter the code shown on the Mac'), False)
        self.render_link()
        if not on:
            self.apps_title.set_label('')
            for box in (self.recent_box, self.flow):
                while (c := box.get_first_child()):
                    box.remove(c)
            self.recent_title.set_visible(False)
            self.recent_box.set_visible(False)
        self.show_no_match()
        if state != 'connecting' and self.timeout:
            GLib.source_remove(self.timeout); self.timeout = 0

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=4))

    def on_btn(self, *_a):
        if self.state != 'off':
            self.disconnect()
            return
        host, pin = self.host.get_text().strip(), self.pin.entry.get_text()
        try:
            port = int(self.port.get_text())
        except ValueError:
            port = 0
        if not 0 < port < 65536:
            self.toast(_('The port must be a number between 1 and 65535')); return
        if not host or not pin:
            self.toast(_('Address and PIN are required')); return
        self.cfg['port'] = port
        if not self.save_host(host):
            return
        settings.pin_set(host, pin)
        self.start_core(host, port, pin, retry=True)

    def start_core(self, host, port, pin, retry):
        if self.core:
            self.core.close()
        try:
            core = self.core = Core(CONF, 'UbuBeam-' + socket.gethostname())
        except (OSError, RuntimeError):
            self.core = None
            self.set_state('off', _('Connection not started'), _('The UbuBeam library cannot be loaded'))
            return
        self.conn, self.retry = (host, port, pin), retry
        self.set_state('connecting', sub=f'{host}:{port}' if retry else _('Trying again…'))

        def only_mine(fn):   # le callback di un Core vecchio non devono toccare lo stato del nuovo
            return lambda *a: GLib.idle_add(fn, *a) if core is self.core else None
        try:
            rc = core.connect(host, port, pin, only_mine(self.on_control), only_mine(self.on_video), only_mine(self.on_status))
        except ValueError:   # codice a 9 cifre o ticket: passerebbe da relay pubblici
            self.set_state('off', _('An address is required'), _('Enter the IP address or the name of the Mac, not a code'))
            return
        if rc != 0:
            self.set_state('off', _('Connection not started'), _('Error {}').format(rc))
        else:
            self.timeout = GLib.timeout_add_seconds(FIRST_TIMEOUT_S if retry else CONNECT_TIMEOUT_S, self.on_timeout, retry)

    def on_timeout(self, retry=False):
        self.timeout = 0
        if self.state == 'connecting' and retry:
            self.start_core(*self.conn, retry=False)
        elif self.state == 'connecting':
            self.disconnect(_('The Mac is not responding'), _('Check address, PIN and that the host is on'))
        return False

    def disconnect(self, title=None, sub=None):
        for w in list(self.remote.values()):
            w.close()
        if self.core:
            self.core.disconnect()
        self.apps, self.rtt = [], None
        self.set_state('off', title, sub)
        self.refresh_open()

    def on_status(self, s):
        if not self.core:
            return False
        text = status_it(s)
        low = s.lower()
        if 'connected to host' in low and self.state == 'connecting':
            name = re.search(r'connected to host: (.+?)(?: \(.*\))?$', s)
            self.mac_name = name.group(1) if name else ''
            self.set_state('on')
            self.core.apps(False)
            self.qsent = None
            self.send_quality()
        elif 'disconnected from host' in low and self.state != 'off':
            self.disconnect(_('The Mac disconnected'))
        elif self.state == 'connecting':
            self.beam_status = (_('Connecting…'), text, False)
            self.render_link()
            if text in (_('Wrong PIN'), _('Too many attempts, try again later')):
                self.disconnect(text, _('Check the PIN on the Mac'))
            elif low.startswith('connect failed') and not self.retry:   # il primo tentativo lo ripete il timer
                self.disconnect(_('The Mac is not responding'), text)
        return False

    # ---- eventi dal core
    def on_control(self, e):
        if not self.core or not isinstance(e, dict):
            return False
        t = e.get('type')
        num = lambda v: v if type(v) in (int, float) and v > 0 else 0
        if t == 'list_apps_resp':
            self.fill_apps(e.get('apps'))
        elif t == 'link_quality':
            self.rtt = num(e.get('rtt_ms')) or None
            self.schedule_quality()
        elif t == 'window_topology':
            changed = False
            wins = e.get('windows')
            for w in wins if isinstance(wins, list) else []:
                r = self.remote.get(w.get('window_id')) if isinstance(w, dict) and type(w.get('window_id')) is int else None
                if r:
                    r.logical = (num(w.get('width')), num(w.get('height')))
                    r.scale = num(w.get('scale_factor')) or None   # manca nelle versioni vecchie dell'host
                    title = w.get('title') if isinstance(w.get('title'), str) and w['title'] else r.get_title()
                    if title != r.get_title():
                        r.set_title(title); changed = True
            if changed:
                self.refresh_open()   # solo se cambia qualcosa: ricostruire le righe a ogni topologia perde i clic
        return False

    def recent(self):
        try:
            with open(os.path.join(CONF, 'recent.json'), encoding='utf-8') as f:
                return [x for x in json.load(f) if isinstance(x, str)][:RECENT_MAX]
        except (OSError, ValueError, TypeError):
            return []

    def app_tile(self, a):
        n = a['window_count']
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_top=4)
        icon = Gtk.Image(icon_name='application-x-executable', pixel_size=48)
        if a.get('icon_png_b64'):
            try:
                icon.set_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(base64.b64decode(a['icon_png_b64']))))
            except (GLib.Error, ValueError):
                pass
        self.icons.update({w['window_id']: icon.get_paintable() for w in a['windows']})
        box.append(icon)
        box.append(Gtk.Label(label=a['name'], ellipsize=3, max_width_chars=10, css_classes=['uc-s']))
        box.append(Gtk.Box(halign=Gtk.Align.CENTER, css_classes=['uc-led', 'on'] if n else ['uc-led']))
        opened = ngettext('{n} window', '{n} windows', n).format(n=n) if n else ''
        b = Gtk.Button(child=box, css_classes=['uc-lib', 'open'] if n else ['uc-lib'],
                       tooltip_text=f"{a['name']} · {opened}" if n else a['name'])
        b.app_name = a['name']
        b.update_property([Gtk.AccessibleProperty.LABEL], [b.get_tooltip_text()])
        b.connect('clicked', lambda _b, bid=a['bundle_id']: self.open_app(bid))
        return b

    def fill_apps(self, apps):
        self.apps = sorted((a for a in clean_apps(apps) if a['bundle_id'] not in HIDE), key=lambda a: a['name'].lower())
        self.names = {w['window_id']: a['name'] for a in self.apps for w in a['windows']}
        self.icons = {}
        by_id = {a['bundle_id']: a for a in self.apps}
        recent = [by_id[i] for i in self.recent() if i in by_id]
        for box, items in ((self.recent_box, recent), (self.flow, self.apps)):
            while (c := box.get_first_child()):
                box.remove(c)
            for a in items:
                box.append(self.app_tile(a))
        self.apps_title.set_label(_('All apps · {}').format(len(self.apps)))
        for w in (self.recent_title, self.recent_box):
            w.set_visible(bool(recent))
        self.show_no_match()

    def open_app(self, bundle_id):
        self.closed.clear()
        if self.core.start(bundle_id, 0) != 0:
            self.toast(_('Could not open the app'))
            return
        try:
            os.makedirs(CONF, exist_ok=True)
            with open(os.path.join(CONF, 'recent.json'), 'w', encoding='utf-8') as f:
                json.dump([bundle_id] + [i for i in self.recent() if i != bundle_id][:RECENT_MAX - 1], f)
        except OSError:
            pass   # i recenti sono solo una comodità

    def on_video(self, codec, flags, win, ts, w, h, data):
        if not self.core:
            return False
        r = self.remote.get(win)
        if r is None and win in self.closed:
            if time.monotonic() - self.closed[win] < 5:   # frame in volo dopo la chiusura: non riaprire la finestra
                self.core.stop(win)
                return False
            del self.closed[win]
        if r is None:
            r = RemoteWindow(self.get_application(), self.core, win, self.names.get(win, _('Mac · {}').format(win)),
                             self.cfg['cmd_as_ctrl'], self.window_closed)
            self.remote[win] = r
            r.on_resized = self.schedule_quality
            r.present()
            self.schedule_quality()
            self.refresh_open()
        r.frame_in(codec, data)
        return False

    def window_closed(self, win):
        self.remote.pop(win, None)
        self.schedule_quality()
        self.closed[win] = time.monotonic()
        self.refresh_open()

    def refresh_open(self):
        while (r := self.open_group.list.get_row_at_index(0)):
            self.open_group.list.remove(r)
        for win, w in self.remote.items():
            row = Adw.ActionRow(title=GLib.markup_escape_text(self.names.get(win, _('Mac window'))),
                                subtitle=GLib.markup_escape_text(w.get_title() or ''))
            icon = Gtk.Image(icon_name='application-x-executable', pixel_size=32)
            if self.icons.get(win):
                icon.set_from_paintable(self.icons[win])
            row.add_prefix(icon)
            b = stile.button(_('Close window'))
            b.connect('clicked', lambda _b, w=w: w.close())
            row.add_suffix(b)
            self.open_group.list.append(row)
        self.open_group.set_visible(bool(self.remote))

    # ---- opzioni
    def save_cfg(self):
        try:
            settings.save(self.cfg)
        except OSError:
            self.toast(_('Could not save the settings'))

    def on_quality(self, index):
        self.cfg['quality'] = index
        self.save_cfg()
        self.send_quality()

    def schedule_quality(self):
        if self.qtimer:
            GLib.source_remove(self.qtimer)
        self.qtimer = GLib.timeout_add(500, self._quality_tick)

    def _quality_tick(self):
        self.qtimer = 0
        self.send_quality()
        return False

    def send_quality(self):
        """Piano smart sulla finestra remota piu' grande; non rinvia se identico all'ultimo."""
        if self.state != 'on' or not self.core:
            return
        best = max(self.remote.values(), key=lambda r: r.size_px()[0] * r.size_px()[1], default=None)
        win = best.size_px() if best else None
        mac = None
        if best and best.logical and best.scale and all(best.logical):
            mac = (best.logical[0] * best.scale, best.logical[1] * best.scale)
        p = plan(self.cfg['quality'], win, mac, self.rtt)
        if p != self.qsent:
            self.qsent = p
            self.core.quality(p['mode'], p['long_edge'], p['fps'], p['kbps'] if p['mode'] else 0)  # Auto: 0 = bitrate deciso dal Mac, col suo minimo

    def on_cmd(self, *_):
        self.cfg['cmd_as_ctrl'] = self.cmd.get_active()
        self.save_cfg()
        for r in self.remote.values():
            r.cmd = self.cfg['cmd_as_ctrl']

    def on_quit(self, *_):
        self.flow_ui.stop()   # il motore di UbuFlow resta acceso in sottofondo
        if self.qtimer:
            GLib.source_remove(self.qtimer); self.qtimer = 0
        if self.timeout:
            GLib.source_remove(self.timeout); self.timeout = 0
        for w in list(self.remote.values()):
            w.close()
        if self.core:
            self.core.close(); self.core = None
        return False
