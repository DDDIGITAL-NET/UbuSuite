# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Binding ctypes per libububeam_ffi (API client di openuu-core, MIT, (c) 2026 onekb)."""
import ctypes as C
import json
import os

_KEEP = []   # callback ctypes mai liberate: un thread del core potrebbe chiamarle dopo runtime_destroy
CTRL_CB = C.CFUNCTYPE(None, C.c_void_p, C.c_char_p)
VIDEO_CB = C.CFUNCTYPE(None, C.c_void_p, C.c_uint8, C.c_uint8, C.c_uint32, C.c_uint64,
                       C.c_uint16, C.c_uint16, C.POINTER(C.c_uint8), C.c_size_t)
STATUS_CB = C.CFUNCTYPE(None, C.c_void_p, C.c_char_p)

_HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATHS = [os.environ.get('UBUBEAM_LIB', ''),
             os.path.join(_HERE, 'libububeam_ffi.so'),
             os.path.join(_HERE, '../ffi/target/release/libububeam_ffi.so')]


def _load():
    for p in LIB_PATHS:
        if p and os.path.exists(p):
            return C.CDLL(p)
    raise FileNotFoundError('libububeam_ffi.so not found: build ububeam/ffi with cargo build --release')


class Core:
    """Un client verso un host. Le callback arrivano da thread del core: il chiamante deve rimandarle al thread GTK."""

    def __init__(self, config_dir, device_name='UbuBeam'):
        self.lib = _load()
        L = self.lib
        L.openuu_runtime_create_with_dir.restype = C.c_void_p
        L.openuu_runtime_create_with_dir.argtypes = [C.c_char_p, C.c_char_p]
        L.openuu_connect_client.restype = C.c_int32
        L.openuu_connect_client.argtypes = [C.c_void_p, C.c_char_p, C.c_uint16, C.c_char_p,
                                            CTRL_CB, VIDEO_CB, STATUS_CB, C.c_void_p]
        L.openuu_start_remote_session.argtypes = [C.c_void_p, C.c_char_p, C.c_uint32]
        L.openuu_stop_remote_session.argtypes = [C.c_void_p, C.c_uint32]
        L.openuu_request_app_list_ex.argtypes = [C.c_void_p, C.c_bool]
        L.openuu_request_keyframe.argtypes = [C.c_void_p, C.c_uint32]
        L.openuu_send_mouse_event.argtypes = [C.c_void_p, C.c_uint32, C.c_float, C.c_float,
                                              C.c_uint8, C.c_uint32, C.c_uint32, C.c_uint32]
        L.openuu_send_scroll_event.argtypes = [C.c_void_p, C.c_uint32, C.c_float, C.c_float,
                                               C.c_float, C.c_float, C.c_bool, C.c_uint32]
        L.openuu_send_key_event.argtypes = [C.c_void_p, C.c_uint32, C.c_uint32, C.c_bool, C.c_bool, C.c_uint32]
        L.openuu_send_text_commit.argtypes = [C.c_void_p, C.c_uint32, C.c_char_p]
        L.openuu_send_resize_window.argtypes = [C.c_void_p, C.c_uint32, C.c_float, C.c_float]
        L.openuu_send_stream_quality.argtypes = [C.c_void_p, C.c_uint32, C.c_uint32, C.c_uint32, C.c_uint32, C.c_bool, C.c_bool]
        L.openuu_disconnect.argtypes = [C.c_void_p]
        L.openuu_runtime_destroy.argtypes = [C.c_void_p]
        os.makedirs(config_dir, exist_ok=True)
        self.rt = L.openuu_runtime_create_with_dir(device_name.encode(), config_dir.encode())
        if not self.rt:
            raise RuntimeError('openuu runtime not created')
        # identity.json ha le chiavi private del dispositivo e il core lo scrive con i permessi di default
        for path, mode in ((config_dir, 0o700), (os.path.join(config_dir, 'identity.json'), 0o600)):
            try:
                os.chmod(path, mode)
            except OSError:
                pass
        self._cbs = None

    def connect(self, host, port, pin, on_control, on_video, on_status):
        """on_control(dict), on_video(codec, flags, window_id, ts_us, w, h, bytes), on_status(str)."""
        # il core passa a «connessione smart» (relay pubblici) con un codice a 9 cifre o un ticket openuu://: vietato
        h = host.strip()
        if h.lower().startswith('openuu:') or (h and all(c.isdigit() or c in ' -' for c in h) and sum(c.isdigit() for c in h) == 9):
            raise ValueError('IP address or host name only: codes and tickets (relay) are not allowed')

        def ctrl(_ctx, s):
            try:
                on_control(json.loads(s.decode('utf-8', 'replace')))
            except Exception as e:  # una callback non deve mai far cadere il core
                print('on_control:', e)

        def video(_ctx, codec, flags, win, ts, w, h, ptr, n):
            try:
                on_video(codec, flags, win, ts, w, h, C.string_at(ptr, n))
            except Exception as e:
                print('on_video:', e)

        def status(_ctx, s):
            try:
                on_status(s.decode('utf-8', 'replace'))
            except Exception as e:
                print('on_status:', e)

        self._cbs = (CTRL_CB(ctrl), VIDEO_CB(video), STATUS_CB(status))
        _KEEP.append(self._cbs)
        return self.lib.openuu_connect_client(self.rt, host.encode(), port, pin.encode(), *self._cbs, None)

    def apps(self, installed=False):
        return self.lib.openuu_request_app_list_ex(self.rt, installed)

    def start(self, bundle_id, window_id=0):
        return self.lib.openuu_start_remote_session(self.rt, bundle_id.encode(), window_id)

    def stop(self, window_id):
        return self.lib.openuu_stop_remote_session(self.rt, window_id)

    def keyframe(self, window_id):
        return self.lib.openuu_request_keyframe(self.rt, window_id)

    def mouse(self, win, x, y, kind, button=0, clicks=1, mods=0):
        return self.lib.openuu_send_mouse_event(self.rt, win, x, y, kind, button, clicks, mods)

    def scroll(self, win, x, y, dx, dy, mods=0):
        return self.lib.openuu_send_scroll_event(self.rt, win, x, y, dx, dy, False, mods)

    def key(self, win, code, down, repeat=False, mods=0):
        return self.lib.openuu_send_key_event(self.rt, win, code, down, repeat, mods)

    def text(self, win, s):
        return self.lib.openuu_send_text_commit(self.rt, win, s.encode())

    def resize(self, win, w, h):
        return self.lib.openuu_send_resize_window(self.rt, win, w, h)

    def quality(self, mode, long_edge=0, fps=0, kbps=0):
        """mode: 0 auto, 1 alta, 2 equilibrata, 3 fluida, 4 bassa; 0 = lascia decidere al Mac."""
        return self.lib.openuu_send_stream_quality(self.rt, mode, long_edge, fps, kbps, True, False)

    def disconnect(self):
        self.lib.openuu_disconnect(self.rt)

    def close(self):
        self.disconnect()
        self.lib.openuu_runtime_destroy(self.rt)
        self.rt = None
