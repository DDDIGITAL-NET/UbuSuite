# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validatore del VIDEO dell'host Mac (B3). Uso: python3 -I tests/b3_check.py HOST PORT PIN [bundle_id] [secondi=10]
Exit: 0 tutti i controlli obbligatori ok, 1 FAIL, 2 host senza video (B3 non pronto). Selftest offline: b3_check.py --selftest"""
import os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
HEVC, H264 = 2, 1   # come Player: codec==2 -> h265, altrimenti h264


def nal_types(data, codec):
    """Tipi NAL in un access unit Annex-B (start code 3 o 4 byte); ritorna lista in ordine."""
    out, i, n = [], 0, len(data)
    while i + 3 < n:
        if data[i] == 0 and data[i + 1] == 0 and (data[i + 2] == 1 or (data[i + 2] == 0 and data[i + 3] == 1)):
            i += 3 if data[i + 2] == 1 else 4
            if i < n:
                out.append((data[i] >> 1) & 0x3f if codec == HEVC else data[i] & 0x1f)
        else:
            i += 1
    return out


def has_params(types, codec):
    need = {32, 33, 34} if codec == HEVC else {7, 8}
    return need <= set(types)


def is_idr(types, codec):
    return any(t in (19, 20) for t in types) if codec == HEVC else 5 in types


def stats(frames, secs):
    """frames: [(t_rel, codec, flags, win, ts, w, h, len, idr)] -> dict."""
    n = len(frames)
    keys = [f[0] for f in frames if f[8]]
    ts = [f[4] for f in frames]
    return {
        'n': n,
        'fps': n / secs if secs > 0 else 0.0,
        'keys': len(keys),
        'key_interval': (keys[-1] - keys[0]) / (len(keys) - 1) if len(keys) > 1 else None,
        'monotone': all(b > a for a, b in zip(ts, ts[1:])),
        'bps': sum(f[7] for f in frames) / secs if secs > 0 else 0.0,
    }


def decode_check(frames, codec, maxn=30):
    """Decodifica sincrona con GStreamer (niente GTK). Ritorna (n_decodificati, (w,h) o None) o (0, errore str)."""
    import gi
    gi.require_version('Gst', '1.0')
    from gi.repository import Gst
    Gst.init(None)
    enc, dec, caps = ('h265parse', 'avdec_h265', 'video/x-h265') if codec == HEVC else ('h264parse', 'avdec_h264', 'video/x-h264')
    p = Gst.parse_launch(f'appsrc name=src format=time caps="{caps},stream-format=byte-stream,alignment=au" '
                         f'! {enc} ! {dec} ! videoconvert ! video/x-raw,format=RGBA ! appsink name=sink sync=false')
    src, sink = p.get_by_name('src'), p.get_by_name('sink')
    p.set_state(Gst.State.PLAYING)
    for f in frames[:maxn]:
        src.emit('push-buffer', Gst.Buffer.new_wrapped(f[9]))
    src.emit('end-of-stream')
    got, size = 0, None
    while True:
        s = sink.emit('try-pull-sample', 3 * Gst.SECOND)
        if s is None:
            break
        st = s.get_caps().get_structure(0)
        size = (st.get_value('width'), st.get_value('height')); got += 1
    err = p.get_bus().pop_filtered(Gst.MessageType.ERROR)
    p.set_state(Gst.State.NULL)
    return got, size, (err.parse_error()[0].message if err else None)


def keep_ctl(e):
    """Evento di controllo da conservare: type contiene 'start' o 'session' (risposta StartSession, qualunque nome)."""
    t = str(e.get('type', '')).lower()
    return 'start' in t or 'session' in t


def run(host, port, pin, bundle, secs):
    from ububeam.core import Core
    frames, evs, apps, status = [], [], [], []
    t0 = [None]
    resp = []

    def on_ctrl(e):
        t = e.get('type')
        if t == 'list_apps_resp':
            apps[:] = e.get('apps', [])
        elif keep_ctl(e):
            resp.append(e)

    def on_video(codec, flags, win, ts, w, h, data):
        d = bytes(data)
        frames.append((time.time(), codec, flags, win, ts, w, h, len(d), None, d))

    c = Core(os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ububeam-b3'), 'UbuBeam-b3')
    rc = c.connect(host, port, pin, on_ctrl, on_video, lambda s: status.append(s))
    print('connect rc', rc, 'status', status[:3])
    try:
        for _ in range(20):
            if apps: break
            time.sleep(0.5)
            if _ == 4: c.apps(False)
        if not apps:
            print('FAIL nessuna ListApps'); return 1
        a = next((x for x in apps if x['bundle_id'] == bundle), None) or next((x for x in apps if x.get('windows')), None)
        if not a or not a.get('windows'):
            print('FAIL nessuna app con finestre'); return 1
        win = a['windows'][0]['window_id']
        print('app', a['bundle_id'], 'finestra', win)
        ts_start = time.time()
        c.start(a['bundle_id'], win)
        kf_t, kf_done, kf_delay = None, False, None
        while time.time() - ts_start < secs:
            time.sleep(0.1)
            if resp and not resp[-1].get('ok', True) and not frames:
                print('host senza video (B3 non pronto):', [{k: v for k, v in r.items() if k != 'windows'} for r in resp])
                return 2
            if kf_t is None and time.time() - ts_start >= secs / 2 and frames:
                kf_t = time.time(); c.keyframe(win)
        if not frames:
            print('host senza video (B3 non pronto): nessun frame in %ss, resp=%s' % (secs, [{k: v for k, v in r.items() if k != 'windows'} for r in resp])); return 2
        codec = frames[0][1]
        frames = [f[:8] + (is_idr(nal_types(f[9], codec), codec), f[9]) for f in frames]
        frames = [(f[0] - ts_start,) + f[1:] for f in frames]
        if kf_t is not None:
            after = [f[0] for f in frames if f[8] and f[0] + ts_start > kf_t]
            kf_delay = after[0] - (kf_t - ts_start) if after else None
        return report(frames, codec, secs, kf_delay, kf_t is not None)
    finally:
        try: c.stop(win)
        except Exception: pass
        c.close()


def report(frames, codec, secs, kf_delay, kf_asked):
    s = stats(frames, secs)
    first = frames[0]
    t1 = nal_types(first[9], codec)
    names = 'HEVC' if codec == HEVC else 'H264'
    res = []
    def chk(name, ok, info='', required=True):
        res.append((name, ok, required)); print('%s %s %s' % ('PASS' if ok else 'FAIL', name, info))
    print('primo frame dopo %.2fs, codec %s, frame %d, fps %.1f, keyframe %d (intervallo %s), %.0f B/s' % (
        first[0], names, s['n'], s['fps'], s['keys'], '%.2fs' % s['key_interval'] if s['key_interval'] else 'n/d', s['bps']))
    print('primo frame: flags=%d win=%d %dx%d len=%d NAL=%s' % (first[2], first[3], first[5], first[6], first[7], t1))
    chk('frame>0', s['n'] > 0, s['n'])
    chk('primo frame keyframe', is_idr(t1, codec), 'flags=%d' % first[2])
    chk('param set in primo frame', has_params(t1, codec), t1)
    chk('timestamp crescenti', s['monotone'])
    chk('fps>=15 (non richiesto)', s['fps'] >= 15, '%.1f' % s['fps'], False)
    if kf_asked:
        chk('keyframe a richiesta', kf_delay is not None, 'ritardo %s' % ('%.2fs' % kf_delay if kf_delay is not None else 'nessun IDR'), False)
    try:
        got, size, err = decode_check(frames, codec)
        chk('decodifica', got > 0, '%d frame, size %s%s' % (got, size, ' err=' + err if err else ''))
        if size:
            chk('header w/h == decodificato', size == (first[5], first[6]), 'header %dx%d decodificato %s' % (first[5], first[6], size), False)
    except Exception as e:
        chk('decodifica', False, repr(e))
    return 0 if all(ok or not req for _, ok, req in res) else 1


def selftest():
    sc4, sc3 = b'\0\0\0\1', b'\0\0\1'
    h = sc4 + b'\x40\x01\x0c' + sc4 + b'\x42\x01\x01' + sc3 + b'\x44\x01\xc0' + sc4 + b'\x26\x01\xaf'
    assert nal_types(h, HEVC) == [32, 33, 34, 19], nal_types(h, HEVC)
    assert has_params(nal_types(h, HEVC), HEVC) and is_idr(nal_types(h, HEVC), HEVC)
    p = sc4 + b'\x02\x01\xd0'
    assert nal_types(p, HEVC) == [1] and not is_idr([1], HEVC) and not has_params([1], HEVC)
    assert is_idr([20], HEVC)
    a = sc4 + b'\x67\x42' + sc4 + b'\x68\xce' + sc3 + b'\x65\x88'
    assert nal_types(a, H264) == [7, 8, 5] and has_params([7, 8, 5], H264) and is_idr([7, 8, 5], H264)
    assert nal_types(b'\x00\x00\x00\x00\x01', HEVC) == [] and nal_types(b'', H264) == []
    fr = [(0.5 + i * 0.1, 2, 0, 1, 1000 * i, 64, 64, 100, i % 5 == 0, b'') for i in range(11)]
    s = stats(fr, 2.0)
    assert s['n'] == 11 and s['keys'] == 3 and abs(s['key_interval'] - 0.5) < 1e-9
    assert s['fps'] == 5.5 and s['monotone'] and s['bps'] == 550.0
    fr[3] = fr[3][:4] + (0,) + fr[3][5:]
    assert not stats(fr, 2.0)['monotone']
    assert stats([], 1)['n'] == 0 and stats([], 1)['key_interval'] is None
    ev = [{'type': 'list_apps_resp'}, {'type': 'StartSessionResp', 'ok': False, 'message': 'no'}, {'type': 'session_started'}, {}]
    assert [keep_ctl(e) for e in ev] == [False, True, True, False]
    print('selftest ok')


if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        selftest(); sys.exit(0)
    if len(sys.argv) < 4:
        print(__doc__); sys.exit(1)
    sys.exit(run(sys.argv[1], int(sys.argv[2]), sys.argv[3],
                 sys.argv[4] if len(sys.argv) > 4 else 'com.apple.TextEdit',
                 float(sys.argv[5]) if len(sys.argv) > 5 else 10.0))
