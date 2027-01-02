"""Regelmäßige Buchungen ohne Vertrag (ab 1.68.0): Steuerausgleich, Plus oder Minus, letzter Betrag als Maß – erfundene
Daten."""

import beispiel

from custom_components.pebs_kontoauszuege import assistent as assi
from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import gesamt

AMT = "Finanzamt Musterland"
ERSTATTUNGEN = [("2022-12-13", 1300.0), ("2023-11-06", 1900.0), ("2025-01-21", 2300.0), ("2026-01-20", 1800.0)]


def _steuer(reihe, **x):
    return [beispiel._b(d, b, AMT, f"Erstatt.00000/00000 Eink.st {int(d[:4]) - 1}" if b > 0 else "Einkommensteuer Nachzahlung",
                        "Finanzen", "Steuern", umsatzart="Ueberweisung", **x) for d, b in reihe]


def _rechnen(liste, stand, heute=None, **kontext):
    bestand: dict = {}
    bu.zusammenfuehren(bestand, liste, stand)
    return gesamt.berechnen(bestand, {"heute": heute or stand, "stand": stand, "puffer": 0, **kontext})


def _einer(erg, name=AMT):
    treffer = [v for v in erg["vertraege"] if v["name"] == name]
    assert len(treffer) == 1, [v["name"] for v in erg["vertraege"]]
    return treffer[0]


def test_steuerausgleich_nimmt_die_letzte_zahlung_und_fragt_nicht():
    fg = {"vertrag": True, "turnus": "jaehrlich", "vid": "fg-1"}
    for x in ({}, fg):  # mit und ohne Vertrag von Finanzguru
        erg = _rechnen(_steuer([*ERSTATTUNGEN, ("2026-12-11", 550.0)], **x), "2027-01-02")
        v = _einer(erg)
        assert v["regelbuchung"] and v["zyklus"] == "jährlich" and v["status"] == "aktiv" and v["anzahl"] == 5
        assert (v["betrag"], v["richtung"], v["jahresbetrag"], v["naechste"]) == (550.0, "einnahme", 550.0, "2027-12-11")
        assert v["spanne"] == [550.0, 2300.0] and not v["plus_minus"] and v["preisaenderungen"] == []
        assert not [h for h in erg["hinweise"] if h.get("vertrag") == v["id"]]
        t = next(t for t in erg["kalender"] if t["vertrag"] == v["id"])
        assert t["datum"] == "2027-12-11" and t["betrag"] == 550.0 and t["regelbuchung"] and t["variabel"]


def test_nachzahlung_laeuft_in_derselben_reihe_weiter():
    """Ein Jahr wird bezahlt statt erstattet: dieselbe Buchungsreihe, erwartet wird danach eine Abbuchung."""
    alt = _rechnen(_steuer(ERSTATTUNGEN), "2026-02-01")
    bekannt = alt["_bekannte_vertraege"]
    erg = _rechnen(_steuer([*ERSTATTUNGEN, ("2027-02-10", -240.0)]), "2027-03-01", bekannte_vertraege=bekannt)
    v = _einer(erg)
    assert v["id"] == _einer(alt)["id"]  # eigene Angaben hängen an der Kennung
    assert (v["betrag"], v["richtung"], v["status"]) == (240.0, "ausgabe", "aktiv") and v["plus_minus"]
    assert v["saldo"] == 1300 + 1900 + 2300 + 1800 - 240 and v["verlauf_vz"][-1] == ["2027-02-10", -240.0]
    # und im Jahr darauf wieder eine Erstattung
    v = _einer(_rechnen(_steuer([*ERSTATTUNGEN, ("2027-02-10", -240.0), ("2027-12-01", 90.0)]), "2027-12-31"))
    assert (v["betrag"], v["richtung"], v["anzahl"]) == (90.0, "einnahme", 6)


def test_immer_abwechselnd_plus_und_minus():
    v = _einer(_rechnen(_steuer([("2024-11-10", 300.0), ("2025-12-01", -80.0), ("2026-11-20", 120.0)]), "2026-12-01"))
    assert v["betrag"] == 120.0 and v["richtung"] == "einnahme" and v["saldo"] == 340.0


def test_nachtrag_zum_selben_bescheid_ist_kein_neuer_termin():
    v = _einer(_rechnen(_steuer([*ERSTATTUNGEN, ("2026-02-10", 12.5)]), "2026-03-01"))
    assert v["betrag"] == 1800.0 and v["zusatz"] == [["2026-02-10", 12.5]] and v["naechste"] == "2027-01-20"


def test_spaeter_bescheid_erinnert_nur():
    """Die Termine schwankten um bis zu elf Wochen – so lange wird gewartet; danach ein Hinweis ohne Warnung."""
    reihe = _steuer(ERSTATTUNGEN)
    assert _einer(_rechnen(reihe, "2026-02-01", "2026-02-01"))["status"] == "aktiv"
    filler = [beispiel._b("2027-03-20", -5.0, "Musterladen", "Einkauf")]
    assert _einer(_rechnen(reihe + filler, "2027-03-20"))["status"] == "aktiv"
    filler = [beispiel._b("2027-06-01", -5.0, "Musterladen", "Einkauf")]
    erg = _rechnen(reihe + filler, "2027-06-01")
    v = _einer(erg)
    h = [h for h in erg["hinweise"] if h.get("vertrag") == v["id"]]
    assert v["status"] == "überfällig" and len(h) == 1
    assert h[0]["titel"] == f"Noch nicht da: {AMT}" and h[0]["schwere"] == "info"
    e, _offen = assi.hinweis_eintrag({**h[0], "offen": True}, "2027-06-01")
    assert next(a for a in e["aktionen"] if a["key"] == "beendet")["name"] == "Kommt nicht mehr"


def test_andere_steuern_und_vorauszahlungen_bleiben_wie_sie_sind():
    vz = [beispiel._b(d, -200.0, AMT, "Einkommensteuer Vorauszahlung", "Finanzen", "Steuern", mandat="MD-VZ",
                      gl="DE00ZZZ00000000009") for d in ("2025-12-10", "2026-03-10", "2026-06-10", "2026-09-10")]
    erg = _rechnen([*_steuer(ERSTATTUNGEN), *vz], "2026-10-01")
    je = {v["zyklus"]: v for v in erg["vertraege"]}
    assert je["jährlich"]["regelbuchung"] and je["jährlich"]["anzahl"] == 4
    assert not je["vierteljährlich"].get("regelbuchung") and je["vierteljährlich"]["betrag"] == 200.0


def test_andere_zahlungen_an_die_landeskasse_gehoeren_nicht_dazu():
    """Gebühren an die Landeskasse sind kein Steuerausgleich (ab 1.69.0) – mit Einkommensteuer im Text schon."""
    kasse = "Landesoberkasse Musterland"
    gebuehr = [beispiel._b("2022-09-19", -130.0, kasse, "Kassenzeichen 0000000000001", umsatzart="Ueberweisung"),
               beispiel._b("2022-09-19", -130.0, kasse, "Kassenzeichen 0000000000002", umsatzart="Ueberweisung"),
               beispiel._b("2025-02-04", -10.0, kasse, "Kassenzeichen 0000000000003", umsatzart="Ueberweisung")]
    v = _einer(_rechnen([*_steuer(ERSTATTUNGEN), *gebuehr], "2026-02-01"))
    assert v["anzahl"] == 4 and v["saldo"] == 7300.0 and not v["plus_minus"] and "zusatz" not in v
    steuer = beispiel._b("2027-01-10", -99.0, kasse, "Einkommensteuer 2025", umsatzart="Ueberweisung")
    v = _einer(_rechnen([*_steuer(ERSTATTUNGEN), *gebuehr, steuer], "2027-02-01"))
    assert v["anzahl"] == 5 and v["betrag"] == 99.0 and v["richtung"] == "ausgabe"


def _verein(extra=()):
    return [beispiel._b(d, b, "Musterverein Abrechnung", "Jahresabrechnung", "Wohnen", "Nebenkosten", umsatzart="Gutschrift",
                        vertrag=True, turnus="jaehrlich", vid="fg-2")
            for d, b in (("2023-05-10", 80.0), ("2024-05-12", 190.0), ("2025-05-11", 60.0), *extra)]


def test_eigene_angabe_macht_aus_jedem_eintrag_eine_regelmaessige_buchung():
    erg = _rechnen(_verein(), "2025-06-01")
    v = _einer(erg, "Musterverein Abrechnung")
    assert not v.get("regelbuchung") and v["betrag"] == 60.0  # jährlich: die letzte Zahlung, nicht der mittlere Wert
    frage = [h for h in erg["hinweise"] if h["art"] == "vertrag_fraglich"]
    assert len(frage) == 1 and "60,00 € jährlich" in frage[0]["titel"]

    anp = {"vertraege": {v["id"]: {"regelbuchung": True}}}
    minus = beispiel._b("2026-05-09", -35.0, "Musterverein Abrechnung", "Jahresabrechnung", "Wohnen", "Nebenkosten")
    einkauf = beispiel._b("2025-09-01", -12.0, "Musterverein Abrechnung", "Festkarte", "Freizeit", "Feste")
    erg = _rechnen([*_verein(), einkauf, minus], "2026-06-01", anpassungen=anp, bekannte_vertraege=erg["_bekannte_vertraege"])
    n = _einer(erg, "Musterverein Abrechnung")
    assert n["id"] == v["id"] and n["regelbuchung"] and n["angepasst"]
    assert (n["betrag"], n["richtung"], n["anzahl"], n["naechste"]) == (35.0, "ausgabe", 4, "2027-05-09")
    assert not [h for h in erg["hinweise"] if h["art"] == "vertrag_fraglich"]
    assert len(erg["_bekannte_vertraege"][v["id"]]["uids"]) == 4  # auch an der Nachzahlung wiederzuerkennen


def test_abgewaehlt_zaehlt_wieder_als_vertrag():
    liste = _steuer(ERSTATTUNGEN)
    erg = _rechnen(liste, "2026-02-01")
    anp = {"vertraege": {_einer(erg)["id"]: {"regelbuchung": False}}}
    v = _einer(_rechnen(liste, "2026-02-01", anpassungen=anp, bekannte_vertraege=erg["_bekannte_vertraege"]))
    assert not v.get("regelbuchung") and v["betrag"] == 1800.0


def test_monatlich_schwankend_bleibt_beim_mittleren_wert():
    b = [beispiel._b(f"2026-{m:02d}-15", -x, "Mustermobil GmbH", "Rechnung", "Wohnen", "Mobilfunk", mandat="MD-M",
                     gl="DE00ZZZ00000000003") for m, x in enumerate((20.0, 31.0, 24.0, 40.0, 30.0, 22.0), start=1)]
    v = _einer(_rechnen(b, "2026-07-01"), "Mustermobil GmbH")
    assert v["variabel"] and v["betrag"] == 30.0 and v["betrag_typisch"] == 30.0
