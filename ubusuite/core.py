# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 DDDIGITAL
"""Tutto ciò che UbuSuite fa senza privilegi e senza finestra: scansione, deposito, piano, istantanee."""
import fcntl
import json
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .i18n import N_, _

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "ubusuite"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "ubusuite"
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "ubusuite"
LOG = STATE / "registro.log"
ETC = Path("/etc/ubusuite")
HELPER = "/usr/libexec/ubusuite/ubusuite-helper"
MARGINE = 500 * 10**6
ISTANTANEA = 5 * 10**6
SUPPORTATI = ("24.04", "26.04")
# valore predefinito di HOST_MAC in deposito.conf; HOST_MAC vuoto toglie il collegamento
HOST_MAC = ""


@dataclass(frozen=True)
class App:
    id: str
    nome: str
    frase: str
    nota: str = ""
    avviso: str = ""  # frase lunga nella scheda e nel riepilogo

    @property
    def pacchetti(self):
        if self.id == "terminali":
            return ("ubu-terminali-colori",)
        if self.id == "themes":  # con dock e widget: i due nuclei (le estensioni) vanno e vengono con lei
            return ("ubuthemes", "ubudock-core", "ubuwidgets-core")
        if self.id in ("padlock", "remote", "shift"):  # un pacchetto solo, senza -core
            return (f"ubu{self.id}",)
        return (f"ubu{self.id}", f"ubu{self.id}-core")

    @property
    def principale(self):
        return self.pacchetti[0]


APPS = (
    App("beam", "UbuBeam", N_("Le app del Mac, qui"), N_("Serve un Mac"),
        N_("Serve anche UbuBeam Host sul Mac. In casa basta la stessa rete. Fuori casa aggiungi UbuScale (e Tailscale sul Mac).")),
    App("cleaner", "UbuCleaner", N_("Libera spazio")),
    App("decker", "UbuDecker", N_("Il tablet come pulsantiera")),
    App("engine", "UbuEngine", N_("Modelli AI sul computer"), N_("Motore e modelli a parte")),
    App("padlock", "UbuPadlock", N_("Chiavette chiuse a chiave"), N_("Versione beta"),
        N_("È una versione beta: provala con copie dei tuoi file, non con l’unica copia.")),
    App("remote", "UbuRemote", N_("Il computer dal telefono"), N_("Resta spenta finché non la attivi"),
        N_("Controlla il computer dal telefono, solo con le azioni che scegli tu. Dopo l’installazione resta spenta: la attivi tu dalla sua app.")),
    App("scale", "UbuScale", N_("I tuoi dispositivi vicini"), N_("Serve Tailscale")),
    App("shift", "UbuShift", N_("Copie di sistema nel tempo"), N_("Installa anche Timeshift")),
    App("themes", "UbuThemes", N_("Temi, dock e widget"), N_("Poi esci e rientra")),
)
TERMINALI = App("terminali", N_("Terminale a Colori"), N_("Profili colorati per il terminale"))
TUTTE = APPS + (TERMINALI,)
PER_ID = {a.id: a for a in TUTTE}
NON_PRESCELTE = ("beam", "engine", "padlock", "remote", "shift", "terminali")
BLUR = "ubuos-blur-my-shell"


def da_togliere(app, presenti):
    """Pacchetti da togliere con l'app. Il Blur my Shell di UbuOS va via con UbuThemes, ma non se lo usa UbuOS o il suo
    Centro; quello messo dall'utente sta in ~/.local e apt non lo tocca."""
    di_sistema = "ubu-desktop" in presenti or "ubuos-centro" in presenti
    return app.pacchetti + ((BLUR,) if app.id == "themes" and not di_sistema else ())


# spegne Liquid/Vetro col motore del Centro che UbuThemes porta con sé: senza blur resterebbero superfici trasparenti
VETRO_SPENTO = "import sys;sys.path.insert(0,'/usr/share/ubuthemes/centro');import centro_vetro as v;x=v.Vetro();print(x.level());x.apply('off');from gi.repository import Gio;Gio.Settings.sync()"
VETRO_RIACCESO = VETRO_SPENTO.replace("print(x.level());x.apply('off')", "x.apply(sys.argv[1])")
ESTENSIONI = {"dock": "ubudock@ubuthemes.github.io", "widgets": "ubuwidgets@ubuthemes.github.io"}


def corri(cmd, timeout=120, **kw):
    """(codice, uscita) senza eccezioni: un comando mancante è un dato che non si legge."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout,
                           **{"env": {**os.environ, "LC_ALL": "C.UTF-8", "LANGUAGE": "C"}, **kw})
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)
    return p.returncode, p.stdout + p.stderr


def registra(riga):
    try:
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        if LOG.exists() and LOG.stat().st_size > 2_000_000:
            LOG.replace(LOG.with_suffix(".log.1"))
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + anonimo(riga) + "\n")
    except OSError:
        pass


def anonimo(testo):
    testo = testo.replace(str(HOME), "~")
    return re.sub(rf"\b{re.escape(HOME.name)}\b", "utente", testo) if len(HOME.name) > 2 else testo


def peso(byte):
    mb = byte / 10**6
    if mb >= 10000:
        return f"{mb / 1000:.0f} GB"
    return f"{mb:.0f} MB" if mb >= 10 else f"{mb:.1f} MB".replace(".", _(","))


# ---- preferenze

PREDEFINITE = {"controlla": True, "istantanea": True, "aspetto": "auto", "avviato": False, "scelta": []}


def preferenze():
    try:
        d = json.loads((DATA / "preferenze.json").read_text())
        return {**PREDEFINITE, **{k: v for k, v in d.items() if k in PREDEFINITE and type(v) is type(PREDEFINITE[k])}}
    except (OSError, ValueError, AttributeError):
        return dict(PREDEFINITE)


def salva_preferenze(p):
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "preferenze.json").write_text(json.dumps(p))
    except OSError as e:
        registra(f"preferenze non salvate: {e}")


# ---- scansione

def os_release(path="/etc/os-release"):
    try:
        return dict((k, v.strip('"')) for k, _s, v in (r.partition("=") for r in Path(path).read_text().splitlines()) if _s)
    except OSError:
        return {}


def gnome():
    m = re.search(r"GNOME Shell (\d+)", corri(["gnome-shell", "--version"])[1])
    return m.group(1) if m else ""


def spazio():
    d = shutil.disk_usage("/")
    return d.free, d.total


def memoria():
    try:
        kb = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
        return f"{round(kb / 1024**2)} GB"
    except (OSError, AttributeError):
        return "?"


def grafica():
    nomi = {"0x8086": "Intel", "0x1002": "AMD", "0x10de": "NVIDIA", "0x1af4": "Virtio", "0x106b": "Apple"}
    trovate = []
    for f in sorted(Path("/sys/class/drm").glob("card?/device/vendor")):
        try:
            trovate.append(nomi.get(f.read_text().strip(), _("Altra")))
        except OSError:
            pass
    return " + ".join(dict.fromkeys(trovate)) or _("Non rilevata")


def impostazione_shell(chiave):
    c, out = corri(["gsettings", "get", "org.gnome.shell", chiave])
    return re.findall(r"'([^']+)'", out) if c == 0 else []


def estensioni():
    return len(impostazione_shell("enabled-extensions"))


def installati():
    """{pacchetto: versione} dei pacchetti Ubu presenti."""
    c, out = corri(["dpkg-query", "-W", "-f=${db:Status-Abbrev}\t${Package}\t${Version}\n", "ubu*"])
    # "ubu*" prende anche ubuntu-desktop, ubuntu-minimal…: non sono app Ubu
    return {n: v for s, n, v in (r.split("\t") for r in out.splitlines() if r.count("\t") == 2)
            if s[1:2] == "i" and not n.startswith("ubuntu")}


def su_ubuos(release=None, pacchetti=None):
    release = os_release() if release is None else release
    pacchetti = installati() if pacchetti is None else pacchetti
    return release.get("ID") == "ubuos" or "ubuos-centro" in pacchetti


def ostacolo(release, versione_gnome, arch):
    """None se il computer va bene, altrimenti 'ubuos' | 'ubuntu' | 'gnome' | 'arch'."""
    if su_ubuos(release):
        return "ubuos"
    if release.get("ID") != "ubuntu" or release.get("VERSION_ID") not in SUPPORTATI:
        return "ubuntu"
    if arch != "amd64":
        return "arch"
    return None if versione_gnome else "gnome"


# ---- deposito

def configurazione():
    """Valori di /etc/ubusuite/deposito.conf; 'pronto' solo con URI e chiave (le regole vere stanno nell'aiutante)."""
    v = {}
    try:
        for r in (ETC / "deposito.conf").read_text().splitlines():
            k, s, val = r.strip().partition("=")
            if s and not k.startswith("#"):
                v[k.strip()] = val.strip()
    except OSError:
        pass
    chiave = next((str(k) for k in (ETC / "chiave.asc", ETC / "chiave.gpg") if k.is_file() and k.stat().st_size), "")
    v["chiave"] = chiave
    uri = v.get("URI", "")
    v["pronto"] = bool(chiave and uri.startswith(("https://", "file://")) and v.get("SUITE"))
    host = v.get("HOST_MAC", HOST_MAC)
    v["HOST_MAC"] = host if re.fullmatch(r"https://[^\s\"'<>]+", host) else ""
    return v


class ErroreDeposito(Exception):
    def __init__(self, codice, testo=""):
        super().__init__(testo)
        self.codice = codice


def _collega(cartella, voluti):
    """Collegamenti uguali a `voluti`, senza togliere quelli già giusti: un altro processo può leggerli ora."""
    for f in cartella.iterdir():
        if f.is_symlink() and voluti.get(f.name) != f.readlink():
            f.unlink()
    for nome, bersaglio in voluti.items():
        if not os.path.lexists(cartella / nome):
            (cartella / nome).symlink_to(bersaglio)


class Deposito:
    """Indici di apt in una cartella dell'utente: stesse verifiche di firma di apt, senza password."""

    def __init__(self):
        self.radice = CACHE / "apt"

    def _prepara(self):
        conf = configurazione()
        if not conf["pronto"]:
            raise ErroreDeposito("configurazione")
        r = self.radice
        for d in ("lists/partial", "cache/archives/partial", "sources", "prefs"):
            (r / d).mkdir(parents=True, exist_ok=True)
        # indici di Ubuntu già scaricati dal sistema: si leggono con un collegamento, non si riscaricano
        nostro = conf["URI"].split("://", 1)[1].rstrip("/").replace("/", "_") + "_dists_"
        _collega(r / "lists", {f.name: f for f in Path("/var/lib/apt/lists").glob("*_*")
                               if not f.name.startswith(nostro)})
        _collega(r / "sources", {f.name: f for f in Path("/etc/apt/sources.list.d").glob("*")
                                 if f.suffix in (".list", ".sources") and f.name != "ubusuite.sources"})
        suite, uri = conf["SUITE"], conf["URI"]
        testo = f"Types: deb\nURIs: {uri}\nSuites: {suite}\n"
        if not suite.endswith("/"):
            testo += f"Components: {conf.get('COMPONENTI') or 'main'}\n"
        nuovo = r / "ubusuite.sources.nuovo"
        nuovo.write_text(testo + f"Signed-By: {conf['chiave']}\n")
        nuovo.replace(r / "sources/ubusuite.sources")

    def _opzioni(self, solo_ubu=False):
        r = self.radice
        o = {"Dir::State::Lists": r / "lists", "Dir::Cache": r / "cache", "Debug::NoLocking": "1",
             "APT::Get::AllowUnauthenticated": "false", "Acquire::AllowInsecureRepositories": "false"}
        if solo_ubu:
            o |= {"Dir::Etc::SourceList": r / "sources/ubusuite.sources", "Dir::Etc::SourceParts": "-",
                  "APT::Get::List-Cleanup": "0", "APT::Update::Error-Mode": "any"}
        else:
            o["Dir::Etc::SourceParts"] = r / "sources"
        return [x for k, v in o.items() for x in ("-o", f"{k}={v}")]

    def aggiorna(self):
        self.radice.mkdir(parents=True, exist_ok=True)
        # timer e finestra usano la stessa cartella e apt qui non blocca (Debug::NoLocking): uno per volta
        with open(self.radice / "blocco", "w") as blocco:
            fcntl.flock(blocco, fcntl.LOCK_EX)
            self._prepara()
            c, out = corri(["apt-get", *self._opzioni(solo_ubu=True), "update"], timeout=180)
        registra("indice del deposito: " + ("ok" if c == 0 else out.strip()))
        if c:
            firma = re.search(r"NO_PUBKEY|BADSIG|EXPKEYSIG|not signed|signature|Missing key|OpenPGP|Hash Sum", out, re.I)
            raise ErroreDeposito("firma" if firma else "rete", out)

    def candidati(self, pacchetti):
        """{pacchetto: versione candidata} per quelli che il deposito o il sistema offrono."""
        c, out = corri(["apt-cache", *self._opzioni(), "policy", *pacchetti])
        trovati, nome = {}, None
        for r in out.splitlines():
            if r and not r[0].isspace():
                nome = r.rstrip(":")
            elif r.strip().startswith("Candidate:") and "(none)" not in r:
                trovati[nome] = r.split(":", 1)[1].strip()
        return trovati

    def versioni(self, pacchetto):
        c, out = corri(["apt-cache", *self._opzioni(), "madison", pacchetto])
        return {r.split("|")[1].strip() for r in out.splitlines() if r.count("|") >= 2}

    def schede(self, voci):
        """{(pacchetto, versione): campi} letti dall'indice firmato."""
        if not voci:
            return {}
        c, out = corri(["apt-cache", *self._opzioni(), "show", "--no-all-versions",
                        *[f"{n}={v}" for n, v in voci]])
        schede = {}
        for blocco in out.split("\n\n"):
            d = dict((k, v.strip()) for k, s, v in (r.partition(":") for r in blocco.splitlines() if r[:1].strip()) if s)
            if "Package" in d:
                schede.setdefault((d["Package"], d.get("Version", "")), d)
        return schede

    def simula(self, richieste):
        """(riuscita, {pacchetto: versione} da installare, uscita) di apt-get -s."""
        c, out = corri(["apt-get", *self._opzioni(), "-s", "install", "--no-remove", *richieste])
        nuovi = dict(re.findall(r"^Inst (\S+) (?:\[[^\]]*\] )?\((\S+)", out, re.M))
        return c == 0, nuovi, out

    def pesi(self, richieste, presenti):
        """(da scaricare, da occupare) in byte, secondo apt, compresi i componenti di Ubuntu."""
        ok, nuovi, out = self.simula(richieste)
        if not ok:
            raise ErroreDeposito("dipendenze", out)
        scarica = occupa = 0
        schede = self.schede(list(nuovi.items()))
        for (nome, _v), d in schede.items():
            scarica += int(d.get("Size", 0))
            occupa += int(d.get("Installed-Size", 0)) * 1024
            if nome in presenti:
                c, vecchio = corri(["dpkg-query", "-W", "-f=${Installed-Size}", nome])
                occupa -= int(vecchio) * 1024 if c == 0 and vecchio.isdigit() else 0
        return scarica, max(occupa, 0), nuovi

    def catalogo(self, versione_gnome=""):
        """{id: {versione, peso, ok, motivo}} per le app che il deposito offre."""
        cand = self.candidati([p for a in TUTTE for p in a.pacchetti])
        schede = self.schede([(n, v) for n, v in cand.items()])
        esito = {}
        for a in TUTTE:
            if not all(p in cand for p in a.pacchetti):
                continue
            kb = sum(int(schede.get((p, cand[p]), {}).get("Installed-Size", 0)) for p in a.pacchetti)
            ok, _n, out = self.simula(list(a.pacchetti))
            motivo = ""
            if not ok:
                motivo = (_("Non su GNOME {v}").format(v=versione_gnome) if "gnome-shell" in out
                          else _("Mancano componenti di Ubuntu"))
            esito[a.id] = {"versione": cand[a.principale], "peso": kb * 1024, "ok": ok, "motivo": motivo}
        return esito


def confronta(a, b):
    """True se la versione a è più nuova di b (regole di dpkg)."""
    return corri(["dpkg", "--compare-versions", a, "gt", b])[0] == 0


def aggiornabili(catalogo, presenti):
    return [a for a in TUTTE if a.id in catalogo and a.principale in presenti
            and confronta(catalogo[a.id]["versione"], presenti[a.principale])]


def spazio_richiesto(scarica, occupa):
    return scarica + occupa + ISTANTANEA + MARGINE


# ---- aiutante

def comando_aiutante():
    # UBUSUITE_HELPER serve alle prove: cambia solo quale comando lancia la finestra, senza privilegi
    finto = os.environ.get("UBUSUITE_HELPER")
    return [finto] if finto else ["pkexec", HELPER]


class Aiutante:
    """Una richiesta all'aiutante: righe @… passate a `evento`, tutto nel registro."""

    def __init__(self, voci, evento):
        self.voci, self.evento, self.p = voci, evento, None

    def esegui(self):
        """'' se riuscito, altrimenti il codice d'errore."""
        registra("aiutante: " + " ".join(self.voci))
        prima = ""
        if "-" + BLUR in self.voci:  # prima di togliere: dopo il motore non c'è più
            codice, prima = corri(["python3", "-c", VETRO_SPENTO])
            registra("vetro spento: %s %s" % (codice, prima))
        errore = self._chiedi()
        livello = prima.split()[0] if prima.split() else ""
        if errore and livello in ("light", "glass", "liquid"):  # niente tolto (password annullata): com'era
            registra("vetro riacceso: %s %s" % corri(["python3", "-c", VETRO_RIACCESO, livello]))
        return errore

    def _chiedi(self):
        try:
            self.p = subprocess.Popen([*comando_aiutante(), "apply", *self.voci], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        except OSError as e:
            registra(str(e))
            return "interno"
        errore, causa, finito = "", "", False
        for riga in self.p.stdout:
            riga = riga.rstrip("\n")
            registra(riga)
            if riga.startswith("@"):
                parola, _s, resto = riga[1:].partition(" ")
                if parola == "errore":
                    errore = resto.split(" ")[0]
                elif parola == "causa":
                    causa = resto
                elif parola == "fine":
                    finito = True
                self.evento(parola, resto)
        c = self.p.wait()
        for f in (self.p.stdin, self.p.stdout):
            try:
                f.close()
            except OSError:
                pass
        self.causa = causa
        if finito and c == 0:
            return ""
        if c in (126, 127) and not errore:
            return "password"  # finestra di polkit chiusa o autorizzazione negata
        return errore or "interno"

    def ferma(self):
        try:
            self.p.stdin.write("stop\n")
            self.p.stdin.flush()
        except (OSError, AttributeError, ValueError):
            pass


# ---- istantanee: elenco dei pacchetti e impostazioni, non una copia del disco

CARTELLE = ("ububeam", "ubucleaner", "ubudecker", "ubudock", "ubuengine", "ubuscale", "ubuthemes", "ubuwidgets")
DCONF = ("/org/gnome/shell/extensions/",)
CHIAVI_SHELL = ("enabled-extensions", "disabled-extensions")


class Istantanee:
    def __init__(self):
        self.radice = DATA / "istantanee"

    def crea(self, tieni=4):
        """Una in più del dovuto: si pota() solo se l'operazione parte davvero."""
        nome = time.strftime("%Y%m%d-%H%M%S")
        d = self.radice / nome
        while d.exists():
            d = d.with_name(d.name + "x")
        d.mkdir(parents=True, mode=0o700)  # dentro ci sono chiavi delle app
        self.radice.chmod(0o700)
        for c in CARTELLE:
            sorgente = CONFIG / c
            if sorgente.is_dir():
                shutil.copytree(sorgente, d / "config" / c, symlinks=True,
                                ignore=lambda cartella, nomi: [n for n in nomi if self._salta(Path(cartella) / n)])
        stato = {"quando": time.time(), "pacchetti": installati(), "dconf": {}, "shell": {}}
        for chiave in DCONF:
            c, out = corri(["dconf", "dump", chiave])
            if c == 0:
                stato["dconf"][chiave] = out
        for chiave in CHIAVI_SHELL:
            c, out = corri(["gsettings", "get", "org.gnome.shell", chiave])
            if c == 0:
                stato["shell"][chiave] = out.strip()
        (d / "stato.json").write_text(json.dumps(stato))
        self.pota(tieni)
        registra(f"istantanea {d.name}")
        return d

    def pota(self, tieni=3):
        for vecchia in self.elenco()[tieni:]:
            shutil.rmtree(vecchia["cartella"], ignore_errors=True)

    @staticmethod
    def _salta(p):
        if p.is_symlink() or p.is_dir():
            return False
        return not p.is_file() or p.stat().st_size > 1_000_000 or p.suffix == ".lock"

    def elenco(self):
        trovate = []
        for d in sorted(self.radice.glob("*"), reverse=True):
            try:
                s = json.loads((d / "stato.json").read_text())
                trovate.append({"cartella": d, "quando": float(s["quando"]), "pacchetti": dict(s["pacchetti"]), "stato": s})
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return trovate

    def voci(self, istantanea, presenti=None):
        """Voci per l'aiutante che riportano i pacchetti Ubu com'erano (UbuSuite resta)."""
        presenti = installati() if presenti is None else presenti
        noti = {p for a in TUTTE for p in a.pacchetti}
        prima = istantanea["pacchetti"]
        voci = [f"{n}={v}" for n, v in prima.items() if n in noti and presenti.get(n) != v]
        tolti = {p for a in TUTTE for p in da_togliere(a, presenti)}
        return sorted(voci + [f"-{n}" for n in presenti if n in tolti and n not in prima])

    def ripristina_impostazioni(self, istantanea):
        d, s = istantanea["cartella"], istantanea["stato"]
        for c in CARTELLE:
            if (d / "config" / c).is_dir():
                shutil.copytree(d / "config" / c, CONFIG / c, symlinks=True, dirs_exist_ok=True)
        for chiave, testo in s.get("dconf", {}).items():
            if chiave in DCONF and testo.strip():
                corri(["dconf", "load", chiave], input=testo)
        for chiave, valore in s.get("shell", {}).items():
            if chiave in CHIAVI_SHELL:
                corri(["gsettings", "set", "org.gnome.shell", chiave, valore])


# ---- la parte dell'utente

TERMINALI_CMD = "/usr/libexec/ubu-terminali-colori"
WIDGETS_PY = "import sys;sys.path.insert(0,'/usr/share/ubuwidgets/app');import ubuwidgets_core as c;c.{f}()"


def dopo_installazione(ids):
    """Estensione dei widget accesa (la shell la carica al prossimo accesso), salvo se l'utente l'aveva spenta. Con UbuThemes si accende anche UbuDock. Il
    server di UbuDecker lo accende la sua app: aprire una porta di rete non spetta a UbuSuite."""
    if "terminali" in ids and os.path.exists(TERMINALI_CMD):
        registra("terminali: %s %s" % corri([TERMINALI_CMD], env=dict(os.environ)))
    if "themes" in ids:
        accendi_dock()
        store_nel_dock()
    if "themes" in ids and "widgets@distro.com" not in impostazione_shell("enabled-extensions") \
            and ESTENSIONI["widgets"] not in impostazione_shell("disabled-extensions"):
        registra("UbuWidgets: %s %s" % corri(["python3", "-c", WIDGETS_PY.format(f="turn_on")]))


SOFTWARE = "/usr/share/applications/org.gnome.Software.desktop"


def store_nel_dock():
    """Lo store della Suite è Software di GNOME: nel dock prende il posto dell'App Center."""
    fatto = DATA / "store-nel-dock"  # solo la prima volta: un App Center rimesso dall'utente resta
    if fatto.exists() or not os.path.exists(SOFTWARE):
        return
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        fatto.touch()
    except OSError as e:
        registra(f"store nel dock non segnato: {e}")
    prima = impostazione_shell("favorite-apps")
    dopo = ["org.gnome.Software.desktop" if i == "snap-store_snap-store.desktop" else i for i in prima]
    if dopo != prima:
        corri(["gsettings", "set", "org.gnome.shell", "favorite-apps", str(list(dict.fromkeys(dopo)))])


# dock di terzi: con uno di questi acceso non si aggiunge un secondo dock (stessa lista in ubudock, extension.js)
ALTRI_DOCK = ("dash-to-dock@micxgx.gmail.com", "dash-to-panel@jderose9.github.com", "dash2dock-lite@icedman.github.com")


def altro_dock():
    accese, spente = impostazione_shell("enabled-extensions"), impostazione_shell("disabled-extensions")
    return any(u in accese and u not in spente for u in ALTRI_DOCK)


def accendi_dock():
    """UbuDock dal prossimo accesso: porta la Panoramica nel dock e toglie «Attività» dalla barra (il dock di Ubuntu
    lo spegne lui quando parte, così fino ad allora resta). Non se l'utente l'ha spento o usa un altro dock."""
    if ESTENSIONI["dock"] not in impostazione_shell("disabled-extensions") and not altro_dock():
        _lista_shell("enabled-extensions", aggiungi=[ESTENSIONI["dock"]])


def _lista_shell(chiave, togli=(), aggiungi=()):
    prima = impostazione_shell(chiave)
    dopo = [u for u in prima if u not in togli] + [u for u in aggiungi if u not in prima]
    if dopo != prima:
        corri(["gsettings", "set", "org.gnome.shell", chiave, str(dopo)])


def ripristina_aspetto():
    """Tolto UbuThemes, sfondo, icone e colori tornano quelli del suo primo backup. Solo se si vede ancora un aspetto
    Ubu: chi nel frattempo se n'è fatto uno suo lo tiene. I backup restano."""
    def leggi(f):
        try:
            return f.read_text(errors="surrogateescape")
        except OSError:
            return ""

    copie = []
    for f in (DATA.parent / "ubuthemes" / "backups").glob("*/profile.json"):
        try:
            d = json.loads(leggi(f))
            copie.append((float(d["created"]), f.parent, d["settings"]))
        except (ValueError, KeyError, TypeError):
            pass
    if not copie:
        return
    css = CONFIG / "gtk-4.0" / "gtk.css"
    testo = leggi(css)
    nostro = "/* ubuos-accento */" in testo or any("ubuos" in corri(["gsettings", "get", s, k])[1].lower() for s, k in (
        ("org.gnome.desktop.background", "picture-uri"), ("org.gnome.desktop.interface", "icon-theme")))
    if not nostro:
        return
    _quando, cartella, impostazioni = min(copie, key=lambda c: c[0])
    # le estensioni le gestisce dopo_rimozione
    impostazioni = {s: k for s, k in impostazioni.items() if s.startswith("org.gnome.desktop.")}
    # il backup rimette anche caratteri, scala e pulsanti cambiati dopo UbuThemes: prima si salva com'è adesso
    salva = DATA / f"aspetto-prima-di-rimozione-{time.strftime('%Y%m%d-%H%M%S')}"
    try:
        salva.mkdir(parents=True, exist_ok=True)
        adesso = {}
        for schema, chiavi in impostazioni.items():
            for chiave in chiavi:
                c, out = corri(["gsettings", "get", schema, chiave])
                if c == 0:
                    adesso.setdefault(schema, {})[chiave] = out.strip()
        (salva / "impostazioni.json").write_text(json.dumps(adesso, indent=2))
        if css.is_file():
            shutil.copyfile(css, salva / "gtk.css")
    except OSError as e:
        registra(f"aspetto lasciato com'è, copia non riuscita: {e}")
        return
    registra(f"aspetto di prima della rimozione salvato in {salva}")
    for schema, chiavi in impostazioni.items():
        for chiave, valore in chiavi.items():
            corri(["gsettings", "set", schema, chiave, valore])
    prima = cartella / "gtk4" / "gtk.css"
    if prima.is_file():
        shutil.copyfile(prima, css)
    elif testo:
        resto = "".join(r for r in testo.splitlines(True) if "/* ubuos-accento */" not in r)
        css.write_text(resto, errors="surrogateescape") if resto.strip() else css.unlink()


APPLICAZIONI = Path("/usr/share/applications")


def togli_preferiti():
    """Le app Ubu che non ci sono più lasciano il dock; i preferiti degli altri non si toccano."""
    cartelle = (APPLICAZIONI, DATA.parent / "applications")
    prima = impostazione_shell("favorite-apps")
    dopo = [i for i in prima if not i.startswith(("io.github.ubuthemes.", "net.dddigital.UbuRemote."))
            or any((c / i).is_file() for c in cartelle)]
    if dopo != prima:
        corri(["gsettings", "set", "org.gnome.shell", "favorite-apps", str(dopo)])


def dopo_rimozione(tolte=(), dock_acceso=False, spente_prima=()):
    """Solo a pacchetti già tolti: prima dell'autorizzazione non si tocca niente. `tolte` sono gli id spariti davvero,
    `dock_acceso` se UbuDock era acceso prima (il suo prerm può averlo già spento), `spente_prima` le estensioni
    disattivate prima di togliere: quelle le ha volute l'utente."""
    if "themes" in tolte:  # come turn_off() di UbuWidgets, il cui codice a questo punto non c'è più
        _lista_shell("enabled-extensions", togli=ESTENSIONI.values())
        # lo «spento» scritto dalla rimozione (prerm compresi) non è una scelta: reinstallando deve riaccendersi
        _lista_shell("disabled-extensions", togli=[u for u in ESTENSIONI.values() if u not in spente_prima])
        shutil.rmtree(DATA.parent / "gnome-shell/extensions" / ESTENSIONI["widgets"], ignore_errors=True)
        ripristina_aspetto()
    for sid, unita in (("decker", "ubudecker"), ("remote", "uburemote")):
        if sid in tolte:
            corri(["systemctl", "--user", "disable", "--now", f"{unita}.service"])
    if tolte:
        togli_preferiti()
    if "themes" in tolte:
        # dock di Ubuntu spento perché c'era UbuDock: senza, non resterebbe nessun dock
        if dock_acceso and not altro_dock():
            time.sleep(1.5)  # la shell smonta UbuDock prima di accendere l'altro
            _lista_shell("disabled-extensions", togli=["ubuntu-dock@ubuntu.com"])
    # i profili dei terminali si tolgono con la copia rimasta all'utente; se il pacchetto c'è ancora non fa niente
    copia = DATA.parent / "ubu-terminali-colori" / "pulizia.py"
    if copia.is_file():
        registra("terminali: %s %s" % corri(["python3", "-I", str(copia), "--pulizia"]))


def cancella_impostazioni(app_id):
    """Solo le cartelle ~/.config/ubu<id> dell'app scelta (UbuThemes ha anche dock e widget); un collegamento
    non viene seguito."""
    if app_id not in PER_ID or app_id == "terminali":
        return
    for nome in (app_id, *(ESTENSIONI if app_id == "themes" else ())):
        d = CONFIG / f"ubu{nome}"
        if d.is_symlink():
            d.unlink()
        elif d.is_dir():
            shutil.rmtree(d)
        if nome in ESTENSIONI:
            corri(["dconf", "reset", "-f", f"/org/gnome/shell/extensions/ubu{nome}/"])


def file_guasti(uscita):
    """Righe di `dpkg --verify` che contano: non le configurazioni, né documenti e traduzioni (le installazioni
    ridotte li escludono apposta)."""
    return [r for r in uscita.splitlines() if r.strip() and not re.search(r" c /| /usr/share/(doc|man|locale)/", r)]


def diagnosi(app, versione_gnome):
    """[(chiave, titolo, dettaglio, esito, correzione)]; correzione: '' | 'reinstalla'."""
    righe = []
    presenti = installati()
    guasti = [p for p in app.pacchetti if p in presenti and file_guasti(corri(["dpkg", "--verify", p])[1])]
    mancano = [p for p in app.pacchetti if p not in presenti]
    righe.append(("file", _("File dell’app"), _("Mancanti o modificati") if guasti or mancano else _("Integri"),
                  not (guasti or mancano), "reinstalla" if guasti or mancano else ""))
    c, out = corri(["apt-get", "-s", "-o", "Debug::NoLocking=1", "check"])
    righe.append(("componenti", _("Componenti di Ubuntu"), _("Presenti") if c == 0 else _("Qualcosa manca"),
                  c == 0, "" if c == 0 else "reinstalla"))
    if app.id == "themes":  # dock e widget si accendono in UbuThemes: qui solo se vanno con questo GNOME
        metadati = (Path("/usr/share/gnome-shell/extensions") / ESTENSIONI["dock"] / "metadata.json",
                    Path("/usr/share/ubuwidgets/extension/metadata.json"))
        va = True
        for meta in metadati:
            try:
                va = va and versione_gnome in json.loads(meta.read_text())["shell-version"]
            except (OSError, ValueError, KeyError):
                pass
        righe.append(("gnome", _("Versione di GNOME"),
                      (_("{v}, supportata") if va else _("{v}, non supportata")).format(v=versione_gnome), va, ""))
    return righe


def desktop_id(app_id):
    if app_id == "remote":
        return "net.dddigital.UbuRemote"
    return f"io.github.ubuthemes.Ubu{app_id.capitalize()}"


def controllo_periodico(acceso):
    corri(["systemctl", "--user", "enable" if acceso else "disable", "--now", "ubusuite-controllo.timer"])


def controlla_e_avvisa():
    """`ubusuite --controlla`, dal timer: guarda soltanto, installa solo l'utente dalla finestra."""
    if not preferenze()["controlla"]:
        return 0
    try:
        dep = Deposito()
        dep.aggiorna()
        quante = len(aggiornabili(dep.catalogo(), installati()))
    except ErroreDeposito as e:
        registra(f"controllo: {e.codice}")
        return 0
    if quante:
        corri(["notify-send", "-a", "UbuSuite", "-i", "io.github.ubuthemes.UbuSuite", "UbuSuite",
               _("Aggiornamenti disponibili: {n}").format(n=quante)])
    return 0
