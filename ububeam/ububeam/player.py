# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decodifica del video: appsrc -> parse -> decode -> RGBA -> Gdk.Texture (decodifica software, funziona su ogni GPU)."""
import gi
gi.require_version('Gdk', '4.0')
gi.require_version('Gst', '1.0')
from gi.repository import Gdk, GLib, Gst  # noqa: E402

Gst.init(None)


class Player:
    def __init__(self, codec, on_texture):
        enc, caps = ('h265parse', 'video/x-h265') if codec == 2 else ('h264parse', 'video/x-h264')
        self.pipe = Gst.parse_launch(
            f'appsrc name=src is-live=true format=time do-timestamp=true caps="{caps},stream-format=byte-stream,alignment=au" '
            f'! {enc} ! decodebin ! videoconvert ! video/x-raw,format=RGBA '
            '! appsink name=sink emit-signals=true sync=false max-buffers=2 drop=true')
        self.src = self.pipe.get_by_name('src')
        self.pipe.get_by_name('sink').connect('new-sample', self._sample)
        self.on_texture = on_texture
        self.pipe.set_state(Gst.State.PLAYING)

    def push(self, data):
        self.src.emit('push-buffer', Gst.Buffer.new_wrapped(data))

    def _sample(self, sink):
        s = sink.emit('pull-sample')
        buf = s.get_buffer()
        st = s.get_caps().get_structure(0)
        w, h = st.get_value('width'), st.get_value('height')
        ok, mi = buf.map(Gst.MapFlags.READ)
        if ok:
            data = GLib.Bytes.new(bytes(mi.data))
            buf.unmap(mi)
            GLib.idle_add(self.on_texture, Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8A8, data, w * 4))
        return Gst.FlowReturn.OK

    def stop(self):
        self.pipe.set_state(Gst.State.NULL)
