"""Lücken im Export und „Regelmäßig oder Einzelfall?“ (ab 1.62.0) – erfundene Daten."""

import beispiel

from custom_components.pebs_kontoauszuege import assistent as assi
from custom_components.pebs_kontoauszuege import buchungen as bu
from custom_components.pebs_kontoauszuege import gesamt, pruefungen

GIRO = beispiel.GIRO


def _k(datum, betrag, stand, konto=GIRO):
    return {**beispiel._b(datum, betrag, "Muster", konto=konto), "kontostand": stand}


def test_luecke_mit_richtigem_betrag_und_kontostand():
    """Die Buchungen nach der Lücke stehen nicht in der Reihenfolge, in der sie gebucht wurden – trotzdem stimmen der
    fehlende Betrag und der Kontostand am Ende (bis 1.61 galt der Stand der zuletzt gelesenen Zeile)."""
    liste = [_k("2026-11-02", -10.0, 990.0),
             # fehlt: −3,50 → 986,50; danach −100, −20, −5
             _k("2026-11-05", -5.0, 861.5), _k("2026-11-05", -20.0, 866.5), _k("2026-11-05", -100.0, 886.5)]
    for folge in (liste, [liste[0], *liste[:0:-1]], [liste[0], liste[2], liste[3], liste[1]]):
        s = bu.salden(folge)[GIRO]
        assert s["letzter"] == ("2026-11-05", 861.5)
        assert s["luecken"] == [{"konto": GIRO, "nach": "2026-11-02", "bis": "2026-11-05", "differenz": -3.5,
                                 "vorher": 990.0, "weiter": 986.5}]


def test_erster_tag_mit_hin_und_zurueck_ist_keine_luecke():
    """+3 € und −3 € am ersten Tag: Beide Endstände gehen auf, erst der nächste Tag sagt, welcher stimmt."""
    for erster in ([_k("2026-11-02", 3.0, 103.0), _k("2026-11-02", -3.0, 100.0)],
                   [_k("2026-11-02", -3.0, 100.0), _k("2026-11-02", 3.0, 103.0)]):
        s = bu.salden([*erster, _k("2026-11-03", 50.0, 150.0)])[GIRO]
        assert s["luecken"] == [] and s["tage"] == {"2026-11-02": 100.0, "2026-11-03": 150.0}


def test_luecke_auch_innerhalb_des_tages():
    s = bu.salden([_k("2026-11-02", -10.0, 90.0), _k("2026-11-03", -5.0, 80.0), _k("2026-11-03", -5.0, 70.0),
                   _k("2026-11-04", -1.0, 69.0)])[GIRO]
    assert [lu["differenz"] for lu in s["luecken"]] == [-10.0] and s["letzter"][1] == 69.0


def test_krypto_konten_haben_keine_luecken():
    wallet = "Bitcoin Wallet"
    s = bu.salden([_k("2026-10-21", 99.9, 500.0, wallet), _k("2026-11-21", 100.1, 600.3, wallet)])[wallet]
    assert s["luecken"] == [] and s["ungeprueft"] and s["letzter"][1] == 600.3


def _einordnen(bis, export):
    salden = {GIRO: {"luecken": [{"konto": GIRO, "nach": "2026-01-01", "bis": bis, "differenz": -3.5, "vorher": 10.0,
                                  "weiter": 6.5}]}}
    return pruefungen.luecken_einordnen(salden, export, export)


def test_frische_luecke_wartet_auf_den_naechsten_export():
    for bis, export, lage in (("2026-12-04", "2026-12-02", "wartet"), ("2026-12-01", "2026-12-08", "wartet"),
                              ("2026-11-20", "2026-12-02", "offen"), ("2024-01-10", "2026-12-02", "alt")):
        liste = _einordnen(bis, export)
        assert liste[0]["lage"] == lage
        hinweise = pruefungen.luecken(liste)
        assert bool(hinweise) is (lage == "offen")
        if hinweise:
            h = hinweise[0]
            assert h["id"] == liste[0]["hinweis"] and "3,50 € Abbuchung" in h["titel"]
            assert "10,00 €" in h["text"] and "6,50 €" in h["text"]


def _v(**x):
    return {"id": "v1", "name": "Musterkauf", "status": "aktiv", "quelle": "peBs", "sicherheit": "niedrig", "anzahl": 2,
            "richtung": "ausgabe", "zyklus": "jährlich", "betrag": 111.0, "jahresbetrag": 111.0, "letzte": "2026-09-04",
            "mit_nummer": False, "variabel": False, "verlauf": [["2025-10-02", 101.0], ["2026-09-04", 111.0]], **x}


def test_regelmaessig_oder_einzelfall():
    h = pruefungen.vertrag_fraglich([_v()])[0]
    assert h["vertrag"] == "v1" and h["titel"].startswith("Regelmäßig oder Einzelfall? Musterkauf")
    # nichts zu fragen: gleicher Betrag, Nummer im Verwendungszweck, sicher erkannt, selbst bearbeitet, beendet
    gleich = [["2025-09-04", 111.0], ["2026-09-04", 111.0]]
    for x in ({"verlauf": gleich}, {"mit_nummer": True}, {"sicherheit": "mittel"}, {"angepasst": True},
              {"status": "beendet"}, {"ignoriert": True}, {"umbuchung": True}):
        assert pruefungen.vertrag_fraglich([_v(**x)]) == []
    # nur Finanzguru: erst bei stark schwankenden Beträgen
    steuer = {"quelle": "finanzguru", "sicherheit": "hoch", "richtung": "einnahme"}
    assert pruefungen.vertrag_fraglich([_v(**steuer)]) == []
    h = pruefungen.vertrag_fraglich([_v(**steuer, verlauf=[["2025-10-02", 500.0], ["2026-09-04", 1500.0]])])[0]
    assert "festen Einnahmen" in h["text"]
    # regelmäßige Buchung (ab 1.68.0): schwankt von Natur aus, keine Frage
    assert pruefungen.vertrag_fraglich([_v(regelbuchung=True)]) == []


def test_frage_im_berater_mit_drei_antworten():
    h = {**pruefungen.vertrag_fraglich([_v()])[0], "offen": True}
    e = assi.gruppen([h], "2026-12-07")[0]["eintraege"][0]
    assert [a["key"] for a in e["aktionen"]] == ["erledigt", "regelbuchung", "kein_vertrag", "anders"]
    assert assi.abfrage(h) == {"vertrag": "v1"}  # die Zahlungen stehen in der Frage


def test_abgleich_nennt_den_grund():
    bestand: dict = {}
    bu.zusammenfuehren(bestand, beispiel.haushalt(), beispiel.STAND)
    erg = gesamt.berechnen(bestand, {"heute": "2026-12-07", "stand": beispiel.STAND, "puffer": 300})
    ab = erg["pruefungen"]["abgleich"]
    assert ab["nur_pebs"] and all(x["grund"] for x in ab["nur_pebs"] + ab["nur_finanzguru"])
    kfz = next(x for x in ab["nur_finanzguru"] if "Kfz" in x["name"])
    assert "erst eine Zahlung" in kfz["grund"] and "frage" not in kfz
    lu = erg["pruefungen"]["luecken"]
    assert len(lu) == 1 and lu[0]["lage"] == "offen"
    assert next(h for h in erg["hinweise"] if h["art"] == "luecke")["id"] == lu[0]["hinweis"]
    assert erg["pruefungen"]["luecken_ungeprueft"] == []
