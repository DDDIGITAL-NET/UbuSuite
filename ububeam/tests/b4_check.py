# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collaudo INPUT host Mac (B4). Uso: python3 -I tests/b4_check.py HOST PORT PIN [bundle_id=com.apple.TextEdit]
       python3 -I tests/b4_check.py --selftest   (offline: valida la sequenza)
Non legge l'esito: stampa una CHECKLIST da verificare a occhio su TextEdit (documento vuoto). Exit 2 = sessione non avviata."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from ububeam.keys import EVDEV_TO_CG, key_to_cg, mods_of

SHIFT = mods_of(True, False, False, False)
CMD = mods_of(False, True, False, False)          # Ctrl xkb = Cmd (maschera 8)
# evdev: lettere per riga, cifre, punteggiatura (ev, shift)
EV = {c: b + i for row, b in (('qwertyuiop', 16), ('asdfghjkl', 30), ('zxcvbnm', 44)) for i, c in enumerate(row)}
EV[' '] = 57
PUNCT = [('.', 52, 0), (',', 51, 0), (';', 39, 0), (':', 39, 1), ("'", 40, 0), ('-', 12, 0), ('=', 13, 0), ('/', 53, 0)]
NAMED = dict(Invio=28, Backspace=14, Tab=15, Esc=1, Su=103, Giu=108, Sx=105, Dx=106, Home=102, End=107, PgSu=104, PgGiu=109)
# passi: ('key', cg, mods) | ('hold', cg, mods, n) | ('mouse', fx, fy, kind, button, clicks, mods) | ('scroll', fx, fy, dx, dy) | ('pause', s)
# kind mouse: 0 move, 1 down, 2 up, 3 drag; button 0 sx, 2 dx. Posizioni frazionarie della finestra.
def K(ev, shift=0): return ('key', key_to_cg(ev), SHIFT if shift else 0)
def KM(ev, m): return ('key', key_to_cg(ev), m)

def build():
    """Lista di (gruppo, descrizione, [passi])."""
    P = ('pause', .3)
    click = lambda fx, fy, b=0, n=1: [('mouse', fx, fy, 1, b, n, 0), ('pause', .05), ('mouse', fx, fy, 2, b, n, 0)]
    return [
        ('click', 'click sinistro al centro', click(.5, .5) + [P]),
        ('testo', "'prova ubuntu'", [K(EV[c]) for c in 'prova ubuntu']),
        ('invio', 'Invio', [K(NAMED['Invio'])]),
        ('backspace', 'Backspace x3', [K(NAMED['Backspace'])] * 3),
        ('tab', 'Tab', [K(NAMED['Tab'])]),
        ('esc', 'Esc', [K(NAMED['Esc'])]),
        ('punteggiatura', ". , ; : ' - = / (':' con Shift)", [K(e, s) for _, e, s in PUNCT]),
        ('frecce', 'su giu sx dx', [K(NAMED[n]) for n in ('Su', 'Giu', 'Sx', 'Dx')]),
        ('navigazione', 'Home End PageUp PageDown', [K(NAMED[n]) for n in ('Home', 'End', 'PgSu', 'PgGiu')]),
        ('funzione', 'F1-F4', [K(e) for e in (59, 60, 61, 62)]),
        ('cmd', 'Cmd+A, Cmd+C, Cmd+V, Cmd+Z', [KM(e, CMD) for e in (30, 46, 47, 44)]),
        ('repeat', "tasto 'x' tenuto, repeat=True x5", [('hold', key_to_cg(EV['x']), 0, 5)]),
        ('scroll', 'verticale (giu 5, su 5) e orizzontale (dx 5, sx 5) a 50%,50%',
         [('scroll', .5, .5, 0, -5), ('scroll', .5, .5, 0, 5), ('scroll', .5, .5, 5, 0), ('scroll', .5, .5, -5, 0)]),
        ('drag', 'selezione: down (.2,.2), drag, up (.8,.2)',
         [('mouse', .2, .2, 1, 0, 1, 0), ('pause', .1)] + [('mouse', .2 + .1 * i, .2, 3, 0, 1, 0) for i in range(1, 7)] +
         [('mouse', .8, .2, 2, 0, 1, 0)]),
        ('doppio', 'doppio clic al centro (seleziona parola)', click(.5, .5, 0, 1) + click(.5, .5, 0, 2)[0:3]),
        ('destro', 'click destro al centro (menu contestuale)', click(.5, .5, 2)),
    ]

CHECKLIST = [
    "Test: documento TextEdit vuoto (testo semplice, correzione automatica disattivata se possibile).",
    "click: cursore al centro/nel testo, finestra attiva.",
    "testo: 'prova ubuntu' (TextEdit puo' maiuscolare la P: autocorrezione, non errore).",
    "invio: nuova riga. backspace x3: tolto 3 caratteri. tab: rientro/tabulazione. esc: nessun effetto/chiude completamento.",
    "punteggiatura: . , ; : ' - = /  nell'ordine (':' deve essere due punti, non punto e virgola).",
    "frecce/Home/End/PageUp/PageDown: cursore si sposta (su/giu', riga inizio/fine, pagina).",
    "F1-F4: nessun carattere nel testo (possibili effetti di sistema: luminosita'/Mission Control).",
    "Cmd+A seleziona tutto, Cmd+C copia, Cmd+V incolla (sostituisce la selezione), Cmd+Z annulla l'incolla.",
    "repeat: 'xxxxxx' (1 + 5 ripetizioni; almeno 5 x consecutive).",
    "scroll: contenuto scorre su/giu' e di lato (serve testo lungo per vederlo).",
    "drag: testo tra 20% e 80% della finestra selezionato. doppio clic: parola selezionata.",
    "destro: compare il menu contestuale (poi Esc sul Mac).",
]

def selftest():
    ok_mods = {mods_of(s, c, a, u) for s in (0, 1) for c in (0, 1) for a in (0, 1) for u in (0, 1)}
    n = 0
    for g, d, steps in build():
        assert steps, f'gruppo vuoto: {g}'
        for st in steps:
            n += 1
            t = st[0]
            if t in ('key', 'hold'):
                assert st[1] is not None and 0 <= st[1] <= 127, f'CGKeyCode non valido {st} in {g}'
                assert st[2] in ok_mods, f'mods incoerenti {st} in {g}'
            elif t in ('mouse', 'scroll'):
                assert 0 <= st[1] <= 1 and 0 <= st[2] <= 1, f'posizione {st} in {g}'
                if t == 'mouse': assert st[3] in (0, 1, 2, 3) and st[4] in (0, 1, 2) and st[5] >= 1 and st[6] in ok_mods, st
            elif t == 'pause': assert st[1] >= 0
            else: raise AssertionError(f'passo ignoto {st}')
    assert key_to_cg(30) == 0 and ('key', 0, CMD) == KM(30, CMD)   # A = 0, Cmd+A = (0, 8)
    assert dict((c, s) for c, _, s in PUNCT)[':'] == 1 and SHIFT == 1 and CMD == 8
    print(f'selftest ok: {len(build())} gruppi, {n} passi')

def run(host, port, pin, bundle):
    from ububeam.core import Core
    st, apps, topo, frames, resp = [], [], {}, [0], []
    def ctrl(e):
        t = e.get('type')
        if t == 'list_apps_resp': apps[:] = e['apps']
        elif t == 'start_session_resp': resp.append(e)
        elif t == 'window_topology':
            for w in e['windows']: topo[w['window_id']] = (w['width'], w['height'], w['title'])
    c = Core(os.path.join(os.environ.get('TMPDIR', '/tmp'), 'ububeam-b4'), 'UbuBeam-b4')
    c.connect(host, port, pin, ctrl, lambda *a: frames.__setitem__(0, frames[0] + 1), lambda s: st.append(s))
    time.sleep(4); c.apps(False); time.sleep(2)
    c.start(bundle, 0)
    for _ in range(80):
        if resp or frames[0]: break
        time.sleep(.1)
    r = resp[0] if resp else {}
    if r.get('ok') is False or not (r.get('ok') or frames[0] or topo):
        print('sessione non avviata (host senza B3/B4)', {k: r.get(k) for k in ('ok', 'error')}); c.close(); return 2
    time.sleep(2)
    win = r.get('primary_window_id') or next(iter(topo), 0)
    w, h, title = topo.get(win, (800, 600, '?'))
    print('sessione: finestra', win, title, w, 'x', h, '| frame', frames[0])
    def key(code, mods=0):
        c.key(win, code, True, False, mods); time.sleep(.03); c.key(win, code, False, False, 0); time.sleep(.06)
    for g, d, steps in build():
        print(f'[{g}] invio: {d}')
        for s in steps:
            t = s[0]
            if t == 'key': key(s[1], s[2])
            elif t == 'hold':
                c.key(win, s[1], True, False, s[2])
                for _ in range(s[3]): time.sleep(.05); c.key(win, s[1], True, True, s[2])
                c.key(win, s[1], False, False, 0); time.sleep(.1)
            elif t == 'mouse': c.mouse(win, s[1] * w, s[2] * h, *s[3:]); time.sleep(.04)
            elif t == 'scroll': c.scroll(win, s[1] * w, s[2] * h, s[3], s[4]); time.sleep(.15)
            else: time.sleep(s[1])
        time.sleep(.3)
    time.sleep(1); c.stop(win); time.sleep(1); c.close()
    print('\nCHECKLIST (da verificare sul Mac):'); [print(' [ ]', x) for x in CHECKLIST]
    return 0

if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['--selftest']: selftest()
    elif len(a) in (3, 4): sys.exit(run(a[0], int(a[1]), a[2], a[3] if len(a) > 3 else 'com.apple.TextEdit'))
    else: sys.exit(__doc__)
