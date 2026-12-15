# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collaudo offline decodifica: H.264 (codec 1) e HEVC (codec 2) Annex-B con parametri inline -> Player. Uso: codec.py --selftest"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import gi
gi.require_version('Gst', '1.0')
from gi.repository import GLib, Gst
Gst.init(None)

W, H, N = 320, 240, 60
ENC = {  # codec -> (encoder, props, parser, caps)
    1: ('x264enc', 'bframes=0 key-int-max=30 byte-stream=true tune=zerolatency', 'h264parse', 'video/x-h264'),
    2: ('x265enc', 'option-string=keyint=30:bframes=0:repeat-headers=1:no-open-gop=1 tune=zerolatency', 'h265parse', 'video/x-h265'),
}


def encode(codec):
    enc, props, parse, caps = ENC[codec]
    p = Gst.parse_launch(
        f'videotestsrc num-buffers={N} pattern=ball ! video/x-raw,width={W},height={H},framerate=15/1,format=I420 '
        f'! {enc} {props} ! {parse} config-interval=-1 ! {caps},stream-format=byte-stream,alignment=au '
        '! appsink name=s sync=false')
    s = p.get_by_name('s')
    p.set_state(Gst.State.PLAYING)
    aus = []
    while True:
        smp = s.emit('pull-sample')
        if smp is None:
            break
        b = smp.get_buffer()
        ok, mi = b.map(Gst.MapFlags.READ)
        aus.append(bytes(mi.data)); b.unmap(mi)
    p.set_state(Gst.State.NULL)
    return aus


def decode(codec, aus):
    from ububeam.player import Player
    r = {'n': 0, 'size': None}
    loop = GLib.MainLoop()

    def tex(t):
        r['n'] += 1; r['size'] = (t.get_width(), t.get_height()); return False
    pl = Player(codec, tex)
    it = iter(aus)

    def feed():
        d = next(it, None)
        if d is None:
            GLib.timeout_add(1500, loop.quit); return False
        pl.push(d); return True
    GLib.timeout_add(20, feed)
    GLib.timeout_add(20000, loop.quit)
    loop.run(); pl.stop()
    return r


def selftest():
    miss = [e for e in ('x264enc', 'x265enc', 'h264parse', 'h265parse', 'avdec_h264', 'avdec_h265')
            if not Gst.ElementFactory.find(e)]
    if miss:
        print('SKIP: plugin GStreamer mancanti:', ' '.join(miss)); return 0
    bad = 0
    for codec in (1, 2):
        aus = encode(codec)
        assert len(aus) >= N - 5, f'codec {codec}: solo {len(aus)} AU'
        for name, stream in (('intero', aus), ('senza IDR iniziale', aus[1:])):
            r = decode(codec, stream)
            ok = r['n'] > 0 and r['size'] == (W, H)
            print(f'codec {codec} {name}: AU={len(stream)} frame={r["n"]} size={r["size"]} -> {"OK" if ok else "FAIL"}')
            bad += not ok
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(selftest() if '--selftest' in sys.argv else print(__doc__) or 2)
