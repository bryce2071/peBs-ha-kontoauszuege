"""Krypto-Käufe und ihre Gutschrift im Wallet (ab 1.48.0). Ohne Home Assistant testbar.

Führt Finanzguru ein Krypto-Konto (Wallet, z. B. „Bitcoin Wallet“ – ``kategorien.konto_typ`` „Krypto“), steht jeder Kauf
zweimal im Export: als Zahlung an die Börse (Girokonto, PayPal, Karte) und als Gutschrift im Wallet – meist am selben
Tag, im Wert des Kaufs (Gebühr und Kurs verschieben ihn etwas). Finanzguru ordnet die Gutschrift als
„Einnahmen/Kapitalerträge“ ein: Jeder Kauf zählte so zusätzlich als Einnahme, und die Vertragserkennung machte aus den
Gutschriften eigene Verträge („Unbekannt“, Kapitalerträge). Die Gutschrift ist aber nur die Gegenbuchung des Kaufs –
Geld wird zu Krypto im eigenen Wallet, eine Umbuchung. Gezählt wird der Kauf (Sparen/Krypto).

- Kauf: Ausgabe bei einem anderen Konto, die eine Krypto-Börse nennt (``finanzguru.KRYPTO``) oder als Sparen/Krypto
  eingeordnet ist, selbst keine Umbuchung – bei PayPal also die Zahlung im PayPal-Konto, nicht deren Abbuchung.
- Gutschrift im Wallet ``FENSTER`` Tage nach dem Kauf, Betrag im Verhältnis ``ANTEIL`` zum Kauf; eins zu eins, die
  engste zuerst (Betrag, dann Tage).
- Eine eigene Angabe „keine Umbuchung“ an der Gutschrift (Dienst ``buchung``, ``_umbuchung_eigen``) geht vor: dann
  bleibt sie unverbunden und zählt als Einnahme (z. B. eine Prämie, die zufällig zu einem Kauf passt).
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from typing import Any

from .finanzguru import KRYPTO
from .hilfen import datum_de, plus_tage, tage, text_norm
from .kategorien import konto_typ, suchtext

FENSTER = (-1, 5)  # Tage vom Kauf bis zur Gutschrift im Wallet
ANTEIL = (0.90, 1.05)  # Gutschrift im Verhältnis zum Kauf (Gebühr, Kurs am Tag der Gutschrift)
OHNE_MAX = 20  # so viele Gutschriften ohne Kauf (bzw. Käufe ohne Gutschrift) nennt die Übersicht einzeln


def ist_krypto_konto(konto: Any) -> bool:
    return konto_typ(str(konto or "")) == "Krypto"


def gegenbuchung(b: dict[str, Any]) -> bool:
    """Gutschrift im Wallet, die zu einem Kauf gehört – kein eigener Vertrag, keine Einnahme."""
    return (b.get("_krypto") or {}).get("rolle") == "gutschrift"


def _kauf(b: dict[str, Any]) -> bool:
    if (b.get("betrag") or 0) >= 0 or b.get("_umbuchung") or not b.get("_echt", True) or ist_krypto_konto(b["konto"]):
        return False
    return bool(KRYPTO.search(suchtext(b))) or text_norm(b.get("_unter")) == "krypto"


def _gutschrift(b: dict[str, Any]) -> bool:
    if (b.get("betrag") or 0) <= 0 or not b.get("_echt", True) or not ist_krypto_konto(b["konto"]):
        return False
    return not (b.get("_umbuchung_eigen") and not b.get("_umbuchung"))  # selbst „keine Umbuchung“ festgelegt


def _name(b: dict[str, Any]) -> str:
    return str(b.get("_name_eigen") or b.get("_paypal_fuer") or b.get("_name") or b.get("gegenpartei") or "Kauf")


def verbinden(buchungen: list[dict[str, Any]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Gutschriften im Wallet mit ihrem Kauf verbinden (in ``gesamt.vorbereiten`` nach den PayPal-Paaren): beide
    bekommen ``_krypto`` (rolle „gutschrift“ bzw. „kauf“, id, datum, konto, betrag, tage; an der Gutschrift auch der
    Name des Kaufs), die Gutschrift wird Umbuchung. Gibt die Paare (Gutschrift, Kauf) zurück – die Kategorie setzt
    ``gesamt.vorbereiten``."""
    for b in buchungen:
        b.pop("_krypto", None)
    gutschriften = [b for b in buchungen if _gutschrift(b)]
    if not gutschriften:
        return []
    kaeufe = sorted((b for b in buchungen if _kauf(b)), key=lambda b: b["datum"])
    tage_kauf = [b["datum"] for b in kaeufe]
    kanten = []
    for g in gutschriften:
        # Käufe von FENSTER[1] Tagen vor bis FENSTER[0] Tage nach der Gutschrift (Index nach Datum)
        von = bisect_left(tage_kauf, plus_tage(g["datum"], -FENSTER[1]))
        bis = bisect_right(tage_kauf, plus_tage(g["datum"], -FENSTER[0]))
        for k in kaeufe[von:bis]:
            anteil = g["betrag"] / -k["betrag"]
            if ANTEIL[0] <= anteil <= ANTEIL[1]:
                kanten.append((abs(1 - anteil), abs(tage(k["datum"], g["datum"])), k["uid"], g["uid"], k, g))
    kanten.sort(key=lambda x: x[:4])
    vergeben: set[str] = set()
    aus = []
    for _, _, ku, gu, k, g in kanten:
        if ku in vergeben or gu in vergeben:
            continue
        vergeben |= {ku, gu}
        abstand = tage(k["datum"], g["datum"])
        g["_krypto"] = {"rolle": "gutschrift", "id": ku, "datum": k["datum"], "konto": k["konto"], "name": _name(k),
                        "betrag": round(k["betrag"], 2), "tage": abstand}
        k["_krypto"] = {"rolle": "kauf", "id": gu, "datum": g["datum"], "konto": g["konto"],
                        "betrag": round(g["betrag"], 2), "tage": abstand}
        g["_umbuchung"] = True
        aus.append((g, k))
    return aus


def zweck(b: dict[str, Any]) -> dict[str, str] | None:
    """Wofür war die Gutschrift im Wallet (für ``zweck.ermitteln``)."""
    k = b.get("_krypto") or {}
    if k.get("rolle") != "gutschrift":
        return None
    return {"art": "umbuchung", "text": f"Gutschrift aus dem Kauf bei {k.get('name') or 'der Börse'} am "
                                        f"{datum_de(k.get('datum'))} ({k.get('konto') or '–'})",
            "quelle": "Kauf im Krypto-Konto"}


def _kurz(b: dict[str, Any]) -> dict[str, Any]:
    return {"id": b["uid"], "datum": b["datum"], "konto": b["konto"], "betrag": round(b["betrag"], 2),
            "name": _name(b)}


def uebersicht(buchungen: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Für den Tab „Prüfungen“: Krypto-Konten, verbundene Gutschriften (Anzahl, Summe, ids), Gutschriften ohne Kauf
    (zählen als Einnahme, z. B. Prämien) und Käufe ohne Gutschrift seit der ersten Buchung im Wallet. None ohne
    Krypto-Konto."""
    wallet = [b for b in buchungen if ist_krypto_konto(b.get("konto")) and b.get("_echt", True)]
    if not wallet:
        return None
    erste = min(b["datum"] for b in wallet)
    verbunden = [b for b in wallet if gegenbuchung(b)]
    ohne = sorted((b for b in wallet if b["betrag"] > 0 and not gegenbuchung(b)), key=lambda b: b["datum"],
                  reverse=True)
    kaeufe_ohne = sorted((b for b in buchungen if _kauf(b) and not b.get("_krypto")
                          and b["datum"] >= plus_tage(erste, -FENSTER[1])), key=lambda b: b["datum"], reverse=True)
    return {
        "konten": sorted({b["konto"] for b in wallet}),
        "erste": erste,
        "verbunden": len(verbunden),
        "summe": round(sum(b["betrag"] for b in verbunden), 2),
        "ids": [b["uid"] for b in verbunden],
        "ohne_kauf": [_kurz(b) for b in ohne[:OHNE_MAX]],
        "ohne_kauf_anzahl": len(ohne),
        "ohne_kauf_ids": [b["uid"] for b in ohne],
        "kaeufe_ohne": [_kurz(b) for b in kaeufe_ohne[:OHNE_MAX]],
        "kaeufe_ohne_anzahl": len(kaeufe_ohne),
        "kaeufe_ohne_ids": [b["uid"] for b in kaeufe_ohne],
    }
