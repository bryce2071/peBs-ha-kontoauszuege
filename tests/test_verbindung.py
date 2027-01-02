"""Getrennte Verbindungen: gleich noch einmal versuchen, sonst später nachholen (``verbindung.py``)."""

from __future__ import annotations

import asyncio
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest

from custom_components.pebs_kontoauszuege import verbindung


class _Getrennt(Exception):
    """Wie aiohttp.ServerDisconnectedError: kein OSError."""


@pytest.fixture(autouse=True)
def _ohne_warten(monkeypatch):
    monkeypatch.setattr(verbindung, "PAUSEN_S", (0, 0))
    monkeypatch.setitem(sys.modules, "aiohttp", types.SimpleNamespace(
        ClientConnectionError=_Getrennt, ClientPayloadError=type("Payload", (Exception,), {})))


def _abruf(fehler: list[Exception]):
    zaehler = {"n": 0}

    @verbindung.nochmal
    async def holen(wert: int) -> int:
        zaehler["n"] += 1
        if fehler:
            raise fehler.pop(0)
        return wert

    return holen, zaehler


def test_nach_kurzer_unterbrechung_klappt_es():
    vorher = verbindung.ausfaelle()
    holen, z = _abruf([_Getrennt("Server disconnected"), _Getrennt()])
    assert asyncio.run(holen(7)) == 7 and z["n"] == 3
    assert verbindung.ausfaelle() == vorher


def test_dauerhaft_getrennt_ist_ein_oserror():
    vorher = verbindung.ausfaelle()
    holen, z = _abruf([_Getrennt("Server disconnected")] * 5)
    with pytest.raises(OSError, match="nach 3 Versuchen"):
        asyncio.run(holen(7))
    assert z["n"] == 3 and verbindung.ausfaelle() == vorher + 1


def test_andere_fehler_und_zeitueberschreitung_ohne_wiederholung():
    vorher = verbindung.ausfaelle()
    for fehler, dazu in ((ValueError("x"), 0), (TimeoutError(), 1)):
        holen, z = _abruf([fehler])
        with pytest.raises(type(fehler)):
            asyncio.run(holen(1))
        assert z["n"] == 1 and verbindung.ausfaelle() == vorher + dazu


def test_jeder_lesende_abruf_hat_den_dekorator():
    """Wer in quellen.py lesend auf eine Sitzung zugreift, trägt @nochmal (Schreiben ausgenommen)."""
    text = Path(verbindung.__file__).with_name("quellen.py").read_text(encoding="utf-8")
    for block in re.split(r"\n\n\n(?=@nochmal\n|async def |def |class )", text):
        if re.search(r"session\.get\(|session\.request\(\"PROPFIND\"", block):
            assert "@nochmal\nasync def " in block, block[:120]
        if "session.post(" in block or "session.request(methode" in block:
            assert "@nochmal" not in block, block[:120]


# ---------------------------------------------------------------- Ablauf im Koordinator
# Eigener Prozess: Home Assistant ist dort nur nachgebildet und kann die anderen Tests nicht stören.

_KOPF = '''
import asyncio, sys, types
from unittest.mock import MagicMock

class Finder:
    def find_spec(self, name, pfad=None, ziel=None):
        if name.split(".")[0] not in ("homeassistant", "voluptuous"):
            return None
        from importlib.machinery import ModuleSpec
        return ModuleSpec(name, self, is_package=True)
    def create_module(self, spec):
        m = types.ModuleType(spec.name)
        m.__path__ = []
        m.__getattr__ = lambda a: (_ for _ in ()).throw(AttributeError(a)) if a.startswith("__") else type(a, (Exception,), {}) if a.endswith(("View", "Error")) else MagicMock()
        return m
    def exec_module(self, m):
        if m.__name__ == "homeassistant.core":
            m.callback = lambda f: f
            m.HomeAssistant = m.Event = object

sys.meta_path.insert(0, Finder())

class Getrennt(Exception):
    pass

sys.modules["aiohttp"] = types.SimpleNamespace(ClientConnectionError=Getrennt, BasicAuth=lambda *a: a, web=MagicMock(),
                                               ClientPayloadError=type("P", (Exception,), {}))
from custom_components.pebs_kontoauszuege import koordinator, quellen, verbindung
verbindung.PAUSEN_S = (0, 0)

class Antwort:
    def __init__(self, status, text): self.status, self._t = status, text
    async def text(self): return self._t
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False

class Sitzung:
    """Trennt die ersten ``trennen`` Anfragen."""
    def __init__(self, trennen=0, status=207, text=""):
        self.trennen, self.status, self.t, self.n = trennen, status, text, 0
    def request(self, *a, **k):
        self.n += 1
        if self.n <= self.trennen:
            raise Getrennt("Server disconnected")
        return Antwort(self.status, self.t)

def sitzung(**k):
    s = Sitzung(**k)
    quellen.async_get_clientsession = lambda *a, **kw: s
    return s

ZUGANG = {"url": "https://nas.example:5006", "user": "u", "pw": "p", "ssl": True, "titel": "NAS"}
EINTRAG = ("<d:response><d:href>{}</d:href><d:propstat><d:prop><d:resourcetype>{}</d:resourcetype>"
           "<d:getetag>e</d:getetag><d:getcontentlength>9</d:getcontentlength></d:prop></d:propstat></d:response>")
XML = ('<d:multistatus xmlns:d="DAV:">' + EINTRAG.format("/Muster/", "<d:collection/>")
       + EINTRAG.format("/Muster/20261201-Export-Alle_Buchungen.xlsx", "") + "</d:multistatus>")
lauf = asyncio.run
'''


def _im_prozess(skript: str) -> None:
    wurzel = Path(verbindung.__file__).parents[2]
    erg = subprocess.run([sys.executable, "-c", _KOPF + skript], cwd=wurzel, capture_output=True, text=True, timeout=60,
                         check=False)
    assert erg.returncode == 0, erg.stderr[-3000:]


def test_nachholen_im_koordinator():
    """Nach einem Ausfall zehn Minuten später noch einmal, höchstens NACHHOLEN_MAX-mal; nach dem Beenden nicht mehr."""
    _im_prozess('''
k = koordinator.Kontoauszuege.__new__(koordinator.Kontoauszuege)
k.hass, k._abmelden, k._nachholen_ab, k._nachgeholt = None, [1], None, 0
k.daten = {"dateien": {}}
geplant, laeufe, kaputt = [], [], [True]
koordinator.async_call_later = lambda _h, s, a: geplant.append((s, a)) or (lambda: None)
async def abruf(grund, holen=True):
    laeufe.append(grund)
    if kaputt[0]:
        verbindung._stand["ausfaelle"] += 1
k.async_pruefen = abruf
lauf(k._zeitplan())
for _ in range(10):
    if len(geplant) == len(laeufe):
        lauf(geplant[-1][1]())
assert len(geplant) == verbindung.NACHHOLEN_MAX and len(laeufe) == verbindung.NACHHOLEN_MAX + 1
assert geplant[0][0] == verbindung.NACHHOLEN_S
lauf(k._zeitplan())
kaputt[0] = False
lauf(geplant[-1][1]())
assert len(geplant) == verbindung.NACHHOLEN_MAX + 1 and k._nachholen_ab is None
kaputt[0], k._abmelden = True, []
lauf(k._zeitplan())
assert len(geplant) == verbindung.NACHHOLEN_MAX + 1
''')


def test_ordner_bleibt_bei_ausfall_gemerkt():
    """Ist die NAS nicht erreichbar, wird der Finanzguru-Ordner nicht vergessen und nichts Leeres gemerkt."""
    _im_prozess('''
s = sitzung(trennen=2, text=XML)
assert len(lauf(quellen.exporte(None, ZUGANG, ["/Muster"]))) == 1 and s.n == 3
s = sitzung(status=404)
assert lauf(quellen.propfind(None, ZUGANG, "/Weg")) is None and s.n == 1

quellen.webdav_zugang = lambda *a: ZUGANG
koordinator.async_dispatcher_send = lambda *a: None
async def ordner_fuer(*a, **k): return zentral
koordinator.ablageorte.ordner_fuer = ordner_fuer
for zentral, gemerkt in (([], {"zeit": "9", "liste": ["/Muster"]}),
                         (["/Muster"], {"zeit": "9", "liste": ["/Muster"], "quelle": "ordnerstruktur"}),
                         ([], {})):
    k = koordinator.Kontoauszuege.__new__(koordinator.Kontoauszuege)
    k.hass, k.opt, k.ergebnis, k._sperre = MagicMock(), {}, {"da": 1}, asyncio.Lock()
    k.status, k.daten = {}, {"ordner": dict(gemerkt), "dateien": {}, "importe": [], "buchungen": {}}
    k._jetzt = lambda: "9"
    koordinator.dt_util = types.SimpleNamespace(now=lambda: __import__("datetime").datetime(2026, 12, 27))
    sitzung(trennen=999)
    erg = lauf(k.async_pruefen("Test"))
    assert k.daten["ordner"] == gemerkt, k.daten["ordner"]
    assert erg["status"] == "hinweis" and all("Synology Drive" in m for m in erg["meldungen"]), erg["meldungen"]
''')
