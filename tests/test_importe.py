"""Importe nachkontrollieren (ab 1.64.0): neue Buchungen bis „Gesehen“, Zeilen mit Problem samt Datenzeile (erfundene Daten)."""

import copy

import beispiel
from test_finanzguru import KOPF, xlsx, z
from test_verbindung import _im_prozess

from custom_components.pebs_kontoauszuege import assistent as assi
from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import finanzguru as fg
from custom_components.pebs_kontoauszuege import importe as im
from custom_components.pebs_kontoauszuege import pruefungen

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


OHNE_STAND = _mit(z("2026-11-07", -2.0, "Ohne Kontostand"), Kontostand="98o,10")


def test_zeilen_ohne_buchung_werden_alle_gemerkt():
    """Grundregel ab 1.65.0: keine unlesbare Zeile fällt weg – auch nicht ab der 51. und nicht, wenn zwei gleich aussehen."""
    erg = _datei(*[KAPUTT] * 70, *[OHNE_STAND] * 60)
    assert erg["probleme_anzahl"] == 130 and erg["nicht_uebernommen"] == 70
    ohne = [p for p in erg["probleme"] if not p["uebernommen"]]
    assert len(ohne) == 70 == len({p["kennung"] for p in ohne})
    assert len(erg["probleme"]) - len(ohne) == fg.MAX_PROBLEME  # übernommene mit fehlender Angabe: nur die ersten
    assert ohne[0]["teil"]["datum"] == "2026-11-05" and ohne[0]["teil"]["betrag"] is None


def _import(daten, n, gelesen, zeit):
    """Wie koordinator._importieren: übernehmen, Datei und Import merken."""
    zahlen = bu.zusammenfuehren(daten["buchungen"], copy.deepcopy(gelesen["buchungen"]), f"2026-12-0{n}",
                                im.behalten(daten, gelesen))
    vorher = daten["dateien"].get(PFAD.format(n)) or {}
    daten["dateien"][PFAD.format(n)] = {"etag": "x", "da": True, "zeit": zeit,
                                        **im.datei_angaben(gelesen, (vorher.get("neu") or 0) + zahlen["neu"])}
    daten["stand"] = f"2026-12-0{n}"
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
    assert weg == {"importe": [zweite["id"]], "probleme": [], "buchungen": []} and im.offen(d)["neu"] == 2
    im.gesehen_setzen(d, "jetzt", importe=weg["importe"], probleme=[], zurueck=True)
    assert im.offen(d)["neu"] == 3
    assert len(im.gesehen_setzen(d, "jetzt")["importe"]) == 2 and im.offen(d) == {"neu": 0, "probleme": 0}
    assert erste["id"] in {im.kennung(i) for i in d["importe"]}


def test_neue_buchungen_je_konto_und_einzeln_gesehen():
    """Ab 1.67.0: Buchung → Konto → Reiter; jede Stufe ist die Summe der Stufe darunter."""
    d = _leer()
    erg = _datei(z("2026-12-02", -9.0, "Musterkino"))
    erg["buchungen"][0]["konto"] = "Karte"
    _import(d, 1, erg, "2026-12-01T10:00:00+01:00")
    je = im.neue(d)
    assert [(x["konto"], len(x["ids"])) for x in je] == [("Karte", 1), ("Musterbank Giro", 2)]
    assert sum(len(x["ids"]) for x in je) == im.offen(d)["neu"] == im.uebersicht(d)[0]["offen"] == 3
    assert je[1]["summe"] == round(sum(d["buchungen"][u]["betrag"] for u in je[1]["ids"]), 2)
    # eine Buchung, dann das ganze Konto, dann der Rest: erst danach gilt der Import als angesehen
    eine = je[1]["ids"][0]
    assert im.gesehen_setzen(d, "jetzt", buchungen=[eine])["buchungen"] == [eine] and im.offen(d)["neu"] == 2
    assert not im.uebersicht(d)[0]["gesehen"] and "gesehen_uids" not in im.uebersicht(d)[0]
    im.gesehen_setzen(d, "jetzt", buchungen=je[0]["ids"])
    assert [x["konto"] for x in im.neue(d)] == ["Musterbank Giro"]
    weg = im.gesehen_setzen(d, "jetzt", buchungen=je[1]["ids"])
    assert weg["buchungen"] == je[1]["ids"][1:] and im.neue(d) == [] and im.uebersicht(d)[0]["gesehen"]
    # Rückgängig holt genau die letzten zurück
    im.gesehen_setzen(d, "jetzt", [], [], True, weg["buchungen"])
    assert [u for x in im.neue(d) for u in x["ids"]] == weg["buchungen"] and not im.uebersicht(d)[0]["gesehen"]


def test_ersetzte_buchung_zaehlt_nicht_mehr():
    d = _leer()
    _import(d, 1, _datei(z("2026-11-20", -9.0, "vorgemerkt"), z("2026-11-30", -1.0, "Ende")), "2026-12-01T10:00:00+01:00")
    _import(d, 2, _datei(z("2026-11-30", -1.0, "Ende")), "2026-12-02T10:00:00+01:00")
    erste = im.uebersicht(d)[-1]
    assert erste["neu"] == 4 and len(erste["uids"]) == 3 and erste["ersetzt"] == 1
    assert im.offen(d)["neu"] == 3


def test_dieselbe_zeile_zaehlt_ueber_alle_exporte_einmal():
    d = _leer()
    _import(d, 1, _datei(OHNE_STAND), "2026-12-01T10:00:00+01:00")
    _import(d, 2, _datei(OHNE_STAND, vorher=[z("2026-12-02", -3.0, "Neu")]), "2026-12-02T10:00:00+01:00")
    offen = im.probleme_offen(d)
    assert len(offen) == 1 and offen[0]["weitere"] == 1
    assert offen[0]["datei"].startswith("20261202") and offen[0]["zeile"] == 5  # Zeile im neuesten Export
    im.gesehen_setzen(d, "jetzt", probleme=[offen[0]["kennung"]])
    _import(d, 3, _datei(OHNE_STAND), "2026-12-03T10:00:00+01:00")
    assert im.offen(d)["probleme"] == 0  # schon angesehen, auch im nächsten Export
    assert im.dateien(d)[0]["zustand"] == "problem" and im.dateien(d)[0]["probleme"][0]["gesehen"]


def test_unlesbare_zeile_bleibt_eine_frage_bis_zur_antwort():
    d = _leer()
    _import(d, 1, _datei(KAPUTT), "2026-12-01T10:00:00+01:00")
    (p,) = im.zeilen_offen(d)
    im.gesehen_setzen(d, "jetzt")  # „Alle als gesehen“ und „Gesehen“ räumen sie nicht weg
    im.gesehen_setzen(d, "jetzt", probleme=[p["kennung"]])
    assert im.offen(d)["probleme"] == 1 and im.dateien(d)[0]["ohne_antwort"] == 1
    assert not im.zeile_uebernehmen(d, p["kennung"], {}, "jetzt")["ok"]  # der Betrag fehlt noch
    r = im.zeile_uebernehmen(d, p["kennung"], {"betrag": -12.3}, "jetzt")
    b = d["buchungen"][r["uid"]]
    assert r["ok"] and (b["datum"], b["betrag"], b["gegenpartei"]) == ("2026-11-05", -12.3, "Musterladen")
    assert bu.kurz(b)["von_hand"] and im.offen(d)["probleme"] == 0 and im.dateien(d)[0]["ohne_antwort"] == 0
    # nächster Export, Zeile immer noch unlesbar: Buchung und Antwort bleiben
    _import(d, 2, _datei(KAPUTT, z("2026-12-02", -1.0, "Ende")), "2026-12-02T10:00:00+01:00")
    assert not d["buchungen"][r["uid"]].get("entfernt") and im.offen(d)["probleme"] == 0
    # danach lesbar: der Export gilt, nichts doppelt
    _import(d, 3, _datei(_mit(KAPUTT, Betrag=-12.3), z("2026-12-02", -1.0, "Ende")), "2026-12-03T10:00:00+01:00")
    gleich = [x for x in bu.aktiv(d["buchungen"]) if x["betrag"] == -12.3]
    assert len(gleich) == 1 and not gleich[0].get("von_hand")


def test_zeile_mit_buchungs_id_aus_frueherem_export_bleibt():
    """War die Zeile früher lesbar, verschwindet ihre Buchung nicht, nur weil der neue Export sie verstümmelt."""
    d = _leer()
    gut = _datei(_mit(KAPUTT, Betrag=-12.3))
    gut["buchungen"][-1]["id"] = "abc"
    _import(d, 1, gut, "2026-12-01T10:00:00+01:00")
    kaputt = _datei(KAPUTT, z("2026-12-02", -1.0, "Ende"))
    kaputt["probleme"][0]["teil"]["id"] = "abc"
    _import(d, 2, kaputt, "2026-12-02T10:00:00+01:00")
    assert not d["buchungen"]["fg:abc"].get("entfernt")
    assert im.offen(d)["probleme"] == 0 and im.dateien(d)[0]["probleme"][0]["antwort"] == "bekannt"


def test_zeile_keine_buchung_wieder_oeffnen_und_doppelt():
    d = _leer()
    _import(d, 1, _datei(KAPUTT, _mit(KAPUTT, Betrag=-12.3, Verwendungszweck="anderer Text")), "2026-12-01T10:00:00+01:00")
    (p,) = im.zeilen_offen(d)
    im.zeile_keine(d, p["kennung"], "jetzt")
    assert im.offen(d)["probleme"] == 0 and [x["antwort"] for x in im.zeilen_beantwortet(d)] == ["keine"]
    im.zeile_offen(d, p["kennung"])
    assert im.offen(d)["probleme"] == 1
    r = im.zeile_uebernehmen(d, p["kennung"], {"betrag": "-12,30"}, "jetzt")  # gleicher Tag, Konto und Betrag: erst fragen
    assert not r["ok"] and r["frage"]
    anzahl = len(bu.aktiv(d["buchungen"]))
    assert im.zeile_uebernehmen(d, p["kennung"], {"betrag": "-12,30"}, "jetzt", trotzdem=True)["ok"]
    assert len(bu.aktiv(d["buchungen"])) == anzahl + 1
    assert im.zeile_offen(d, p["kennung"])["ok"] and len(bu.aktiv(d["buchungen"])) == anzahl  # Buchung wieder weg


def test_frage_mit_ganzer_zeile_und_betrag_aus_dem_kontostand():
    d = _leer()
    _import(d, 1, _datei(KAPUTT), "2026-12-01T10:00:00+01:00")
    luecke = {"konto": "Musterbank Giro", "nach": "2026-11-04", "bis": "2026-11-06", "differenz": -12.3}
    offen = im.zeilen_offen(d)
    g = assi.zeilen_gruppe(offen, [], lambda t: im.luecke_zu(t, [luecke]), ["Musterbank Giro", "Karte"], "2026-12-01")
    (e,) = g["eintraege"]
    felder = {f["key"]: f["wert"] for f in e["felder"]}
    assert felder["betrag"] == -12.3 and felder["datum"] == "2026-11-05" and felder["konto"] == "Musterbank Giro"
    assert "-12,30 €" in e["hinweis"] and ["Betrag", "12,3o"] in e["details"][0]["angaben"]
    assert [a["key"] for a in e["aktionen"]] == ["uebernehmen", "keine_buchung"]
    assert im.luecke_zu(offen[0]["teil"], [luecke, {**luecke, "differenz": -1.0}]) is None  # nicht eindeutig: nichts raten
    # dieselbe Sache nur einmal fragen: die Lücke verweist auf die Zeile und gibt keinen eigenen Hinweis
    salden = {"g": {"luecken": [{**luecke, "vorher": 10.0, "weiter": -2.3}]}}
    zeilen = [{**offen[0]["teil"], "kennung": offen[0]["kennung"]}]
    (lu,) = pruefungen.luecken_einordnen(salden, "2026-12-01", "2026-12-01", zeilen)
    assert lu["lage"] == "zeile" and lu["zeile"] == offen[0]["kennung"] and pruefungen.luecken([lu]) == []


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
    assert im.offen(d)["probleme"] == 1  # eine ganze Datei nur einzeln, nie nebenbei mit „alle“
    im.gesehen_setzen(d, "jetzt", probleme=[offen[0]["kennung"]])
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
assert erg["offen"] == {"neu": 0, "probleme": 1} and len(erg["importe"]) == 2 and erg["probleme"] == []
erg = lauf(k.async_import_gesehen(erg["importe"], erg["probleme"], True))
assert erg["offen"] == {"neu": 2, "probleme": 1}

# ab 1.65.0: die unlesbare Zeile ist eine Frage im Berater
k._heute = lambda: "2026-12-01"
k.lernen = types.SimpleNamespace(gruppen=lambda g, _l: g)
k.vorbereitet = []
g = k.assistent_offen(True)["gruppen"][0]
assert g["key"] == "import_zeilen" and len(g["eintraege"]) == 1
eid = g["eintraege"][0]["id"]
assert not lauf(k.async_assistent_entscheiden("import_zeilen", eid, "uebernehmen", {}))["ok"]
assert lauf(k.async_assistent_entscheiden("import_zeilen", eid, "uebernehmen", {"betrag": -12.3}))["ok"]
g = k.assistent_offen(True)["gruppen"][0]
assert g["eintraege"] == [] and g["verworfen"][0]["id"] == eid and im.offen(k.daten)["probleme"] == 0
assert lauf(k.async_assistent_entscheiden("import_zeilen", eid, "offen", None))["ok"] and im.offen(k.daten)["probleme"] == 1
del dateien[PFAD.format(1)]
lauf(k.async_pruefen("Test"))
assert [x["name"][:8] for x in im.dateien(k.daten)] == ["20261202"] and im.offen(k.daten)["probleme"] == 0
''')
