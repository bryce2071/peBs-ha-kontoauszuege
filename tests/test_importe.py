"""Importe nachkontrollieren (ab 1.64.0): neue Buchungen bis „Gesehen“, Zeilen mit Problem samt Datenzeile (erfundene Daten)."""

import copy

import beispiel
from test_finanzguru import KOPF, xlsx, z
from test_verbindung import _im_prozess

from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import finanzguru as fg
from custom_components.pebs_kontoauszuege import importe as im

PFAD = "/Muster/2026120{}-Export-Alle_Buchungen.xlsx"


def _mit(zeile, **werte):
    return [werte.get(k.split("/")[0].replace(" ", "_"), w) for k, w in zip(KOPF, zeile, strict=True)]


def _datei(*mehr, vorher=()):
    gut = [z("2026-11-03", -150.0, "Stadtwerke Musterstadt", "Abschlag"), z("2026-11-04", -12.5, "Musterbäcker")]
    return fg.lesen(xlsx([*vorher, *gut, *mehr]))


KAPUTT = _mit(z("2026-11-05", 0.0, "Musterladen", "Einkauf DE12 3456 7890 1234 5678 90"), Betrag="12,3o")


def test_zeile_mit_problem_nennt_nummer_grund_und_daten():
    erg = _datei(KAPUTT, _mit(z("2026-11-06", -1.0, "Ohne Tag"), Buchungstag=None),
                 _mit(z("2026-11-07", -2.0, "Ohne Kontostand"), Kontostand="98o,10"))
    assert erg["zeilen"] == 5 and len(erg["buchungen"]) == 3
    assert erg["probleme_anzahl"] == 3 and erg["nicht_uebernommen"] == 2
    a, b, c = erg["probleme"]
    assert a["zeile"] == 4 and a["gruende"] == ["Betrag nicht lesbar („12,3o“)"] and not a["uebernommen"]
    daten = dict(a["daten"])
    assert daten["Buchungstag"] == "05.11.2026" and daten["Beguenstigter/Auftraggeber"] == "Musterladen"
    assert daten["Betrag"] == "12,3o" and daten["Name Referenzkonto"] == "Musterbank Giro"
    # IBANs und Kontonummern nie im Klartext merken
    assert daten["Referenzkonto"] == "DE…4567" and "1234567" not in str(a) and "3456 7890" not in str(a)
    assert b["zeile"] == 5 and b["gruende"] == ["Buchungstag fehlt"]
    assert c["zeile"] == 6 and c["uebernommen"] and c["gruende"] == ["Kontostand nicht lesbar („98o,10“)"]


def test_ohne_problem():
    erg = _datei([None] * len(KOPF), _mit(z("2026-11-07", -2.0, "Bar"), Kontostand="-"))
    assert erg["zeilen"] == 3 == len(erg["buchungen"])
    assert erg["probleme"] == [] and erg["probleme_anzahl"] == 0 and erg["nicht_uebernommen"] == 0


def test_viele_probleme_werden_gezaehlt_aber_nicht_alle_gemerkt():
    erg = _datei(*[KAPUTT] * 70)
    assert erg["probleme_anzahl"] == 70 and len(erg["probleme"]) == fg.MAX_PROBLEME


def _import(daten, n, gelesen, zeit):
    """Wie koordinator._importieren: übernehmen, Datei und Import merken."""
    zahlen = bu.zusammenfuehren(daten["buchungen"], copy.deepcopy(gelesen["buchungen"]), f"2026-12-0{n}")
    vorher = daten["dateien"].get(PFAD.format(n)) or {}
    daten["dateien"][PFAD.format(n)] = {"etag": "x", "da": True, "zeit": zeit,
                                        **im.datei_angaben(gelesen, (vorher.get("neu") or 0) + zahlen["neu"])}
    daten["importe"].append({"zeit": zeit, "datei": PFAD.format(n).rsplit("/", 1)[-1], "stand": f"2026-12-0{n}",
                             **im.eintrag(gelesen, zahlen, zeit)})


def _leer():
    return {"buchungen": {}, "dateien": {}, "importe": [], "import_gesehen": []}


def test_neue_buchungen_zaehlen_bis_gesehen():
    d = _leer()
    _import(d, 1, _datei(), "2026-12-01T10:00:00+01:00")
    _import(d, 2, _datei(z("2026-12-02", -9.0, "Musterkino")), "2026-12-02T10:00:00+01:00")
    _import(d, 2, _datei(z("2026-12-02", -9.0, "Musterkino")), "2026-12-02T11:00:00+01:00")  # noch einmal: nichts neu
    assert im.offen(d) == {"neu": 3, "probleme": 0}
    letzte, zweite, erste = im.uebersicht(d)
    assert letzte["neu"] == 0 and letzte["gesehen"]  # ohne neue Buchungen nichts zum Ansehen
    assert zweite["neu"] == 1 == len(zweite["uids"]) and zweite["gesamt"] == 3 and not zweite["gesehen"]
    assert d["buchungen"][zweite["uids"][0]]["gegenpartei"] == "Musterkino"
    assert [x["neu"] for x in im.dateien(d)] == [1, 2]  # je Datei, auch nach erneutem Einlesen
    # einzeln, rückgängig, alles
    weg = im.gesehen_setzen(d, "jetzt", importe=[zweite["id"]])
    assert weg == {"importe": [zweite["id"]], "probleme": []} and im.offen(d)["neu"] == 2
    im.gesehen_setzen(d, "jetzt", importe=weg["importe"], probleme=[], zurueck=True)
    assert im.offen(d)["neu"] == 3
    assert len(im.gesehen_setzen(d, "jetzt")["importe"]) == 2 and im.offen(d) == {"neu": 0, "probleme": 0}
    assert erste["id"] in {im.kennung(i) for i in d["importe"]}


def test_ersetzte_buchung_zaehlt_nicht_mehr():
    d = _leer()
    _import(d, 1, _datei(z("2026-11-20", -9.0, "vorgemerkt"), z("2026-11-30", -1.0, "Ende")), "2026-12-01T10:00:00+01:00")
    _import(d, 2, _datei(z("2026-11-30", -1.0, "Ende")), "2026-12-02T10:00:00+01:00")
    erste = im.uebersicht(d)[-1]
    assert erste["neu"] == 4 and len(erste["uids"]) == 3 and erste["ersetzt"] == 1
    assert im.offen(d)["neu"] == 3


def test_dieselbe_zeile_zaehlt_ueber_alle_exporte_einmal():
    d = _leer()
    _import(d, 1, _datei(KAPUTT), "2026-12-01T10:00:00+01:00")
    _import(d, 2, _datei(KAPUTT, vorher=[z("2026-12-02", -3.0, "Neu")]), "2026-12-02T10:00:00+01:00")
    offen = im.probleme_offen(d)
    assert len(offen) == 1 and offen[0]["weitere"] == 1
    assert offen[0]["datei"].startswith("20261202") and offen[0]["zeile"] == 5  # Zeile im neuesten Export
    im.gesehen_setzen(d, "jetzt", probleme=[offen[0]["kennung"]])
    _import(d, 3, _datei(KAPUTT), "2026-12-03T10:00:00+01:00")
    assert im.offen(d)["probleme"] == 0  # schon angesehen, auch im nächsten Export
    assert im.dateien(d)[0]["zustand"] == "problem" and im.dateien(d)[0]["probleme"][0]["gesehen"]


def test_zustand_je_datei():
    d = _leer()
    _import(d, 1, _datei(), "2026-12-01T10:00:00+01:00")
    d["dateien"][PFAD.format(2)] = {"da": True, "fehler": "Keine Excel-Datei (xlsx).", "fehler_verbindung": False}
    d["dateien"][PFAD.format(3)] = {"da": True, "fehler": "keine Antwort (Zeitüberschreitung)", "fehler_verbindung": True}
    d["dateien"][PFAD.format(4)] = {"da": True}
    d["dateien"][PFAD.format(5)] = {"da": True, "etag": "x", "anzahl": 7}
    d["dateien"][PFAD.format(6)] = {"da": False, "etag": "x", "anzahl": 7}
    assert [x["zustand"] for x in im.dateien(d)] == ["ungeprueft", "wartet", "fehler", "fehler", "ok"]
    # eine unlesbare Datei zählt, ein Verbindungsabbruch nicht (wird von selbst wiederholt)
    offen = im.probleme_offen(d)
    assert len(offen) == 1 and offen[0]["zeile"] is None and offen[0]["gruende"] == ["Keine Excel-Datei (xlsx)."]
    im.gesehen_setzen(d, "jetzt")
    assert im.offen(d)["probleme"] == 0


def test_umstellen_von_frueheren_versionen():
    d = _leer()
    daten = beispiel.haushalt()
    erst = bu.zusammenfuehren(d["buchungen"], copy.deepcopy(daten[:-4]), "2026-12-01")
    dann = bu.zusammenfuehren(d["buchungen"], copy.deepcopy(daten), "2026-12-02")
    assert dann["neu"] == 4 == len(dann["uids"])
    for n, zahlen in ((1, erst), (2, dann)):
        d["importe"].append({"zeit": f"2026-12-0{n}T10:00:00+01:00", "datei": PFAD.format(n).rsplit("/", 1)[-1],
                             "stand": f"2026-12-0{n}", "neu": zahlen["neu"], "gesamt": zahlen["gesamt"]})
        d["dateien"][PFAD.format(n)] = {"etag": "x", "da": True, "anzahl": zahlen["gesamt"]}
    assert im.umstellen(d)
    assert im.offen(d)["neu"] == 4  # nur der letzte Import steht zum Ansehen an
    assert sorted(im.uebersicht(d)[0]["uids"]) == sorted(dann["uids"])
    assert [x["neu"] for x in im.dateien(d)] == [4, erst["neu"]]
    vorher = copy.deepcopy(d)
    assert not im.umstellen(d) and d == vorher


def test_erster_import_ist_nicht_neu_zum_ansehen():
    zahlen = {"neu": im.MAX_UIDS + 1, "uids": [str(i) for i in range(im.MAX_UIDS + 1)]}
    e = im.eintrag({"zeilen": 1}, zahlen, "jetzt")
    assert e["gesehen"] == "jetzt" and e["uids"] == [] and e["neu"] == im.MAX_UIDS + 1


def test_geaenderte_felder_werden_genannt():
    d = _leer()
    _import(d, 1, _datei(), "2026-12-01T10:00:00+01:00")
    anders = _datei()
    anders["buchungen"][0].update(haupt="Wohnen", kontostand=5.0)
    zahlen = bu.zusammenfuehren(d["buchungen"], anders["buchungen"], "2026-12-02")
    assert zahlen["geaendert"] == 1 and zahlen["geaendert_felder"] == {"kontostand": 1, "haupt": 1}


def test_ablauf_im_koordinator():
    """Prüfen → einlesen → merken; kaputte Datei, erneuter Versuch, Nachprüfen alter Dateien ohne neuen Import."""
    _im_prozess('''
import copy
sys.path.insert(0, "tests")
import conftest  # noqa: F401
from test_importe import _datei, KAPUTT, PFAD
from test_finanzguru import xlsx, z
gut = xlsx([z("2026-11-03", -150.0, "Stadtwerke Musterstadt"), KAPUTT])
dateien = {PFAD.format(1): gut}
quellen.webdav_zugang = lambda *a: ZUGANG
koordinator.async_dispatcher_send = lambda *a: None
koordinator.NACHPRUEFEN_PAUSE_S = 0
async def ordner_fuer(*a, **k): return []
koordinator.ablageorte.ordner_fuer = ordner_fuer
async def exporte(*a): return [{"pfad": p, "etag": str(len(i)), "groesse": len(i), "geaendert": ""} for p, i in dateien.items()]
quellen.exporte = exporte
async def datei(_h, _z, pfad): return dateien[pfad]
quellen.datei = datei
k = koordinator.Kontoauszuege.__new__(koordinator.Kontoauszuege)
k.hass, k.opt, k.ergebnis, k._sperre, k._abmelden = MagicMock(is_stopping=False), {}, {"da": 1}, asyncio.Lock(), [1]
async def job(f, *a): return f(*a)
k.hass.async_add_executor_job = job
k.status, k.daten = {}, {**koordinator._leer(), "ordner": {"zeit": "9", "liste": ["/Muster"]}}
k._jetzt = lambda: "2026-12-01T10:00:00+01:00"
k._speichern_spaeter = lambda: None
async def sichern(d): pass
k.speicher = types.SimpleNamespace(async_save=sichern)
async def rechnen(*a, **kw): k.status["zustand"] = "ok"
k.async_berechnen = rechnen
koordinator.dt_util = types.SimpleNamespace(now=lambda: __import__("datetime").datetime(2026, 12, 1))
im = koordinator.im

erg = lauf(k.async_pruefen("Test"))
assert erg["neu"] == 1 and im.offen(k.daten) == {"neu": 1, "probleme": 1}, erg
assert im.dateien(k.daten)[0]["zustand"] == "problem" and im.dateien(k.daten)[0]["zeilen"] == 2
lauf(k.async_pruefen("Test"))
assert len(k.daten["importe"]) == 1  # nichts Neues, kein zweiter Import

dateien[PFAD.format(2)] = b"kein Excel"
erg = lauf(k.async_pruefen("Test"))
assert erg["status"] == "ok" or erg["meldungen"]
assert im.dateien(k.daten)[0]["zustand"] == "fehler" and im.offen(k.daten)["probleme"] == 2
dateien[PFAD.format(2)] = xlsx([z("2026-11-03", -150.0, "Stadtwerke Musterstadt"), z("2026-12-01", -5.0, "Neu")])
erg = lauf(k.async_pruefen("Test"))
assert erg["neu"] == 1 and im.dateien(k.daten)[0]["zustand"] == "ok" and im.offen(k.daten) == {"neu": 2, "probleme": 1}

# Datei aus einer früheren Version: nur nachsehen, kein neuer Import, Buchungen bleiben wie sie sind
e = k.daten["dateien"][PFAD.format(1)]
for f in ("probleme", "probleme_anzahl", "zeilen", "nicht_uebernommen", "fehlende_spalten"):
    e.pop(f)
assert im.dateien(k.daten)[1]["zustand"] == "ungeprueft"
vorher = copy.deepcopy((k.daten["buchungen"], k.daten["importe"]))
lauf(k._nachpruefen())
assert im.dateien(k.daten)[1]["zustand"] == "problem" and im.dateien(k.daten)[1]["neu"] == 1
assert (k.daten["buchungen"], k.daten["importe"]) == vorher

erg = lauf(k.async_import_gesehen(None, None, False))
assert erg["offen"] == {"neu": 0, "probleme": 0} and len(erg["importe"]) == 2 and len(erg["probleme"]) == 1
erg = lauf(k.async_import_gesehen(erg["importe"], erg["probleme"], True))
assert erg["offen"] == {"neu": 2, "probleme": 1}
del dateien[PFAD.format(1)]
lauf(k.async_pruefen("Test"))
assert [x["name"][:8] for x in im.dateien(k.daten)] == ["20261202"] and im.offen(k.daten)["probleme"] == 0
''')
