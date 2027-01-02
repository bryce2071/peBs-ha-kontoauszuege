"""Hinweise für „Zu entscheiden“ im peBs Assistenten (ab 1.55.0) – erfundene Hinweise."""

from __future__ import annotations

import pytest

from custom_components.pebs_kontoauszuege import assistent as assi

HEUTE = "2027-01-01"


def _hinweise() -> list[dict]:
    return [
        {"id": "abo:1", "art": "abo", "schwere": "niedrig", "bereich": "Verträge", "titel": "Muster-Abo", "text": "T.",
         "offen": True},
        {"id": "ausgeblieben:2", "art": "ausgeblieben", "schwere": "hoch", "bereich": "Verträge",
         "titel": "Abbuchung ausgeblieben: Muster", "text": "Fehlt.", "betrag": 12.5, "vertrag": "v1", "offen": True},
        {"id": "doppelt:3", "art": "doppelt", "schwere": "mittel", "bereich": "Buchungen", "titel": "Doppelt?",
         "text": "x", "offen": False, "antwort": {"status": "spaeter", "spaeter": "2027-02-01", "notiz": "abwarten"}},
    ]


def test_gruppe_wichtiges_zuerst_und_beendet_nur_am_vertrag():
    g = assi.gruppen(_hinweise(), HEUTE, True)[0]
    assert [e["id"] for e in g["eintraege"]] == ["ausgeblieben:2", "abo:1"]
    erster, zweiter = g["eintraege"]
    assert [a["key"] for a in erster["aktionen"]] == ["erledigt", "hat_sich_erledigt", "beendet", "anders"]
    assert erster["betrag"] == 12.5 and erster["unter"].startswith("Wichtig")
    assert "beendet" not in [a["key"] for a in zweiter["aktionen"]]
    zu = g["verworfen"][0]
    assert zu["id"] == "doppelt:3" and "später bis 01.02.2027" in zu["unter"] and "Notiz: abwarten" in zu["hinweis"]
    assert [a["key"] for a in zu["aktionen"]] == ["offen"]
    assert assi.gruppen(_hinweise(), HEUTE)[0]["verworfen"] == []


def test_antworten():
    assert assi.hinweis_antwort("hat_sich_erledigt", None)["antwort"] == "hat_sich_erledigt"
    a = assi.hinweis_antwort("anders", {"zustand": "spaeter", "wieder_am": "2027-03-01", "notiz": " n "})
    assert a == {"antwort": "spaeter", "spaeter": "2027-03-01", "notiz": "n"}
    assert assi.hinweis_antwort("anders", {"zustand": "wartet", "wieder_am": "2027-03-01"})["spaeter"] is None
    with pytest.raises(ValueError):
        assi.hinweis_antwort("anders", {})
    with pytest.raises(ValueError):
        assi.hinweis_antwort("beendet", None)


def test_belege_in_der_frage():
    """Ab 1.60.0: die Buchungen stehen in der Frage; der Zweck wird gleich dort eingetragen."""
    buchung = {"id": "fg:1", "datum": "2026-12-28", "betrag": -12.0, "gegenpartei": "PayPal", "zweck": "Text", "konto": "Giro",
               "belege": [{"quelle": "pebs_assistent", "id": "d123"}]}
    gefragt = []

    def suchen(f):
        gefragt.append(f)
        return {"anzahl": 30, "buchungen": [buchung]}

    hs = [{"id": "doppelt:1", "art": "doppelt", "titel": "Doppelt?", "text": "", "filter": {"ids": ["fg:1"]}},
          {"id": "ausgeblieben:1", "art": "ausgeblieben", "titel": "weg", "text": "", "vertrag": "v1"},
          {"id": "zweck_unklar:1", "art": "zweck_unklar", "titel": "Zweck?", "text": "", "filter": {"ids": ["fg:1"]}},
          {"id": "export_alt:1", "art": "export_alt", "titel": "alt", "text": ""}]
    je = {e["id"]: e for e in assi.gruppen(hs, "2027-01-01", False, suchen)[0]["eintraege"]}
    z = je["doppelt:1"]["details"][0]
    assert z["dokument"] == "d123" and z["betrag"] == -12.0 and z["text"] == "Text"
    assert gefragt[1]["vertrag"] == "v1" and "1 von 30" in je["ausgeblieben:1"]["details_titel"]
    assert je["zweck_unklar:1"]["felder"][0]["key"] == "zweck:fg:1" and je["zweck_unklar:1"]["aktionen"][0]["key"] == "zweck"
    assert "details" not in je["export_alt:1"]
