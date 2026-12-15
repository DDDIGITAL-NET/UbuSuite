# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""La finestra con un motore finto: scelta Spento/Beam/UbuFlow, eventi, nessun collegamento. Serve un display.
Uso: HOME=<cartella vuota> python3 tests/test_window.py [cartella per le immagini]"""
import os, sys, tempfile
os.environ['LANGUAGE'] = 'C'   # i testi in inglese, qualunque sia la lingua del sistema
os.environ['HOME'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import gi
gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Graphene
from ububeam import settings
settings.pin_get = lambda h: ''
settings.pin_set = lambda h, p: None
from ububeam.window import MainWindow

SHOTS = sys.argv[1] if len(sys.argv) > 1 else ''


class Link:
    sent = []
    def send(self, r): self.sent.append(r)
    def close(self): pass


class Fake:
    mode, running, calls = 'off', False, []
    def load_mode(self): return self.mode
    def save_mode(self, m): self.mode = m
    def exe(self): return '/finto'
    def start(self, exe): self.running = True; self.calls.append('start'); return True
    def stop(self): self.running = False; self.calls.append('stop'); return True
    def firewall_on(self): return True
    def firewall_allow(self, host, port): self.calls.append(('ufw', host, port)); return 0
    def service_state(self): return 'active' if self.running else 'inactive'
    def link(self): raise OSError('finto')


def spin(seconds=0.4):
    ctx, end = GLib.MainContext.default(), GLib.get_monotonic_time() + seconds * 1e6
    while GLib.get_monotonic_time() < end:
        ctx.iteration(False)


def shot(win, name):
    if not SHOTS:
        return
    spin(0.8)
    w, h = win.get_width(), win.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(win).snapshot(snap, w, h)
    node = snap.to_node()
    if node is None:   # senza un compositore che disegna non c'è nulla da salvare
        print('senza immagine:', name)
        return
    win.get_renderer().render_texture(node, Graphene.Rect().init(0, 0, w, h)).save_to_png(f'{SHOTS}/{name}.png')


def narrow(win, tag):
    win.set_narrow(True)   # come fa il breakpoint sotto 600sp
    for _i in range(10):   # lo stile nuovo arriva con un fotogramma, che senza schermo può tardare
        spin()
        m = win.get_content().measure(Gtk.Orientation.HORIZONTAL, -1)[0]
        if m <= 360:
            break
    win.set_narrow(False)
    spin()
    print('larghezza minima', tag, m)
    assert m <= 360, (tag, m)


def run(app):
    st = Gtk.Settings.get_default()
    st.set_property('gtk-enable-animations', False)   # immagini ferme
    st.set_property('gtk-xft-dpi', 96 * 1024)   # senza portale è -1 e le misure in sp si azzerano
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
    f = Fake()
    win = MainWindow(app, f)
    win.present(); spin()
    title = lambda card: card.title.get_label()
    assert win.mode == 'off' and win.body.get_visible_child_name() == 'off'
    win.save_host('100.64.0.10')
    assert [r.get_text() for r in (*win.hosts, win.flow_ui.address)] == ['100.64.0.10'] * 2
    shot(win, '1-spento')
    win.mode_box.buttons[1].set_active(True); spin()
    assert win.mode == 'apps' and f.mode == 'apps' and not f.calls
    assert win.pair.get_visible() and not win.apps_group.get_visible() and title(win.beam_link) == 'Connect the Mac'
    win.pin.entry.set_text('123456789012')
    assert len(list(win.pin.boxes)) == 8
    win.pin.entry.set_text('')
    shot(win, '2-attesa')
    narrow(win, 'attesa')
    win.set_state('on')
    assert win.apps_group.get_visible() and not win.pair.get_visible() and title(win.beam_link) == 'Connected'
    win.fill_apps([{'bundle_id': 'a', 'name': 'Note', 'window_count': 1, 'windows': [{'window_id': 1}]},
                   {'bundle_id': 'b', 'name': 'Mail', 'window_count': 0, 'windows': [], 'icon_png_b64': 'x'}])
    assert len(list(win.flow)) == 2
    win.search.set_text('zzz'); spin()
    assert win.no_match.get_visible()
    win.search.set_text('')

    class Window:
        closed = False
        def get_title(self): return 'Doc'
        def close(self): self.closed = True
    w = win.remote[1] = Window()
    win.refresh_open()
    assert win.open_group.get_visible()
    shot(win, '3-beam')
    narrow(win, 'beam')
    win.remote.clear(); win.refresh_open()
    # dati malformati dall'host: niente eccezioni, le voci rotte si saltano
    class FakeCore:
        def __getattr__(self, n): return lambda *a: 0
    win.core = FakeCore()
    for bad in ([], 'x', {'type': 'list_apps_resp'}, {'type': 'list_apps_resp', 'apps': 'no'},
                {'type': 'window_topology', 'windows': [5, {}, {'window_id': 'x'}]}, {'type': 'window_topology', 'windows': 7}):
        win.on_control(bad)
    win.on_control({'type': 'list_apps_resp', 'apps': [7, {}, {'bundle_id': 'c', 'name': '', 'windows': 'x', 'window_count': 'molte',
                                                               'icon_png_b64': 12}, {'bundle_id': 'd', 'name': 'Foto'}]})
    assert [a['bundle_id'] for a in win.apps] == ['c', 'd'] and win.apps[0]['name'] == 'c', win.apps
    win.search.set_text('fo'); spin(0.1); win.search.set_text('')
    # secondo tentativo fallito: si smette subito, senza aspettare il timer
    win.set_state('connecting'); win.retry = False
    win.on_status('connect failed: QUIC connection error: timed out')
    assert win.state == 'off' and win.beam_status[0] == 'The Mac is not responding', win.beam_status
    win.set_state('connecting'); win.retry = True   # primo tentativo: lo ripete il timer
    win.on_status('connect failed: QUIC connection error: timed out')
    assert win.state == 'connecting'
    win.core = None
    win.set_state('off')
    assert not list(win.flow) and not win.apps_group.get_visible()
    # impostazioni: ingranaggio, porta salvata, qualità non mostrata, dimentica il Mac
    win.gear.emit('clicked')
    assert win.body.get_visible_child_name() == 'settings' and win.mac_row.get_visible()
    win.port.set_text('40000')
    assert settings.load()['port'] == 40000
    shot(win, '5-imp')
    narrow(win, 'impostazioni')
    win.mode_box.buttons[1].emit('clicked')
    assert win.body.get_visible_child_name() == 'apps'
    d = win.confirm_forget(None); spin()
    d.emit('response', 'cancel')
    assert win.cfg['host']
    d.force_close()
    win.activate_action('win.about', None); spin()
    win.get_visible_dialog().force_close(); spin()
    d = win.confirm_forget(None); spin()
    d.emit('response', 'ok')
    d.force_close()
    assert not win.cfg['host'] and not win.host.get_text() and not win.mac_row.get_visible()
    win.save_host('100.64.0.10')
    win.mode_box.buttons[2].set_active(True); spin()
    assert win.mode == 'mouse' and f.calls == ['start'] and win.state == 'off'
    ui = win.flow_ui
    ui.linked(ui.gen, Link())
    for line in (('Enumerate', []), ('EmulationStatus', 'Enabled'), ('CaptureStatus', 'Disabled'),
                 ('PublicKeyFingerprint', ':'.join(['a1'] * 32)),
                 ('AuthorizedUpdated', {':'.join(['3f'] * 32): 'Mac mini'})):
        ui.on_event(ui.gen, line)
    spin()
    assert Link.sent[:1] == ['Create'] and Link.sent.count('Create') == 1
    assert ui.perm_rows['emulation'][0] == 'granted' and ui.perm_rows['capture'][0] == 'unknown'
    ui.firewall_button.emit('clicked'); spin()
    spin(1)
    assert f.calls[-1] == ("ufw", "100.64.0.10", 4242), f.calls
    f.calls.pop()
    assert ui.firewall_button.get_label() == "Allowed", ui.firewall_button.get_label()
    assert title(win.flow_link) == 'Waiting for the Mac.'
    # disposizione da tastiera e trascinando
    ui.fst['clients'] = {0: ({'hostname': '100.64.0.10', 'pos': 'left'}, {})}
    ui.fill(); Link.sent.clear()
    assert ui.desk.on_key(None, Gdk.KEY_Up, 0, 0) and ui.desk.side == 'top'
    assert {'UpdatePosition': [0, 'top']} in Link.sent
    ui.desk.on_begin(None, *[c + 5 for c in ui.desk.places(ui.desk.get_width())[2]])
    ui.desk.drag = (400, ui.desk.H / 2)
    ui.desk.on_end(None, 0, 0)
    assert ui.desk.side == 'right'
    ui.fst['clients'] = {0: ({'hostname': '100.64.0.10', 'pos': 'right'}, {'active': True, 'alive': True})}
    ui.fill()
    assert not ui.authorize('no')
    shot(win, '4-flow')
    narrow(win, 'collegamento')
    win.mode_box.buttons[0].set_active(True); spin()
    assert win.mode == 'off' and f.calls == ['start', 'stop'] and ui.link is None
    # il motore si chiude da solo: si torna su Spento e lo si dice
    win.set_mode('mouse'); spin()
    win.flow_stopped(); spin()
    assert win.mode == 'off' and win.banner.get_visible()
    narrow(win, 'spento')
    # il servizio non si può scrivere: la scelta non resta bloccata
    def rotto(exe): raise PermissionError(13, 'finto')
    f.start = rotto
    win.set_mode('mouse'); spin()
    assert not win.busy and win.mode_box.get_sensitive() and win.mode == 'off'
    del f.start
    # impostazioni non scrivibili: l'opzione si applica lo stesso e si avvisa
    vero, avvisi = settings.save, []
    def pieno(*a): raise OSError(28, 'finto')
    settings.save, win.toast = pieno, avvisi.append
    win.core, win.state = FakeCore(), 'on'
    win.qsent = None
    win.on_quality(3)
    assert win.qsent['mode'] == 3 and avvisi
    r = type('R', (), {'cmd': None, 'close': lambda s: None, 'size_px': lambda s: (0, 0)})()
    win.remote[1] = r
    win.cmd.set_active(False)
    assert r.cmd is False and len(avvisi) == 2
    settings.save, win.remote, win.core = vero, {}, None
    win.close()
    # motore non incluso: UbuFlow si dice «non disponibile», non fallisce
    class NoFlow(Fake):
        def exe(self): return None
    other = MainWindow(app, NoFlow())
    assert not other.mode_box.buttons[2].get_sensitive()
    other.destroy()
    # la misura salvata torna alla riapertura
    saved = os.path.join(GLib.get_user_config_dir(), 'ububeam', 'window.json')
    open(saved, 'w').write('{"w": 1111, "h": 733, "max": false, "full": false}')
    again = MainWindow(app, Fake())
    assert tuple(again.get_default_size()) == (1111, 733), again.get_default_size()
    again.destroy()
    print('window ok')


errors = []
app = Adw.Application(application_id='io.github.ubuthemes.UbuBeamTest', flags=Gio.ApplicationFlags.NON_UNIQUE)
def activate(a):
    try:
        run(a)
    except BaseException:
        import traceback; traceback.print_exc(); errors.append(1)
    a.quit()
app.connect('activate', activate)
app.run([])
sys.exit(1 if errors else 0)
