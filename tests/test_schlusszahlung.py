"""Letzte Zahlung zu anderem Preis (ab 1.46.0): Eine einzelne Zahlung genau zum nächsten Termin, nach der keine mehr
kam, zählt zum Vertrag, sobald er auch mit ihr beendet ist. Erfundene Buchungen, keine echten Daten."""

from beispiel import GIRO, PAYPAL, _b

from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import gesamt

STREAM = "Musterstream GmbH"
GL_STREAM = "DE00ZZZ00000000001"
GL_VERS = "DE00ZZZ00000000002"


def _abo(schluss=None, extra=(), konto=GIRO):
    """Monatsabo: 2025 jeden 28. 19,99 €, danach ggf. eine Zahlung ``schluss`` = (Datum, Betrag)."""
    def zahlung(datum, betrag, bid, zweck="Abo Musterstream"):
        if konto == PAYPAL:
            return _b(datum, -betrag, STREAM, zweck, "Freizeit", "Serien & Filme", konto=PAYPAL,
                      umsatzart="Sonstige", bid=bid)
        return _b(datum, -betrag, STREAM, zweck, "Freizeit", "Serien & Filme", umsatzart="SEPA-Lastschrift",
                  mandat="MD-STREAM-1", gl=GL_STREAM, bid=bid)

    roh = [zahlung(f"2025-{m:02d}-28", 19.99, f"A{m}") for m in range(1, 13)]
    if schluss:
        roh.append(zahlung(schluss[0], schluss[1], "A-SCHLUSS"))
    roh += [zahlung(d, b, f"X{i}", "Einzelkauf Musterstream") for i, (d, b) in enumerate(extra)]
    return roh


def _lauf(roh, stand, anp=None, bekannt=None):
    bestand: dict = {}
    bu.zusammenfuehren(bestand, [dict(x) for x in roh], stand)
    return gesamt.berechnen(bestand, {"heute": stand, "stand": stand, "anpassungen": {"vertraege": anp or {}},
                                      "bekannte_vertraege": bekannt or {}})


def _vertraege(erg, name):
    return [v for v in erg["vertraege"] if v["name"].startswith(name)]


def test_letzte_zahlung_zu_neuem_preis_zaehlt_zum_vertrag():
    erg = _lauf(_abo(schluss=("2026-01-28", 29.99)), "2026-12-01")
    (v,) = _vertraege(erg, "Musterstream")
    assert (v["status"], v["erste"], v["letzte"], v["beendet_seit"]) == ("beendet", "2025-01-28", "2026-01-28",
                                                                         "2026-01-28")
    assert (v["anzahl"], v["summe"]) == (13, round(12 * 19.99 + 29.99, 2))
    # Betrag und Jahresbetrag bleiben die regulären, die Schlusszahlung steht für sich
    assert (v["betrag"], v["jahresbetrag"], v["preisaenderungen"]) == (19.99, round(19.99 * 12, 2), [])
    assert v["schlusszahlung"] == {"datum": "2026-01-28", "betrag": 29.99, "vorher": 19.99, "prozent": 50.0,
                                   "vorige": "2025-12-28"}
    assert v["verlauf"][-1] == ["2026-01-28", 29.99]


def test_ueber_paypal_konto_wie_ein_abo_beim_haendler():
    erg = _lauf(_abo(schluss=("2026-01-28", 29.99), konto=PAYPAL), "2026-12-01")
    (v,) = _vertraege(erg, "Musterstream")
    assert (v["letzte"], v["anzahl"], v["schlusszahlung"]["prozent"]) == ("2026-01-28", 13, 50.0)


def test_solange_der_vertrag_weiterlaufen_koennte_bleibt_sie_einzeln():
    # am 20.02. ist die Zahlung vom 28.02. noch gar nicht fällig – vielleicht kommt sie zum neuen Preis
    erg = _lauf(_abo(schluss=("2026-01-28", 29.99)), "2026-02-20")
    (v,) = _vertraege(erg, "Musterstream")
    assert (v["letzte"], v["anzahl"], v["status"]) == ("2025-12-28", 12, "überfällig")
    assert "schlusszahlung" not in v


def test_anderer_einkauf_beim_haendler_verhindert_es():
    erg = _lauf(_abo(schluss=("2026-01-28", 29.99), extra=[("2025-07-10", 4.99)]), "2026-12-01")
    (v,) = _vertraege(erg, "Musterstream")
    assert (v["letzte"], v["anzahl"]) == ("2025-12-28", 12)
    assert "schlusszahlung" not in v


def test_nicht_zum_termin_oder_zu_weit_weg_vom_preis():
    # zwei Wochen neben dem Termin bzw. mehr als doppelt so hoch: keine Schlusszahlung
    for schluss in (("2026-02-12", 29.99), ("2026-01-28", 44.99)):
        (v,) = _vertraege(_lauf(_abo(schluss=schluss), "2026-12-01"), "Musterstream")
        assert (v["letzte"], v["anzahl"]) == ("2025-12-28", 12), schluss
        assert "schlusszahlung" not in v


def test_gehalt_mit_weihnachtsgeld_am_ende_bleibt_einzeln():
    def gehalt(datum, betrag, bid):
        return _b(datum, betrag, "Musterfirma GmbH", "Lohn Gehalt", "Einnahmen", "Gehalt", umsatzart="Gutschrift",
                  bid=bid)

    roh = [gehalt(f"2026-{m:02d}-28", 2500.0, f"G{m}") for m in range(1, 11)] + [gehalt("2026-11-27", 4300.0, "G11")]
    (v,) = _vertraege(_lauf(roh, "2026-12-01"), "Musterfirma")
    assert (v["letzte"], v["anzahl"], v["status"]) == ("2026-10-28", 10, "aktiv")
    assert "schlusszahlung" not in v


def test_als_beendet_markiert_bleibt_es_ohne_hinweis():
    roh = _abo(schluss=("2026-01-28", 29.99))
    erg0 = _lauf(roh, "2026-12-01")
    (v0,) = _vertraege(erg0, "Musterstream")
    # markiert, als die Schlusszahlung noch nicht dazugehörte: Tag der letzten Zahlung damals = 28.12.2025
    erg = _lauf(roh, "2026-12-01", {v0["id"]: {"beendet": "2025-12-28"}}, erg0["_bekannte_vertraege"])
    v = next(x for x in erg["vertraege"] if x["id"] == v0["id"])
    assert v["beendet_eigen"] and not v.get("beendet_aufgehoben")
    assert not [h for h in erg["hinweise"] if h.get("vertrag") == v["id"] and h["art"] == "wieder_gebucht"]
    # zum alten Preis weitergebucht ist keine Schlusszahlung – das hebt die Markierung weiter auf
    roh2 = _abo(schluss=("2026-01-28", 19.99))
    erg2 = _lauf(roh2, "2026-12-01", {v0["id"]: {"beendet": "2025-12-28"}}, erg0["_bekannte_vertraege"])
    v2 = next(x for x in erg2["vertraege"] if x["id"] == v0["id"])
    assert "schlusszahlung" not in v2 and v2.get("beendet_aufgehoben") == "2025-12-28"


def test_mit_vertragsnummer_anteilige_letzte_zahlung():
    def beitrag(datum, betrag, bid):
        return _b(datum, -betrag, "Musterversicherung AG", "Beitrag Vertrag 7712345678 Hausrat", "Versicherungen",
                  "Hausrat", umsatzart="SEPA-Lastschrift", mandat="MD-VERS-1", gl=GL_VERS, bid=bid)

    roh = [beitrag(f"2025-{m:02d}-01", 40.0, f"V{m}") for m in range(1, 13)] + [beitrag("2026-01-01", 30.0, "V13")]
    (v,) = _vertraege(_lauf(roh, "2026-12-01"), "Musterversicherung")
    assert (v["letzte"], v["anzahl"], v["betrag"], v["status"]) == ("2026-01-01", 13, 40.0, "beendet")
    assert (v["schlusszahlung"]["betrag"], v["schlusszahlung"]["prozent"]) == (30.0, -25.0)
