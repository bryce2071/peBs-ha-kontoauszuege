"""Tankungen aus peBs Fahrtenbuch an ihrer Abbuchung (ab 1.61.0).

Der Kontoauszug nennt bei einer Tankung nur Tankstelle und Ort. Liter, Preis, km-Stand und der Tankbeleg stehen im
Fahrtenbuch (Dienst ``fahrtenbuch.liste`` → ``tankungen``); hier kommen sie an die Buchung. Zugeordnet wird wie im
Fahrtenbuch selbst (dort ``konto.py``): gleicher Betrag auf 5 Cent, höchstens 3 Tage daneben, jede Tankung höchstens
einmal, die engsten Paare zuerst. Nur Anzeige – Kategorien, Summen und Verträge ändern sich nicht, deshalb läuft das ohne
neue Auswertung. Ohne Home Assistant testbar.
"""

from __future__ import annotations

import re
from typing import Any

from .hilfen import tage, text_norm

BETRAG_TOLERANZ = 5  # Cent
TAGE_TOLERANZ = 3
MIN_BETRAG = 10.0  # darunter Kaffee, Luft oder Waschmarke – wie im Fahrtenbuch


def ist_tanken(b: dict[str, Any]) -> bool:
    """Buchung in einer Kategorie fürs Tanken (Finanzguru: „Mobilitaet/Tanken“)."""
    return bool(re.search(r"\btank|kraftstoff|benzin|diesel", text_norm(f"{b.get('_haupt') or ''} {b.get('_unter') or ''}")))


def _kommt_infrage(b: dict[str, Any]) -> bool:
    return (b["betrag"] <= -MIN_BETRAG and not b.get("_umbuchung") and not b.get("_bon_teil") and ist_tanken(b))


def zuordnen(buchungen: list[dict[str, Any]], tankungen: list[Any]) -> dict[str, dict[str, Any]]:
    """uid → Tankung."""
    kandidaten = []
    for b in buchungen:
        if not _kommt_infrage(b):
            continue
        cent = round(-b["betrag"] * 100)
        for i, t in enumerate(tankungen or []):
            if not isinstance(t, dict) or not t.get("datum") or not isinstance(t.get("eur"), (int, float)):
                continue
            unterschied = abs(round(t["eur"] * 100) - cent)
            if unterschied > BETRAG_TOLERANZ:
                continue
            abstand = abs(tage(str(t["datum"])[:10], b["datum"]))
            if abstand <= TAGE_TOLERANZ:
                kandidaten.append((abstand, unterschied, b["uid"], i))
    aus: dict[str, dict[str, Any]] = {}
    vergeben: set[int] = set()
    for _abstand, _unterschied, uid, i in sorted(kandidaten):
        if uid in aus or i in vergeben:
            continue
        aus[uid] = tankungen[i]
        vergeben.add(i)
    return aus


def kurz(t: dict[str, Any]) -> dict[str, Any]:
    """Was an der Buchung steht. ``beleg``: Kennung des Tankbelegs im Fahrtenbuch, „“ = ohne Beleg eingetragen."""
    return {"id": str(t.get("id") or ""), "datum": str(t.get("datum") or "")[:10], "liter": t.get("liter"),
            "preis_l": t.get("preis_l"), "km": t.get("km_stand"), "voll": bool(t.get("voll")),
            "beleg": str(t.get("beleg") or ""), "geschaetzt": bool(t.get("geschaetzt"))}


def anwenden(buchungen: list[dict[str, Any]], tankungen: list[Any] | None, offen: list[str] | None) -> bool:
    """``_tankung`` und ``_tank_offen`` (im Fahrtenbuch noch zu entscheiden) setzen. Rückgabe: hat sich etwas geändert?
    None statt einer Liste: Das Fahrtenbuch hat nicht geantwortet – dann bleibt, was dasteht."""
    geaendert = False
    if tankungen is not None:
        zuordnung = zuordnen(buchungen, tankungen)
        for b in buchungen:
            neu = kurz(zuordnung[b["uid"]]) if b["uid"] in zuordnung else None
            if b.get("_tankung") != neu:
                geaendert = True
                if neu:
                    b["_tankung"] = neu
                else:
                    b.pop("_tankung", None)
                b.pop("_such", None)  # der Zweck nennt die Tankung – die Suche findet ihn
    if offen is not None:
        menge = set(offen)
        for b in buchungen:
            neu_offen = b["uid"] in menge
            if bool(b.get("_tank_offen")) != neu_offen:
                geaendert = True
                b["_tank_offen"] = neu_offen
    return geaendert


def text(t: dict[str, Any]) -> str:
    """„Tanken: 37,47 l zu 1,749 €/l“"""
    teile = []
    if isinstance(t.get("liter"), (int, float)):
        teile.append(f"{t['liter']:.2f} l".replace(".", ","))
    if isinstance(t.get("preis_l"), (int, float)):
        teile.append(f"zu {t['preis_l']:.3f} €/l".replace(".", ","))
    return "Tanken" + (f": {' '.join(teile)}" if teile else "")
