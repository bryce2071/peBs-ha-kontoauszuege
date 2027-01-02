"""Kassenzettel fehlt, Tankungen aus peBs Fahrtenbuch, Trinkgeld und Bons ohne Zahlungsart (ab 1.61.0) – erfundene Daten."""

import copy

from beispiel import _b

from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import einkaeufe as ek
from custom_components.pebs_kontoauszuege import gesamt, tanken

STAND = "2026-12-20"
KONTEXT = {"heute": "2026-12-21", "stand": STAND, "puffer": 300, "ablage": "Drive › export"}


def _karte(datum, betrag, gegen, bid, haupt="Essen & Trinken", unter="Lebensmittel", **mehr):
    return _b(datum, betrag, gegen, "Kartenzahlung girocard", haupt, unter, bid=bid,
              **{"umsatzart": "Kartenzahlung", **mehr})


BUCHUNGEN = [
    _karte("2026-12-18", -41.30, "TANKSTELLE MUSTERDORF", "T1", "Mobilitaet", "Tanken"),
    _karte("2026-12-10", -60.00, "TANKSTELLE MUSTERSTADT", "T2", "Mobilitaet", "Tanken"),
    _karte("2026-12-15", -23.45, "MUSTERMARKT", "L1"),
    _karte("2026-12-14", -8.20, "BAECKEREI BEISPIEL", "L2"),
    _karte("2026-08-01", -9.90, "MUSTERMARKT", "L3"),
    _karte("2026-12-13", -44.00, "GASTHAUS MUSTER", "R1", "Essen & Trinken", "Restaurants"),
    _karte("2026-12-12", -55.00, "GASTHAUS MUSTER", "R2", "Essen & Trinken", "Lebensmittel"),
    _karte("2026-12-16", -12.50, "Imbiss Beispiel", "P1", "Essen & Trinken", "Restaurants", umsatzart="Sonstige"),
    _karte("2026-12-11", -30.00, "Modeladen", "O1", "Lifestyle", "Bekleidung", umsatzart="SEPA-Lastschrift"),
    _karte("2026-12-11", 15.00, "MUSTERMARKT", "G1"),
]
BONS = [
    {"id": "b1", "haendler": "Mustermarkt", "woerter": ["mustermarkt"], "datum": "2026-12-15", "summe": 23.45,
     "karte": 23.45, "anzahl": 1, "artikel": ["Muster-Milch"], "aufteilung": []},
    {"id": "b2", "haendler": "Gasthaus Muster", "woerter": ["gasthaus"], "datum": "2026-12-12", "summe": 40.00,
     "karte": 40.00, "anzahl": 2, "artikel": ["Suppe", "Braten"], "aufteilung": []},
    # Bon nennt keine Zahlungsart (z. B. mit PayPal bezahlt)
    {"id": "b3", "haendler": "Imbiss Beispiel", "woerter": ["imbiss beispiel"], "datum": "2026-12-15", "summe": 12.50,
     "karte": 0, "bar": 0, "gutschein": 0, "anzahl": 1, "artikel": ["Pommes"], "aufteilung": []},
    # bar bezahlt: darf nie an eine Kartenzahlung, auch wenn Laden und Betrag passen
    {"id": "b4", "haendler": "Bäckerei Beispiel", "woerter": ["baeckerei"], "datum": "2026-12-14", "summe": 8.20,
     "karte": 0, "bar": 8.20, "gutschein": 0, "anzahl": 1, "artikel": ["Brot"], "aufteilung": []},
]
TANKUNGEN = [{"id": "t1", "datum": "2026-12-09", "eur": 60.02, "liter": 33.5, "preis_l": 1.791, "km_stand": 12345,
              "voll": True, "beleg": "b-1"},
             {"id": "t2", "datum": "2026-11-01", "eur": 41.30, "liter": 22.0, "preis_l": 1.877, "km_stand": 12000}]


def _rechnen(**mehr):
    bestand: dict = {}
    bu.zusammenfuehren(bestand, copy.deepcopy(BUCHUNGEN), STAND)
    return gesamt.berechnen(bestand, {**KONTEXT, "einkaeufe": {"bons": copy.deepcopy(BONS), "alt": {}},
                                      "tanken": {"tankungen": TANKUNGEN, "offen": ["fg:T1"]}, **mehr})


def _kurz(erg):
    return {b["uid"].split(":")[1]: bu.kurz(b) for b in erg["_buchungen"]}


def test_fehlende_kassenzettel():
    erg = _rechnen()
    k = _kurz(erg)
    assert {n: k[n]["beleg_fehlt"] for n in k if k[n]["beleg_fehlt"]} == {"T1": "neu", "L2": "neu", "R2": "neu", "L3": "alt"}
    assert erg["einkaeufe"]["fehlt_anzahl"] == 3
    assert erg["einkaeufe"]["fehlt_summe"] == 104.5
    treffer = bu.suchen(erg["_buchungen"], {"einkauf": "fehlt"})
    assert {b["id"] for b in treffer["buchungen"]} == {"fg:T1", "fg:L2", "fg:R2", "fg:L3"}


def test_gibt_es_nicht_und_zugeordneter_beleg():
    k = _kurz(_rechnen(anpassungen={"buchungen": {"fg:L2": {"ohne_beleg": True}, "fg:T1": {"belege": [
        {"quelle": "paperless", "id": "12", "titel": "Tankquittung", "art": "Tankquittung"}]}}}))
    assert k["L2"]["ohne_beleg"] and not k["L2"]["beleg_fehlt"]
    assert not k["T1"]["beleg_fehlt"]


def test_trinkgeld_nur_im_restaurant():
    k = _kurz(_rechnen())
    assert k["R1"]["einkauf"]["id"] == "b2"
    assert k["R1"]["einkauf"]["grund"] == "trinkgeld" and k["R1"]["einkauf"]["trinkgeld"] == 4.0
    assert k["R2"]["einkauf"] is None


def test_bon_ohne_zahlungsart():
    k = _kurz(_rechnen())
    assert k["P1"]["einkauf"]["id"] == "b3"
    assert k["L2"]["einkauf"] is None
    fremd = {**BONS[2], "woerter": ["anderer laden"]}
    alle = [b for b in _rechnen()["_buchungen"] if not b.get("_bon_teil")]
    assert ek.zuordnen(alle, [fremd]) == {}


def test_tankung_an_der_buchung():
    erg = _rechnen()
    k = _kurz(erg)
    assert k["T2"]["tankung"]["liter"] == 33.5 and k["T2"]["tankung"]["beleg"] == "b-1"
    assert k["T2"]["zweck_fund"]["text"] == "Tanken: 33,50 l zu 1,791 €/l"
    assert k["T2"]["zweck_fund"]["quelle"] == "Fahrtenbuch"
    assert k["T1"]["tankung"] is None and k["T1"]["tank_offen"]


def test_tankungen_kommen_ohne_neue_auswertung_dazu():
    alle = _rechnen()["_buchungen"]
    assert not tanken.anwenden(alle, TANKUNGEN, ["fg:T1"])  # nichts Neues
    assert not tanken.anwenden(alle, None, None)  # Fahrtenbuch antwortet nicht: bleibt
    neu = [*TANKUNGEN, {"id": "t3", "datum": "2026-12-18", "eur": 41.30, "liter": 22.5, "preis_l": 1.836, "km_stand": 12800}]
    assert tanken.anwenden(alle, neu, [])
    t1 = bu.kurz(next(b for b in alle if b["uid"] == "fg:T1"))
    assert t1["tankung"]["id"] == "t3" and not t1["tank_offen"] and not t1["beleg_fehlt"]
    assert t1["zweck_fund"]["quelle"] == "Fahrtenbuch"
    assert bu.suchen(alle, {"suche": "22,50 l"})["anzahl"] == 1
    assert tanken.anwenden(alle, TANKUNGEN, ["fg:T1"])  # Tankung gelöscht
    assert bu.kurz(next(b for b in alle if b["uid"] == "fg:T1"))["beleg_fehlt"] == "neu"
