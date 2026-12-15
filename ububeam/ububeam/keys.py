# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tastiera: evdev -> CGKeyCode macOS (posizione fisica) e modificatori. La tabella e' da verificare sul Mac."""
import re

from .i18n import N_, _

# (schema del messaggio cinese/inglese del core, testo da tradurre: {} = i gruppi catturati)
STATUS = [
    (r'正在解析目标地址 (.+?)\.\.\.', N_('Resolving address {}...')),
    (r'正在向 (.+?) 发起 QUIC 加密握手与身份验证', N_('Secure handshake and identity check with {}')),
    (r'connected to host: (.+?)(?: \(.*\))?$', N_('Connected to {}')),
    (r'disconnected from host', N_('Disconnected from the Mac')),
    (r'设备代码不存在或访问密码错误', N_('Wrong PIN')),
    (r'尝试次数过多', N_('Too many attempts, try again later')),
    (r'连接超时|重试连接超时', N_('Connection timed out: the Mac is not responding')),
    (r'握手超时', N_('Handshake timed out: the Mac is not responding')),
    (r'局域网直连未响应', N_('Local connection not answering')),
    (r'timed out', N_('Connection timed out: the Mac is not responding')),
    (r'DNS resolve failed|no IP addresses resolved', N_('Address not found: check the Mac’s address')),
]


def status_it(s):
    """Messaggi di stato del core (in cinese) -> lingua dell'utente; quelli non previsti restano com'e'."""
    for pat, msg in STATUS:
        if re.search(pat, s):
            return re.sub(pat, lambda m: _(msg).format(*m.groups()), s, count=1) if '{}' in msg else _(msg)
    return s.removeprefix('connect failed: ')


EVDEV_TO_CG = {
    1: 53, 2: 18, 3: 19, 4: 20, 5: 21, 6: 23, 7: 22, 8: 26, 9: 28, 10: 25, 11: 29, 12: 27, 13: 24, 14: 51, 15: 48,
    16: 12, 17: 13, 18: 14, 19: 15, 20: 17, 21: 16, 22: 32, 23: 34, 24: 31, 25: 35, 26: 33, 27: 30, 28: 36,
    30: 0, 31: 1, 32: 2, 33: 3, 34: 5, 35: 4, 36: 38, 37: 40, 38: 37, 39: 41, 40: 39, 41: 50, 43: 42,
    44: 6, 45: 7, 46: 8, 47: 9, 48: 11, 49: 45, 50: 46, 51: 43, 52: 47, 53: 44, 57: 49, 86: 10,
    59: 122, 60: 120, 61: 99, 62: 118, 63: 96, 64: 97, 65: 98, 66: 100, 67: 101, 68: 109, 87: 103, 88: 111,
    102: 115, 103: 126, 104: 116, 105: 123, 106: 124, 107: 119, 108: 125, 109: 121, 111: 117,
    42: 56, 54: 60, 56: 58, 100: 61,
}
# Ctrl/Super: con cmd_as_ctrl il tasto Ctrl (= ⌘ fisico per xkb) diventa Cmd, Super diventa Control.
MOD_CMD = {29: 55, 97: 54, 125: 59, 126: 62}
MOD_PLAIN = {29: 59, 97: 62, 125: 55, 126: 54}


def key_to_cg(evdev, cmd_as_ctrl=True):
    cg = EVDEV_TO_CG.get(evdev)
    return cg if cg is not None else (MOD_CMD if cmd_as_ctrl else MOD_PLAIN).get(evdev)   # CGKeyCode 0 e' il tasto A


def mods_of(shift, ctrl, alt, sup, cmd_as_ctrl=True):
    """Maschera: 1 Shift, 2 Ctrl, 4 Opt, 8 Cmd."""
    ctl, cmd = (2, 8) if not cmd_as_ctrl else (8, 2)
    return (1 if shift else 0) | (ctl if ctrl else 0) | (4 if alt else 0) | (cmd if sup else 0)
