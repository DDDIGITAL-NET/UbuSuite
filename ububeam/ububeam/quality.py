# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Piano di qualita' del flusso (puro, niente GTK): da modalita', finestra e Mac calcola lato lungo, fps e kbps."""
import math

MAX_EDGE = 3840


def plan(mode, win_px, mac_native_px, rtt_ms=None):
    """mode 0 Auto/1 Alta/2 Equilibrata/3 Fluida/4 Bassa; win_px e mac_native_px = (w, h) fisici o None."""
    win = win_px if win_px and min(win_px) > 0 else None
    mac = mac_native_px if mac_native_px and min(mac_native_px) > 0 else None
    src = (mac or win if mode == 1 else win or mac) or (16, 9)   # solo per le proporzioni
    ratio = min(src) / max(src)
    if mode == 1:   # Alta: nativo del Mac (o della finestra se il Mac non e' noto)
        long_ = max(mac or win or (MAX_EDGE, 0))
    else:
        long_ = min(max(win) if win else 1920, max(mac) if mac else math.inf)
    long_ = min(-(-int(math.ceil(long_)) // 16) * 16, MAX_EDGE)
    fps = 60 if rtt_ms is None or rtt_ms <= 30 else 45 if rtt_ms <= 60 else 30
    if mode == 4:
        long_, fps = 1280, 30
    elif mode in (2, 3):
        long_, fps = min(long_, 1920), 60
    elif mode == 1:
        fps = 60
    kbps = min(max(long_ * round(long_ * ratio) * fps * 0.07 / 1000, 1500), 40000)
    if mode == 1:
        kbps = min(kbps * 1.5, 60000)
    elif mode == 3:
        kbps *= 0.7
    elif mode == 4:
        kbps = max(kbps / 2, 1000)
    return dict(mode=mode, long_edge=long_, fps=fps, kbps=int(kbps))
