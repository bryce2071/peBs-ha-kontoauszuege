"""Kassenzettel aus peBs Einkäufe: Bon ↔ Buchung zuordnen und die Buchung nach den Kategorien der Artikel aufteilen.

Die Bons kommen vom Dienst ``pebs_einkaeufe.bons``: je Bon Laden (mit Wörtern, an denen man ihn im Kontoauszug
erkennt), Tag, Summe, per Karte bezahlter Betrag und die Aufteilung auf Kategorien („Haupt/Unter“, „“ = Kategorie der
Buchung bleibt). Zugeordnet wird eine Kartenzahlung mit genau diesem Betrag 0–7 Tage nach dem Einkauf (am liebsten mit
dem Laden im Text, sonst nur, wenn sie eindeutig ist und höchstens 4 Tage später kam) – je Bon eine Buchung.
Ab 1.61.0 dazu: Bons ohne Angabe zur Zahlung (etwa mit PayPal bezahlt) über die Summe und den Laden, und im Restaurant
Zahlungen mit Trinkgeld (Laden im Text, bis ``TRINKGELD_MAX`` mehr als auf dem Bon). ``beleg_fehlt`` sagt, zu welchen
Zahlungen im Laden noch kein Kassenzettel da ist.

Aufteilen: Die Buchung selbst bleibt in der Liste (Sicht der Bank, mit dem Bon), für die Auswertung zählen stattdessen
ihre Teile – wie bei einer in Finanzguru aufgeteilten Buchung. Die Teile sind Kopien mit eigener Kategorie und
centgenauem Betrag (zusammen genau der Betrag der Buchung), ``split`` „Teilbuchung“ und ``_bon_teil``; die Buchung
bekommt ``_analyse = False`` und ``_bon_aufgeteilt``. Eine eigene Kategorie an der Buchung geht vor – dann wird nicht
aufgeteilt. Ohne Home Assistant testbar.
"""

from __future__ import annotations

import re
from typing import Any

from .hilfen import plus_tage, r2, tage, text_norm
from .kategorien import konto_typ

FENSTER = (-1, 7)  # Tage vom Einkauf bis zur Buchung
FENSTER_OHNE_NAMEN = 4  # ohne den Laden im Text nur, wenn die Buchung eindeutig und so früh kam
TRINKGELD_MAX = 0.25  # höchstens so viel mehr als auf dem Bon (Anteil), nur in Restaurants
FEHLT_TAGE = 60  # so lange trägt eine Zahlung ohne Kassenzettel die Marke; ältere zeigen es nur aufgeklappt
TEIL_TRENNER = ":t"  # Kennung eines Teils: <Kennung der Buchung>:t<Nummer>


def _text(b: dict[str, Any]) -> str:
    return " " + re.sub(r"[^a-z0-9 ]+", " ", text_norm(f"{b.get('gegenpartei') or ''} {b.get('zweck') or ''}")) + " "


def _laden_passt(b: dict[str, Any], woerter: list[str]) -> bool:
    text = _text(b)
    for w in woerter:
        w = re.sub(r"[^a-z0-9 ]+", " ", text_norm(w)).strip()
        if w and (f" {w} " in text or (len(w) >= 5 and w in text.replace(" ", ""))):
            return True
    return False


def zuordnen(buchungen: list[dict[str, Any]], bons: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """uid → Bon (mit ``grund`` laden|eindeutig|trinkgeld und ``tage``). Je Bon höchstens eine Buchung und umgekehrt."""
    nach_cent: dict[int, list[dict[str, Any]]] = {}
    for b in buchungen:
        if b.get("betrag") is None or b["betrag"] >= 0 or b.get("_umbuchung") or b.get("split") or b.get("_bon_teil"):
            continue
        nach_cent.setdefault(round(-b["betrag"] * 100), []).append(b)
    kandidaten: list[tuple[tuple[int, int, int], str, dict[str, Any], str, int]] = []
    for bon in bons:
        karte = _kartenbetrag(bon)
        if karte is None or not bon.get("datum"):
            continue
        nur_laden = not bon.get("karte")  # Zahlung auf dem Bon nicht genannt: nur mit dem Laden im Text
        liste = []
        for b in nach_cent.get(round(karte * 100), []):
            t = tage(bon["datum"], b["datum"])
            if FENSTER[0] <= t <= FENSTER[1]:
                liste.append((b, t, _laden_passt(b, bon.get("woerter") or [])))
        mit_laden = [x for x in liste if x[2]]
        for b, t, laden in mit_laden or liste:
            if not laden and (nur_laden or len(liste) > 1 or t > FENSTER_OHNE_NAMEN or t < 0):
                continue
            kandidaten.append(((0 if laden else 1, abs(t), 0), b["uid"], bon, "laden" if laden else "eindeutig", t))
    kandidaten.sort(key=lambda k: (k[0], k[2]["datum"], k[2]["id"]))
    aus: dict[str, dict[str, Any]] = {}
    vergeben: set[str] = set()
    for _rang, uid, bon, grund, t in kandidaten:
        if uid in aus or bon["id"] in vergeben:
            continue
        aus[uid] = {**bon, "grund": grund, "tage": t}
        vergeben.add(bon["id"])
    _mit_trinkgeld(buchungen, [x for x in bons if x["id"] not in vergeben], aus)
    return aus


def _kartenbetrag(bon: dict[str, Any]) -> float | None:
    """Was vom Konto abgehen muss: der Kartenbetrag – nennt der Bon keine Zahlung (weder Karte noch bar noch
    Gutschein, z. B. mit PayPal bezahlt), die ganze Summe."""
    karte = bon.get("karte")
    if isinstance(karte, (int, float)) and karte > 0:
        return float(karte)
    summe = bon.get("summe")
    if not karte and not bon.get("bar") and not bon.get("gutschein") and isinstance(summe, (int, float)) and summe > 0:
        return float(summe)
    return None


def _mit_trinkgeld(buchungen: list[dict[str, Any]], bons: list[dict[str, Any]], aus: dict[str, dict[str, Any]]) -> None:
    """Restaurant: Auf dem Konto steht der Bon samt Trinkgeld. Nur mit dem Laden im Text, in einer Restaurant-Kategorie
    und wenn genau eine Zahlung passt."""
    for bon in bons:
        karte = _kartenbetrag(bon)
        if karte is None or not bon.get("datum"):
            continue
        passend = []
        for b in buchungen:
            if b["betrag"] >= 0 or b["uid"] in aus or b.get("_umbuchung") or b.get("split") or b.get("_bon_teil"):
                continue
            if not karte < -b["betrag"] <= karte * (1 + TRINKGELD_MAX) + 0.005:
                continue
            t = tage(bon["datum"], b["datum"])
            if FENSTER[0] <= t <= FENSTER[1] and _RESTAURANT.search(text_norm(b.get("_unter"))) and \
                    _laden_passt(b, bon.get("woerter") or []):
                passend.append((b, t))
        if len(passend) == 1:
            b, t = passend[0]
            aus[b["uid"]] = {**bon, "grund": "trinkgeld", "tage": t, "trinkgeld": r2(-b["betrag"] - karte)}


_RESTAURANT = re.compile(r"restaurant|mittag|imbiss|cafe|gastro|essen gehen|lieferdienst|\bbar\b|kneipe")
# Kategorien, in denen man im Laden bezahlt und einen Bon bekommt (Kreditkarte nennt keine Kartenzahlung, Lastschrift
# beim Einkauf: Lidl Pay, Zahlung mit Unterschrift an der Tankstelle)
_LADEN = re.compile(r"lebensmittel|supermarkt|essen|trinken|\btank|drogerie|restaurant|baumarkt|apotheke|buecher|bekleidung|ausflug|parks")
_LADEN_LASTSCHRIFT = re.compile(r"lebensmittel|supermarkt|\btank")


def beleg_erwartet(b: dict[str, Any]) -> bool:
    """Zahlung im Laden, zu der es einen Kassenzettel gibt – nicht bei Umbuchung, Vertrag, PayPal, Online-Händlern,
    Bargeld und Gebühren."""
    if b["betrag"] >= 0 or b.get("_umbuchung") or b.get("split") or b.get("_bon_teil") or b.get("_vertrag") \
            or b.get("_shop") or b.get("_google_kandidat") or b.get("_bargeld") or b.get("_gebuehr") or b.get("_empfaenger") \
            or b.get("_sammelmandat") or b.get("_sparen") or b.get("_krypto"):
        return False
    typ = konto_typ(str(b.get("konto") or ""))
    if typ not in ("Girokonto", "Kreditkarte"):
        return False
    art = text_norm(b.get("umsatzart"))
    kategorie = text_norm(f"{b.get('_haupt') or ''} {b.get('_unter') or ''}")
    if "kartenzahlung" in art:
        return True
    if re.search(r"purchase at|einkauf bei|online", text_norm(b.get("zweck"))):
        return False
    if "lastschrift" in art:
        return bool(_LADEN_LASTSCHRIFT.search(kategorie))
    return typ == "Kreditkarte" and bool(_LADEN.search(kategorie))


def erwartet_setzen(buchungen: list[dict[str, Any]], stand: str) -> None:
    """``_beleg_soll``: „neu“ (Zahlung im Laden, höchstens ``FEHLT_TAGE`` Tage alt) oder „alt“ – nach den Verträgen, damit
    Abos nicht dabei sind."""
    for b in buchungen:
        if beleg_erwartet(b):
            b["_beleg_soll"] = "neu" if tage(b["datum"], stand) <= FEHLT_TAGE else "alt"


_BELEGE = ("_einkauf", "_belege", "_bestellung", "_google", "_haendler_beleg", "_paypal_beleg", "_tankung")


def beleg_fehlt(b: dict[str, Any]) -> str:
    """„“ = Beleg da, keiner zu erwarten oder „gibt es nicht“ gesagt; sonst „neu“ bzw. „alt“ (``erwartet_setzen``).
    Gilt live: Belege und Tankungen kommen auch ohne neue Auswertung dazu."""
    if not b.get("_beleg_soll") or b.get("_ohne_beleg") or any(b.get(k) for k in _BELEGE):
        return ""
    return b["_beleg_soll"]


def teile_berechnen(betrag: float, aufteilung: list[dict[str, Any]], summe: float | None,
                    kategorie_buchung: str) -> list[dict[str, Any]]:
    """Betrag der Buchung (negativ) nach der Aufteilung des Bons verteilen – centgenau, gleiche Kategorien
    zusammengefasst; „“ = Kategorie der Buchung. Rückgabe [{kategorie, betrag}] (Beträge mit dem Vorzeichen der
    Buchung), leer, wenn nichts aufzuteilen ist."""
    teile: dict[str, float] = {}
    for x in aufteilung or []:
        k = str(x.get("kategorie") or "") or kategorie_buchung
        if not isinstance(x.get("betrag"), (int, float)):
            continue
        teile[k] = teile.get(k, 0.0) + float(x["betrag"])
    gesamt = sum(teile.values())
    if not teile or gesamt <= 0:
        return []
    if len(teile) == 1 and next(iter(teile)) == kategorie_buchung:
        return []
    cent = round(abs(betrag) * 100)
    roh = {k: cent * v / gesamt for k, v in teile.items()}
    ganz = {k: int(v) if v >= 0 else -int(-v) for k, v in roh.items()}
    rest = cent - sum(ganz.values())
    # Rest-Cents an die Teile mit dem größten Nachkommaanteil
    for k in sorted(roh, key=lambda x: roh[x] - ganz[x], reverse=True)[:max(0, rest)]:
        ganz[k] += 1
    vorzeichen = -1 if betrag < 0 else 1
    return [{"kategorie": k, "betrag": round(vorzeichen * c / 100, 2)}
            for k, c in sorted(ganz.items(), key=lambda x: -x[1]) if c]


def ist_teil(uid: str) -> bool:
    return TEIL_TRENNER in str(uid or "")


def bon_kurz(bon: dict[str, Any]) -> dict[str, Any]:
    """Was an der Buchung zum Bon steht (Karte, Suche, andere Integrationen)."""
    return {k: bon.get(k) for k in ("id", "haendler", "datum", "uhrzeit", "summe", "karte", "bar", "gutschein",
                                     "anzahl", "artikel", "mehr", "dok", "paperless_id", "stimmt", "grund", "tage", "trinkgeld")
            if bon.get(k) is not None}


def zuordnung_fuer_einkaeufe(buchungen: list[dict[str, Any]], zuordnung: dict[str, dict[str, Any]]
                             ) -> dict[str, dict[str, Any]]:
    """Für peBs Einkäufe: Bon → Buchung (Kennung, Tag, Konto, Betrag, Name)."""
    nach_uid = {b["uid"]: b for b in buchungen}
    aus = {}
    for uid, bon in zuordnung.items():
        b = nach_uid.get(uid)
        if b is None:
            continue
        aus[bon["id"]] = {"uid": uid, "datum": b["datum"], "konto": b.get("konto") or "", "betrag": b["betrag"],
                          "name": b.get("_name_eigen") or b.get("_name") or b.get("gegenpartei") or "",
                          "grund": bon.get("grund") or "", "aufgeteilt": bool(b.get("_bon_aufgeteilt"))}
    return aus


def uebersicht(buchungen: list[dict[str, Any]], bons: list[dict[str, Any]], zuordnung: dict[str, dict[str, Any]],
               stand: str) -> dict[str, Any]:
    """Für die Karte: wie viele Bons es gibt, wie viele einer Buchung zugeordnet sind, welche Kartenzahlungen keine
    Buchung haben (älter als 7 Tage) und was bar bezahlt wurde (Bargeld-Abhebungen aufgeschlüsselt, 12 Monate)."""
    zugeordnet = {bon["id"] for bon in zuordnung.values()}
    seit = plus_tage(stand, -365)
    bar: dict[str, float] = {}
    bar_bons = 0
    ohne = []
    for bon in bons:
        if bon.get("datum", "") >= seit and (bon.get("bar") or 0) > 0:
            bar_bons += 1
            anteil = (bon["bar"] / bon["summe"]) if bon.get("summe") else 0
            for x in bon.get("aufteilung") or []:
                k = str(x.get("kategorie") or "") or "Sonstiges/nicht zugeordnet"
                bar[k] = bar.get(k, 0.0) + float(x.get("betrag") or 0) * anteil
        if (bon.get("karte") or 0) > 0 and bon["id"] not in zugeordnet and bon.get("datum") and \
                tage(bon["datum"], stand) > FENSTER[1]:
            ohne.append({"id": bon["id"], "haendler": bon.get("haendler"), "datum": bon["datum"],
                         "karte": bon.get("karte")})
    aufgeteilt = sum(1 for b in buchungen if b.get("_bon_aufgeteilt"))
    fehlt = [b for b in buchungen if beleg_fehlt(b) == "neu"]
    return {
        "bons": len(bons), "zugeordnet": len(zugeordnet), "aufgeteilt": aufgeteilt,
        # ab 1.61.0: Zahlungen im Laden ohne Kassenzettel (für peBs Einkäufe und die Karte)
        "fehlt_anzahl": len(fehlt), "fehlt_summe": r2(-sum(b["betrag"] for b in fehlt)), "fehlt_tage": FEHLT_TAGE,
        "ohne_buchung": sorted(ohne, key=lambda x: x["datum"], reverse=True)[:20], "ohne_anzahl": len(ohne),
        "bar_bons": bar_bons, "bar": sorted(([k, r2(v)] for k, v in bar.items() if abs(v) >= 0.005),
                                            key=lambda x: -x[1]),
        "bar_summe": r2(sum(bar.values())),
    }
