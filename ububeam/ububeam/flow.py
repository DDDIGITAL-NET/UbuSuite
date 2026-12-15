# SPDX-FileCopyrightText: 2026 DDDIGITAL
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scelta Spento / Beam / UbuFlow e comando di UbuFlow, senza GTK. Stessa logica, stesso file di modalità e stesso
servizio della pagina «Beam on Mac» del Centro di UbuOS (centro_flow.py): i due restano d'accordo.

- Il motore di UbuFlow è un programma a parte (lan-mouse, GPL-3.0-or-later, https://github.com/feschber/lan-mouse):
  qui non c'è il suo codice. Si avvia solo in sottofondo come servizio utente e si comanda dal suo socket.
- Nessun tasto premuto passa di qui; l'uscita del motore va in /dev/null.
- Nei testi visibili si chiama sempre UbuFlow.
"""
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

from .i18n import N_

MODES = ("off", "apps", "mouse")
UNIT = "ubuos-ubuflow.service"
PORT = 4242
# (valore del motore, testo): il lato dello schermo da cui il puntatore passa all'altro computer
POSITIONS = [("left", N_("Left")), ("right", N_("Right")), ("top", N_("Above")), ("bottom", N_("Below"))]
EDGE_TEXT = {"left": N_("The pointer moves to the Mac from the left edge"),
             "right": N_("The pointer moves to the Mac from the right edge"),
             "top": N_("The pointer moves to the Mac from the top edge"),
             "bottom": N_("The pointer moves to the Mac from the bottom edge")}
# combinazione di rilascio predefinita (release_bind non impostato): i quattro tasti di sinistra
RELEASE_KEYS = ["Ctrl", N_("Shift"), "Super", "Alt"]


# ---------------------------------------------------------------- modalità
def mode_path():
    return Path.home() / ".config" / "ubuos" / "beam-on-mac.json"


def load_mode(path=None):
    try:
        m = json.loads(Path(path or mode_path()).read_text(encoding="utf-8")).get("mode")
    except (OSError, ValueError, AttributeError):
        return "off"
    return m if m in MODES else "off"


def save_mode(mode, path=None):
    if mode not in MODES:
        raise ValueError(mode)
    p = Path(path or mode_path())
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"mode": mode}), encoding="utf-8")
    os.replace(tmp, p)


def transition(old, new):
    """Passi, in ordine, per passare da una modalità all'altra. Prima si spegne, poi si accende: mai le due insieme.
    close_beam: chiude le finestre di UbuBeam; start_mouse/stop_mouse: servizio lan-mouse; wait_mouse_stopped: verifica
    che lan-mouse sia fermo prima di permettere «Connetti»."""
    if old == new:
        return []
    steps = []
    if old == "mouse":
        steps += ["stop_mouse", "wait_mouse_stopped"]
    if old == "apps":
        steps.append("close_beam")
    if new == "mouse":
        steps.append("start_mouse")
    return steps


def beam_allowed(mode):
    return mode == "apps"


# ---------------------------------------------------------------- servizio utente systemd
def lan_mouse_exe(which=shutil.which, home=None):
    exe = which("lan-mouse")
    if exe:
        return exe
    p = Path(home or Path.home()) / ".local" / "bin" / "lan-mouse"
    return str(p) if p.is_file() and os.access(p, os.X_OK) else None


def unit_path(home=None):
    return Path(home or Path.home()) / ".config" / "systemd" / "user" / UNIT


def unit_text(exe):
    """Servizio utente: parte con la sessione grafica se la modalità è «mouse»; se si chiude non riparte da solo."""
    return "\n".join([
        "[Unit]",
        "Description=UbuFlow",
        "PartOf=graphical-session.target",
        "After=graphical-session.target",
        "",
        "[Service]",
        "ExecStart={} daemon".format(exe),
        "Restart=no",
        "StandardOutput=null",
        "StandardError=null",
        "",
        "[Install]",
        "WantedBy=graphical-session.target",
        "",
    ])


def write_unit(exe, home=None):
    """Scrive il servizio solo se manca o è diverso. Ritorna True se il file è cambiato (serve daemon-reload)."""
    p, text = unit_path(home), unit_text(exe)
    try:
        if p.read_text(encoding="utf-8") == text:
            return False
    except OSError:
        pass
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)
    return True


def run(argv, timeout=10):
    """(codice, uscita) di un comando; (127, "") se non si avvia."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def start_mouse(exe, runner=run, home=None):
    """Scrive il servizio e lo accende (anche ai prossimi accessi). True se systemd l'ha accettato."""
    if write_unit(exe, home):
        runner(["systemctl", "--user", "daemon-reload"])
    return runner(["systemctl", "--user", "enable", "--now", UNIT])[0] == 0


def stop_mouse(runner=run):
    return runner(["systemctl", "--user", "disable", "--now", UNIT])[0] == 0


def service_state(runner=run):
    """"active", "inactive", "failed", "activating"... come systemctl is-active; "unknown" se systemctl non risponde."""
    rc, out = runner(["systemctl", "--user", "is-active", UNIT])
    return out or ("inactive" if rc else "unknown")


def wait_stopped(runner=run, tries=15, pause=0.2, sleep=time.sleep):
    """True quando il servizio non è più attivo (prima di permettere Beam)."""
    for _i in range(tries):
        if service_state(runner) not in ("active", "activating", "deactivating", "reloading"):
            return True
        sleep(pause)
    return False


# ---------------------------------------------------------------- firewall (la regola si aggiunge solo su richiesta)
def firewall_on(path="/etc/ufw/ufw.conf"):
    try:
        return "ENABLED=yes" in Path(path).read_text(encoding="utf-8").split()
    except (OSError, ValueError):
        return False


def firewall_source(host):
    """L'indirizzo IP del Mac, o None: nel comando entra solo un IP riconosciuto, mai il testo scritto dall'utente."""
    try:
        ip = ipaddress.ip_address((host or "").strip())
        return None if "%" in str(ip) else str(ip)
    except ValueError:
        return None


def firewall_args(host, port=PORT):
    ip = firewall_source(host)
    port = "{:d}".format(port)
    return ["allow", "from", ip, "to", "any", "port", port, "proto", "udp"] if ip else ["allow", port + "/udp"]


def firewall_allow(host, port=PORT, run=subprocess.run):
    """Aggiunge la regola con la richiesta di password di sistema (pkexec, senza shell).
    0 = aggiunta; 126 o 127 = password non data."""
    try:
        return run(["pkexec", "/usr/sbin/ufw", *firewall_args(host, port)], capture_output=True, timeout=300).returncode
    except (OSError, subprocess.SubprocessError):
        return 1


# ---------------------------------------------------------------- protocollo del socket di lan-mouse (righe JSON)
def socket_path(env=None):
    env = os.environ if env is None else env
    d = env.get("XDG_RUNTIME_DIR")
    return Path(d) / "lan-mouse-socket.sock" if d else None


def encode(req):
    return (json.dumps(req, separators=(",", ":")) + "\n").encode("utf-8")


# richieste (stesso formato JSON delle varianti FrontendRequest di lan-mouse 0.11)
SYNC, CREATE, SAVE = "Sync", "Create", "SaveConfiguration"
ENABLE_CAPTURE, ENABLE_EMULATION = "EnableCapture", "EnableEmulation"


def req_activate(h, on=True):
    return {"Activate": [h, bool(on)]}


def req_hostname(h, host):
    return {"UpdateHostname": [h, host]}


def req_position(h, pos):
    if pos not in [p for p, _t in POSITIONS]:
        raise ValueError(pos)
    return {"UpdatePosition": [h, pos]}


def req_authorize(desc, fp):
    return {"AuthorizeKey": [desc, fp]}


def req_unauthorize(fp):
    return {"RemoveAuthorizedKey": fp}


def new_state():
    return {"clients": {}, "capture": None, "emulation": None, "authorized": {}, "fingerprint": "",
            "attempts": [], "incoming": {}, "port": None, "error": "", "created": None}


def parse_line(line):
    """Evento da una riga del socket: (nome, dati) oppure None se la riga non è un evento valido."""
    try:
        e = json.loads(line)
    except (ValueError, TypeError):
        return None
    if isinstance(e, str):
        return e, None
    if isinstance(e, dict) and len(e) == 1:
        k, v = next(iter(e.items()))
        return k, v
    return None


def _client(entry):
    """(handle, config, stato) da [h, config, state]; None se malformato."""
    if isinstance(entry, list) and len(entry) == 3 and type(entry[0]) is int \
            and isinstance(entry[1], dict) and isinstance(entry[2], dict):
        return entry[0], entry[1], entry[2]
    return None


def apply(st, event):
    """Aggiorna lo stato con un evento del socket. Eventi sconosciuti o malformati: nessun cambio."""
    if not event:
        return st
    k, v = event
    if k in ("Created", "State"):
        c = _client(v)
        if c:
            st["clients"][c[0]] = (c[1], c[2])
            if k == "Created":
                st["created"] = c[0]
    elif k == "Enumerate" and isinstance(v, list):
        st["clients"] = {c[0]: (c[1], c[2]) for c in map(_client, v) if c}
    elif k == "Deleted" and type(v) is int:
        st["clients"].pop(v, None)
    elif k in ("CaptureStatus", "EmulationStatus") and v in ("Enabled", "Disabled"):
        st["capture" if k == "CaptureStatus" else "emulation"] = v == "Enabled"
    elif k == "AuthorizedUpdated" and isinstance(v, dict):
        st["authorized"] = {f: d for f, d in v.items() if isinstance(f, str) and isinstance(d, str)}
        st["attempts"] = [f for f in st["attempts"] if f not in st["authorized"]]
    elif k == "PublicKeyFingerprint" and isinstance(v, str):
        st["fingerprint"] = v
    elif k == "ConnectionAttempt" and isinstance(v, dict) and isinstance(v.get("fingerprint"), str):
        f = v["fingerprint"]
        if f not in st["attempts"] and f not in st["authorized"]:
            st["attempts"].append(f)
    elif k in ("DeviceConnected", "DeviceEntered") and isinstance(v, dict):
        if isinstance(v.get("addr"), str) and isinstance(v.get("fingerprint"), str):
            st["incoming"][v["addr"]] = v["fingerprint"]
    elif k == "IncomingDisconnected" and isinstance(v, str):
        st["incoming"].pop(v, None)
    elif k == "PortChanged" and isinstance(v, list) and v:
        st["port"] = v[0] if type(v[0]) is int else st["port"]
        st["error"] = v[1] if len(v) > 1 and isinstance(v[1], str) else st["error"]
    elif k == "Error" and isinstance(v, str):
        st["error"] = v
    return st


def mac_client(st, host):
    """Handle del client lan-mouse che punta al Mac (stesso hostname), oppure None."""
    h = (host or "").strip()
    for handle, (cfg, _s) in sorted(st["clients"].items()):
        if h and cfg.get("hostname") == h:
            return handle
    return None


def setup_requests(st, handle, host, pos):
    """Richieste per portare il client del Mac a indirizzo, posizione e attivo giusti (vuoto se è già a posto)."""
    cfg, state = st["clients"].get(handle, ({}, {}))
    out = []
    if cfg.get("hostname") != host:
        out.append(req_hostname(handle, host))
    if cfg.get("pos") != pos:
        out.append(req_position(handle, pos))
    if not state.get("active"):
        out.append(req_activate(handle, True))
    return out + [SAVE] if out else []


def mac_position(st, host, default="left"):
    h = mac_client(st, host)
    pos = st["clients"][h][0].get("pos") if h is not None else None
    return pos if pos in [p for p, _t in POSITIONS] else default


def connection(st, host):
    """"none" (nessun Mac configurato), "waiting" o "connected" (il Mac risponde o è entrato su questo schermo)."""
    h = mac_client(st, host)
    if h is None:
        return "none"
    _cfg, s = st["clients"][h]
    if s.get("active") and (s.get("active_addr") or s.get("alive")) or st["incoming"]:
        return "connected"
    return "waiting"


def permission(status, requested):
    """Stato di un permesso di GNOME: "granted", "pending" (chiesto, nessuna risposta), "denied" o "unknown"."""
    if status is True:
        return "granted"
    if requested:
        return "pending" if status is None else "denied"
    return "unknown"  # mai chiesto con un clic: «da concedere», non «negato»


HEX = set("0123456789abcdef")


def normalize_fp(text):
    """Impronta SHA-256 come la scrive lan-mouse (32 byte esadecimali minuscoli separati da «:»), o None."""
    t = "".join((text or "").split()).lower().replace("-", ":")
    if ":" not in t and len(t) == 64:
        t = ":".join(t[i:i + 2] for i in range(0, 64, 2))
    parts = t.split(":")
    if len(parts) == 32 and all(len(p) == 2 and set(p) <= HEX for p in parts):
        return t
    return None


def short_fp(fp):
    parts = (fp or "").split(":")
    return "{} … {}".format(":".join(parts[:4]), ":".join(parts[-3:])) if len(parts) > 8 else (fp or "")


class Link:
    """Collegamento bloccante al socket di lan-mouse (da usare in un thread). read_events() produce eventi finché
    il socket è aperto; send() scrive una richiesta. Nessun dato di input passa di qui."""

    def __init__(self, path=None, timeout=1.0):
        self.path, self.timeout, self.sock, self.buf = path or socket_path(), timeout, None, b""

    def connect(self):
        if not self.path:
            raise OSError("XDG_RUNTIME_DIR not set")
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        try:
            s.connect(str(self.path))
        except OSError:
            s.close()
            raise
        s.settimeout(None)
        self.sock = s
        return self

    def send(self, req):
        if self.sock:
            self.sock.sendall(encode(req))

    def read_events(self):
        while self.sock:
            while b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                ev = parse_line(line.decode("utf-8", "replace"))
                if ev:
                    yield ev
            try:
                data = self.sock.recv(65536)
            except OSError:
                data = b""
            if not data:
                self.close()
                return
            self.buf += data

    def close(self):
        s, self.sock = self.sock, None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)  # sblocca recv() in un altro thread
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
