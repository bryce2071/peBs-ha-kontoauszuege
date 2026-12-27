"""Hinweise abhaken wie „Zu tun“ im peBs Assistenten (ab 1.47.0) – erfundene Hinweise."""

from __future__ import annotations

import pytest

from custom_components.pebs_kontoauszuege import hinweise as hs
from custom_components.pebs_kontoauszuege import pruefungen, verbund

HEUTE = "2026-12-27"
ZEIT = "2026-12-27T18:00:00+01:00"


def _h(hid: str, schwere: str = "mittel") -> dict:
    return {"id": hid, "art": "test", "titel": f"Muster {hid}", "schwere": schwere, "betrag": 0.0, "text": "…"}


def test_zustaende_wie_im_assistenten():
    assert hs.status_sauber("ignorieren") == "ignoriert"
    assert hs.status_sauber("zuruecksetzen") == "offen"
    assert hs.status_sauber("nichts_zu_tun") == "hat_sich_erledigt"
    assert hs.status_sauber("nein") == "abgelehnt"
    with pytest.raises(ValueError):
        hs.status_sauber("vielleicht")
    assert hs.antwort_neu("offen", None, HEUTE, ZEIT) is None
    assert hs.antwort_neu("zu_pruefen", None, HEUTE, ZEIT) == {"status": "zu_pruefen", "zeit": ZEIT, "von": "hand"}
    a = hs.antwort_neu("spaeter", "2027-01-10", HEUTE, ZEIT)
    assert a["status"] == "offen" and a["spaeter"] == "2027-01-10"
    # ohne Tag wie früher 30 Tage
    assert hs.antwort_neu("spaeter", None, HEUTE, ZEIT)["spaeter"] == "2027-01-26"
    with pytest.raises(ValueError):
        hs.antwort_neu("spaeter", HEUTE, HEUTE, ZEIT)  # erst ab morgen
    with pytest.raises(ValueError):
        hs.antwort_neu("spaeter", "2030-01-01", HEUTE, ZEIT)  # höchstens zwei Jahre


def test_alte_antworten_gelten_weiter():
    alt = {"a": {"art": "erledigt", "notiz": "", "zeit": "2026-12-01T10:00:00+01:00"},
           "b": {"art": "ignorieren", "notiz": "egal", "zeit": "2026-12-01T10:00:00+01:00"},
           "c": {"art": "spaeter", "notiz": "", "zeit": "2026-12-20T10:00:00+01:00"},
           "d": {"art": "notiz", "notiz": "nur eine Notiz", "zeit": "2026-12-01T10:00:00+01:00"},
           "e": {"status": "zu_klaeren", "zeit": ZEIT}}
    # lesen ohne umzustellen
    assert hs.stand(alt["a"], HEUTE)["status"] == "erledigt"
    assert hs.stand(alt["b"], HEUTE)["status"] == "ignoriert"
    st = hs.stand(alt["c"], HEUTE)
    assert st["status"] == "spaeter" and st["spaeter"] == "2027-01-19" and not st["offen"]  # 30 Tage ab der Antwort
    assert hs.stand(alt["d"], HEUTE) == {"status": "offen", "offen": True, "zu": False,
                                         "zeit": "2026-12-01T10:00:00+01:00", "notiz": "nur eine Notiz"}
    # umstellen beim Laden: nur die alten, Notizen und Zeiten bleiben
    assert hs.umstellen(alt) == 4
    assert alt["b"] == {"status": "ignoriert", "notiz": "egal", "zeit": "2026-12-01T10:00:00+01:00"}
    assert alt["c"]["spaeter"] == "2027-01-19" and alt["c"]["status"] == "offen"
    assert alt["e"] == {"status": "zu_klaeren", "zeit": ZEIT}
    assert hs.umstellen(alt) == 0


def test_offen_zurueckgestellt_und_abgeschlossen():
    hinweise = [_h("a"), _h("b"), _h("c"), _h("d"), _h("e"), _h("f")]
    antworten = {
        "a": {"status": "zu_pruefen", "zeit": ZEIT},  # noch zu tun – bleibt offen
        "b": {"status": "offen", "spaeter": "2027-01-05", "zeit": ZEIT},  # zurückgestellt
        "c": {"status": "offen", "spaeter": "2026-12-27", "zeit": ZEIT},  # Tag ist da – wieder oben
        "d": {"status": "hat_sich_erledigt", "zeit": ZEIT, "von": "hand"},
        "e": {"status": "abgelehnt", "zeit": ZEIT},
    }
    hinweise = pruefungen.antworten_neu_anwenden(hinweise, antworten, HEUTE)
    je = {h["id"]: h for h in hinweise}
    assert [h["id"] for h in hinweise if h["offen"]] == ["a", "c", "f"]
    assert je["a"]["antwort"]["status"] == "zu_pruefen"
    assert je["b"]["antwort"]["status"] == "spaeter" and je["b"]["antwort"]["spaeter"] == "2027-01-05"
    assert je["c"]["antwort"]["wieder"] == "2026-12-27"
    assert "antwort" not in je["f"]
    # Stand im peBs-Verbund
    assert [verbund.status(je[k]) for k in "abcdef"] == ["offen", "spaeter", "offen", "erledigt", "ignoriert", "offen"]
    # abgeschlossene unten
    assert {h["id"] for h in hinweise[-3:]} == {"b", "d", "e"}


def test_rueckmeldung():
    assert hs.text(hs.stand({"status": "offen", "spaeter": "2027-01-05"}, HEUTE)) == \
        "Zurückgestellt – kommt am 05.01.2027 wieder."
    assert hs.text(hs.stand({"status": "abgelehnt"}, HEUTE)) == "Abgeschlossen: „nein – mache ich nicht“."
    assert hs.text(hs.stand({"status": "wartet"}, HEUTE)) == "Zustand: „wartet auf Antwort“."
    assert hs.text(hs.stand(None, HEUTE)) == "Wieder offen."
