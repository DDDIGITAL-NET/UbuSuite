# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Impostazioni di UbuBeam: JSON in ~/.config/ububeam, PIN nel portachiavi (libsecret), mai su disco in chiaro."""
import json
import os

import gi
gi.require_version('Secret', '1')
from gi.repository import Secret  # noqa: E402

PATH = os.path.expanduser('~/.config/ububeam/settings.json')
# 39581: la porta di serie di UbuBeam Host
DEFAULTS = {'host': '', 'port': 39581, 'quality': 0, 'cmd_as_ctrl': True, 'schema': 2}
SCHEMA = Secret.Schema.new('io.github.ubuthemes.UbuBeam', Secret.SchemaFlags.NONE,
                           {'host': Secret.SchemaAttributeType.STRING})


def load(path=PATH):
    d = dict(DEFAULTS)
    try:
        with open(path, encoding='utf-8') as f:
            raw = json.load(f)
        for k, v in raw.items():
            if k in DEFAULTS and type(v) is type(DEFAULTS[k]):   # tipo sbagliato: si tiene il default
                d[k] = v
        # fino alla 0.4.10 il 39481 veniva salvato anche senza sceglierlo; non distinguibile da chi l'ha scritto a mano
        if 'schema' not in raw and d['port'] == 39481:
            d['port'] = DEFAULTS['port']
    except (OSError, ValueError, AttributeError):
        pass   # file assente, rovinato o non un oggetto JSON: valori di default
    if not 0 <= d['quality'] <= 4:
        d['quality'] = DEFAULTS['quality']
    return d


def save(d, path=PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({k: d[k] for k in DEFAULTS if k in d}, f, indent=1)
    os.replace(tmp, path)   # scrittura atomica


def pin_get(host):
    if os.environ.get('UBUBEAM_PIN'):
        return os.environ['UBUBEAM_PIN']
    try:
        return Secret.password_lookup_sync(SCHEMA, {'host': host}, None) or ''
    except Exception:
        return ''


def pin_set(host, pin):
    try:
        if pin:
            Secret.password_store_sync(SCHEMA, {'host': host}, Secret.COLLECTION_DEFAULT, f'UbuBeam {host}', pin, None)
        else:
            Secret.password_clear_sync(SCHEMA, {'host': host}, None)
    except Exception:
        pass   # senza portachiavi il PIN va reinserito a ogni avvio
