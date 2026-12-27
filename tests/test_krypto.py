"""Krypto-Käufe und ihre Gutschrift im Wallet (ab 1.48.0) – erfundene Daten."""
from __future__ import annotations

from beispiel import PAYPAL, _b

from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import gesamt

WALLET = "Musterwallet BTC"
STAND = "2026-06-30"
# Gutschrift im Wallet je Monat: Wert des Kaufs, Kurs und Gebühr verschieben ihn ein wenig
WERTE = (49.81, 50.12, 49.95, 50.04, 49.9, 50.2)


def _kaeufe():
    roh = []
    for i, wert in enumerate(WERTE):
        mo = i + 1
        roh += [
            _b(f"2026-{mo:02d}-15", -50.0, "Bitpanda GmbH", "", konto=PAYPAL, umsatzart="Sonstige", bid=f"P{mo}"),
            # PayPal holt sich das Geld zwei Tage später per Lastschrift (Finanzguru: Umbuchung)
            _b(f"2026-{mo:02d}-17", -50.0, "PayPal Europe",
               f"10470{mo}/PP.1234.PP/. Bitpanda GmbH, Ihr Einkauf bei Bitpanda GmbH", umbuchung=True, bid=f"G{mo}"),
            _b(f"2026-{mo:02d}-15", wert, "Gutschrift", "", haupt="Einnahmen", unter="Kapitalertraege", konto=WALLET,
               umsatzart="Sonstige", bid=f"W{mo}"),
        ]
    # zwei Käufe am selben Tag, zwei Gutschriften
    roh += [
        _b("2026-03-02", -200.0, "Bitpanda GmbH", "", konto=PAYPAL, umsatzart="Sonstige", bid="P200"),
        _b("2026-03-02", -300.0, "Bitpanda GmbH", "", konto=PAYPAL, umsatzart="Sonstige", bid="P300"),
        _b("2026-03-02", 300.33, "Gutschrift", "", haupt="Einnahmen", unter="Kapitalertraege", konto=WALLET,
           umsatzart="Sonstige", bid="W300"),
        _b("2026-03-02", 199.21, "Gutschrift", "", haupt="Einnahmen", unter="Kapitalertraege", konto=WALLET,
           umsatzart="Sonstige", bid="W200"),
        # Gutschrift ohne Kauf (z. B. eine Prämie der Börse): bleibt Einnahme
        _b("2026-02-20", 1.99, "Gutschrift", "", haupt="Einnahmen", unter="Kapitalertraege", konto=WALLET,
           umsatzart="Sonstige", bid="WP"),
    ]
    return roh


def _bestand():
    bestand: dict = {}
    bu.zusammenfuehren(bestand, _kaeufe(), STAND)
    return bestand


def _vorbereiten(anpassungen=None):
    liste = gesamt.vorbereiten(bu.aktiv(_bestand()), anpassungen or {})
    return {b["id"]: b for b in liste}


def test_gutschrift_im_wallet_gehoert_zum_kauf():
    b = _vorbereiten()
    for mo in range(1, 7):
        w, p = b[f"W{mo}"], b[f"P{mo}"]
        # der Kauf ist die Zahlung im PayPal-Konto – nicht deren Abbuchung beim Girokonto
        assert w["_krypto"] == {"rolle": "gutschrift", "id": p["uid"], "datum": p["datum"], "konto": PAYPAL,
                                "name": "Bitpanda GmbH", "betrag": -50.0, "tage": 0}
        assert p["_krypto"]["rolle"] == "kauf" and p["_krypto"]["id"] == w["uid"] and p["_krypto"]["konto"] == WALLET
        assert w["_umbuchung"] and (w["_haupt"], w["_unter"], w["_kat_quelle"]) == ("Sparen", "Krypto", "peBs")
        assert "_krypto" not in b[f"G{mo}"]
    # zwei Käufe am selben Tag: jede Gutschrift zum Kauf mit dem passenden Betrag
    assert b["W200"]["_krypto"]["id"] == b["P200"]["uid"] and b["W300"]["_krypto"]["id"] == b["P300"]["uid"]
    # ohne Kauf: bleibt, wie Finanzguru sie einordnet
    assert "_krypto" not in b["WP"] and not b["WP"]["_umbuchung"] and b["WP"]["_haupt"] == "Einnahmen"


def test_eigene_angabe_keine_umbuchung_geht_vor():
    uid = next(x["uid"] for x in bu.aktiv(_bestand()) if x["id"] == "W3")
    b = _vorbereiten({"buchungen": {uid: {"umbuchung": False}}})
    assert "_krypto" not in b["W3"] and not b["W3"]["_umbuchung"] and b["W3"]["_haupt"] == "Einnahmen"
    assert "_krypto" not in b["P3"]  # der Kauf bleibt ohne Gutschrift
    assert b["W4"]["_krypto"]["rolle"] == "gutschrift"


def test_keine_einnahmen_und_keine_vertraege_im_wallet():
    erg = gesamt.berechnen(_bestand(), {"heute": "2026-07-01", "stand": STAND})
    assert not [v for v in erg["vertraege"] if v["konto"] == WALLET]
    kauf = [v for v in erg["vertraege"] if v["konto"] == PAYPAL]
    assert kauf and kauf[0]["sparen"] and not kauf[0]["umbuchung"]
    einnahmen = {m["monat"]: round(m["einnahmen"], 2) for m in erg["monate"]}
    assert einnahmen["2026-02"] == 1.99 and all(einnahmen[f"2026-{mo:02d}"] == 0 for mo in (1, 3, 4, 5, 6))
    # Wofür war die Gutschrift: der Kauf
    w = next(x for x in erg["_buchungen"] if x["id"] == "W2")
    assert w["_zweck_fund"]["art"] == "umbuchung"
    assert w["_zweck_fund"]["text"] == f"Gutschrift aus dem Kauf bei Bitpanda GmbH am 15.02.2026 ({PAYPAL})"
    u = erg["pruefungen"]["krypto"]
    assert u["konten"] == [WALLET] and u["verbunden"] == 8 and u["kaeufe_ohne_anzahl"] == 0
    assert u["ohne_kauf_anzahl"] == 1 and u["ohne_kauf"][0]["betrag"] == 1.99
    assert u["summe"] == round(sum(WERTE) + 199.21 + 300.33, 2)
    # im Dienst „buchungen“: krypto an beiden Seiten
    w2 = next(x for x in erg["_buchungen"] if x["id"] == "W2")
    assert bu.kurz(w2)["krypto"]["rolle"] == "gutschrift"


def test_ohne_wallet_keine_uebersicht():
    roh = [x for x in _kaeufe() if x["konto"] != WALLET]
    bestand: dict = {}
    bu.zusammenfuehren(bestand, roh, STAND)
    erg = gesamt.berechnen(bestand, {"heute": "2026-07-01", "stand": STAND})
    assert erg["pruefungen"]["krypto"] is None
    assert not any(x.get("_krypto") for x in erg["_buchungen"])
