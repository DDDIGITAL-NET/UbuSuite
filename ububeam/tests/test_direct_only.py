# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""La libreria non deve contenere indirizzi di relay/STUN/coordinamento/aggiornatore.
Con una rete isolata (unshare -rn) verifica anche che codici e ticket siano rifiutati."""
import ctypes as C, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.environ.get('UBUBEAM_LIB') or os.path.join(ROOT, 'ffi/target/release/libububeam_ffi.so')
BAD = [b'1kb.ren', b'iroh.link', b'iroh-canary', b'bilibili', b'stun.miwifi', b'stun.qq', b'stun.cloudflare',
       b'api.github.com', b'onekb/OpenUU', b'dns.iroh', b'openuu_check_update']

if not os.path.isfile(LIB):
    print('SALTATO  test_direct_only: manca la libreria %s (compilala con packaging/build-ffi.sh o imposta UBUBEAM_LIB)' % LIB); sys.exit(0)
data = open(LIB, 'rb').read()
found = [b.decode() for b in BAD if b in data]
assert not found, found

L = C.CDLL(LIB)
L.openuu_runtime_create_with_dir.restype = C.c_void_p
L.openuu_runtime_create_with_dir.argtypes = [C.c_char_p, C.c_char_p]
L.openuu_connect_client.argtypes = [C.c_void_p, C.c_char_p, C.c_uint16, C.c_char_p] + [C.c_void_p] * 4
L.openuu_runtime_destroy.argtypes = [C.c_void_p]
with tempfile.TemporaryDirectory() as d:
    rt = L.openuu_runtime_create_with_dir(b'test', d.encode())
    assert rt
    for target in (b'123 456 789', b'123456789', b'openuu://abc'):
        assert L.openuu_connect_client(rt, target, 1, b'0000', None, None, None, None) == -5, target
    L.openuu_runtime_destroy(rt)
print('ok')
