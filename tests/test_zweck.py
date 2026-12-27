"""Wofür war die Buchung (ab 1.43.0, zweck.py). Erfundene Buchungen."""

from beispiel import GIRO, _b as roh
from test_paypal_belege import _lauf
from test_paypal_fremd import _roh

from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import zweck as z


def _b(uid="x", name="", zweck="", betrag=-10.0, **mehr):
    return {"uid": uid, "datum": "2026-05-10", "betrag": betrag, "gegenpartei": name, "zweck": zweck, "umsatzart": "",
            **mehr}


def test_reihenfolge_und_quellen():
    e = z.ermitteln
    assert e(_b(name="Musterladen", _notiz="Geschenk für Oma"))["art"] == "notiz"
    x = e(_b(name="Amazon", _bestellung={"shop": "Amazon", "artikel": ["Musterlampe", "Kabel"], "mehr": 1}))
    assert (x["art"], x["text"], x["quelle"]) == ("beleg", "Musterlampe; Kabel +1", "Bestellung Amazon")
    assert e(_b(name="Amazon", betrag=10.0, _haendler_beleg={"haendler": "Amazon", "artikel": "Lampe"}))["text"] == \
        "Erstattung: Lampe"
    assert e(_b(name="Erika Muster", zweck="Miete Mai 2026"))["art"] == "bank"
    assert e(_b(name="Sparrate Kind"))["art"] == "name"
    assert e(_b(name="Tankhof", zweck="Tankhof/Musterstadt/DE 10.05.2026 um 10:00:00 Uhr 123456", _haupt="Mobilitaet",
                _unter="Tanken")) == {"art": "kategorie", "text": "Tanken", "quelle": "laut Kategorie"}
    assert e(_b(name="Musterflix", _haupt="Freizeit", _unter="Serien & Filme", _vertrag_name="Musterflix"))["art"] == "vertrag"


def test_unklar_mit_grund():
    x = z.ermitteln(_b(name="Amazon", zweck="301-1234567-1234567 AMZN Mktp DE ABC", _haupt="Shopping", _unter="Online & Handel"))
    assert x["art"] == "unklar" and "301-1234567-1234567" in x["grund"]
    assert z.ermitteln(_b(name="Temu", zweck="Purchase at Temu.com", _haupt="Lifestyle", _unter="Shopping"))["art"] == "unklar"


def test_uebliche_kategorie_eines_ladens():
    b = [_b(str(i), "Mustermarkt", _haupt="Essen", _unter="Lebensmittel") for i in range(5)]
    b.append(_b("n", "Mustermarkt", _haupt="Sonstiges", _unter="Sonstige Ausgaben"))
    z.setzen(b)
    assert b[-1]["_zweck_fund"]["text"] == "Lebensmittel" and b[-1]["_zweck_fund"]["quelle"].startswith("wie sonst")


def test_im_ganzen_lauf_mit_filter_und_hinweis():
    unklar = roh("2026-05-20", -33.0, "Temu", "Purchase at Temu.com", "Lifestyle", "Shopping", konto=GIRO, bid="TX")
    erg, b = _lauf([*_roh(), unklar], None)
    assert bu.kurz(b["fg:TX"])["zweck_fund"]["art"] == "unklar"
    liste = bu.suchen(list(b.values()), {"zweck": "unklar"})
    assert "fg:TX" in [x["id"] for x in liste["buchungen"]]
    assert erg["pruefungen"]["zweck"]["unklar"] == liste["anzahl"]
    h = [h for h in erg["hinweise"] if h["art"] == "zweck_unklar"]
    assert any("fg:TX" in x["filter"]["ids"] for x in h)
    b["fg:TX"]["_belege"] = [{"titel": "Rechnung Musterregal", "art": "Rechnung"}]
    assert bu.kurz(b["fg:TX"])["zweck_fund"]["art"] == "beleg"


def test_kurzer_text_von_hand():
    def art(zweck, name="Erika Muster", umsatzart="Ueberweisung", **mehr):
        return z.ermitteln(_b(name=name, zweck=zweck, umsatzart=umsatzart, betrag=50.0, **mehr))["art"]
    assert art("fuer Musterding") == art("Musterding etc.") == art("für Musterding", umsatzart="") == "bank"
    assert art("bekannt") == art("Verschiedenes") == art("bekannt, MM") == art("Erika") == "unklar"
    assert art("Klarna Refund", name="Refund") == art("Kassenzeichen: 1234567890") == "unklar"
    assert art("Purchase at Musterhof", name="Musterhof", umsatzart="SEPA-Lastschrift") == "unklar"
    # Name und Kategorie gehen weiter vor
    assert art("Sapren Kind", name="Sparrate Kind") == "name"
    assert "sagt nicht" in z.ermitteln(_b(name="Erika Muster", zweck="bekannt", betrag=50.0))["grund"]
