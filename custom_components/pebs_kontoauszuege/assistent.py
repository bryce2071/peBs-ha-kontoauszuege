"""Hinweise für „Zu entscheiden“ im peBs Assistenten (ab 1.55.0).

Wunsch des Nutzers vom 31.12.2026/1.1.2027: Fragen und Entscheidungen stehen nur noch im Persönlichen Berater (peBs
Assistent). Diese Integration liefert ihre Hinweise (Übersicht „Wichtig“ und Tab „Prüfungen“ – dieselbe Liste) über
``assistent_offen`` und nimmt die Antwort über ``assistent_entscheiden`` an; in der eigenen Karte bleibt je Hinweis
eine Zeile mit Sprung direkt zum Eintrag. „Beendet“ an einer ausgebliebenen Zahlung ist dort eine Antwort am Hinweis
zum selben Vertrag – jedes Thema steht nur einmal da. „Doch als Umbuchung“/„Doch mitzählen“ bleibt an der Buchung
(Korrektur, keine Frage).

Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``). Vorlage: peBs Strom & Wasser 2.3.0.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import hinweise as hs

GRUPPE_HINWEISE = "hinweise"
FORM_ZUSTAND = ("zu_pruefen", "zu_klaeren", "wartet", "spaeter", "falsch", "abgelehnt", "ignoriert")
SCHWERE_NAME = {"hoch": "Wichtig", "mittel": "Prüfen"}
# Hinweisarten, bei denen „Vertrag ist beendet“ die Antwort sein kann (wie BEENDEN_HINWEISE in der Karte)
BEENDEN = {"ausgeblieben": "Vertrag ist beendet", "weg": "Vertrag ist beendet", "wieder_gebucht": "Trotzdem beendet"}

# „Ist das ein Vertrag?“ (ab 1.62.0): Ja bzw. Nein statt „Erledigt“/„Nichts zu tun“
FRAGLICH = "vertrag_fraglich"
AKTION_VERTRAG_JA = {"key": "erledigt", "name": "Ja, ist ein Vertrag", "icon": "mdi:check", "haupt": True}
AKTION_VERTRAG_NEIN = {"key": "kein_vertrag", "name": "Kein Vertrag", "icon": "mdi:file-document-remove-outline",
                       "haupt": True}

AKTION_ERLEDIGT = {"key": "erledigt", "name": "Erledigt", "icon": "mdi:check", "haupt": True}
AKTION_NICHTS = {"key": "hat_sich_erledigt", "name": "Nichts zu tun", "icon": "mdi:check-circle-outline"}
AKTION_ANDERS = {"key": "anders", "name": "Anders beantworten …", "icon": "mdi:dots-horizontal", "formular": True}
AKTION_OFFEN = {"key": "offen", "name": "Wieder öffnen", "icon": "mdi:restore"}


def _datum(iso: Any) -> str:
    t = str(iso or "")[:10].split("-")
    return f"{t[2]}.{t[1]}.{t[0]}" if len(t) == 3 else str(iso or "")


# ---------------------------------------------------------------- Belege zu jeder Frage (ab 1.60.0)

MAX_ZEILEN = 12


def _eur(x: Any) -> str:
    return f"{float(x):,.2f} €".replace(",", "#").replace(".", ",").replace("#", ".")


def abfrage(h: dict[str, Any]) -> dict[str, Any] | None:
    """Welche Buchungen gehören zum Hinweis? Dieselbe Auswahl wie in der Karte („filter“), bei Verträgen deren letzte
    Zahlungen. None = der Hinweis beruht auf keiner Buchung (z. B. „Export ist alt“)."""
    if isinstance(h.get("filter"), dict):
        f = dict(h["filter"])
        if h.get("art") == "minus":  # was das Konto ins Minus zog: die größten Beträge zuerst
            f.update(sortierung="betrag_ab", richtung="aus")
        return f
    if h.get("vertrag"):
        return {"vertrag": h["vertrag"]}
    if h.get("buchungen"):
        return {"ids": list(h["buchungen"])}
    return None


def buchung_zeile(b: dict[str, Any]) -> dict[str, Any]:
    """Eine Buchung mit allem, was bekannt ist; hängt eine Rechnung daran, ist sie gleich zu öffnen."""
    name = b.get("name_eigen") or b.get("paypal_fuer") or b.get("empfaenger") or b.get("gegenpartei") or "Buchung"
    fund = b.get("zweck_fund") or {}
    best = b.get("bestellung") or {}
    kat = "/".join(x for x in (b.get("kategorie"), b.get("unterkategorie")) if x)
    angaben = [["Empfänger laut Bank", b.get("gegenpartei") if b.get("gegenpartei") != name else ""],
               ["Konto", b.get("konto")], ["Art", b.get("umsatzart")], ["Kategorie", kat], ["Vertrag", b.get("vertrag_name")],
               ["Wofür", fund.get("text")], ["Bestellung", best.get("titel") or best.get("artikel")],
               ["Notiz", b.get("notiz")],
               ["Kontostand danach", _eur(b["kontostand"]) if isinstance(b.get("kontostand"), (int, float)) else ""]]
    z: dict[str, Any] = {"id": str(b["id"]), "datum": str(b.get("datum") or "")[:10], "titel": str(name),
                         "text": str(b.get("zweck") or ""), "betrag": b.get("betrag"),
                         "angaben": [[n, str(w)[:200]] for n, w in angaben if w]}
    for bel in b.get("belege") or []:
        if str(bel.get("quelle") or "") == "pebs_assistent" and bel.get("id"):
            z["dokument"] = str(bel["id"])
            break
    return z


def belege(h: dict[str, Any], erg: dict[str, Any] | None) -> dict[str, Any]:
    """`details` und `bezuege` aus dem Ergebnis von ``buchungen.suchen``."""
    zeilen = [buchung_zeile(b) for b in (erg or {}).get("buchungen") or []]
    if not zeilen:
        return {}
    n = int((erg or {}).get("anzahl") or len(zeilen))
    titel = f"{len(zeilen)} von {n} Buchungen" if n > len(zeilen) else "1 Buchung" if n == 1 else f"{n} Buchungen"
    if h.get("art") == "minus":
        titel += " – die größten in den 30 Tagen vor dem tiefsten Stand"
    elif h.get("vertrag"):
        titel += " dieses Vertrags, neueste zuerst"
    return {"details": zeilen, "details_titel": titel, "bezuege": [f"buchung:{z['id']}" for z in zeilen]}


def zweck_felder(erg: dict[str, Any] | None) -> list[dict[str, Any]]:
    """„Zweck unklar“: je Buchung ein Feld, damit die Antwort gleich hier eingetragen wird."""
    return [{"key": f"zweck:{b['id']}", "typ": "text", "wert": str(b.get("notiz") or ""),
             "name": f"{_datum(b.get('datum'))} · {b.get('gegenpartei') or 'Buchung'} · {_eur(b.get('betrag') or 0)}",
             "hinweis": str(b.get("zweck") or "")[:160]} for b in (erg or {}).get("buchungen") or []]


def _felder(st: str, spaeter: str, notiz: str) -> list[dict[str, Any]]:
    return [
        {"key": "zustand", "name": "Zustand", "typ": "auswahl", "pflicht": True,
         "wert": st if st in FORM_ZUSTAND else "zu_pruefen",
         "optionen": [{"wert": z, "name": hs.STATUS_TEXT.get(z, z)} for z in FORM_ZUSTAND]},
        {"key": "wieder_am", "name": "Später: wieder zeigen am", "typ": "datum", "wert": spaeter,
         "hinweis": "Nur bei „später“. Leer lassen = in 30 Tagen."},
        {"key": "notiz", "name": "Notiz", "typ": "text", "wert": notiz},
        {"key": "eigene_antwort", "name": "Eigene Antwort (statt Zustand)", "typ": "text", "wert": "",
         "hinweis": "Freier Text, z. B. „ist längst bezahlt“. Er wird gedeutet (erledigt, stimmt nicht …); "
                    "gelingt das nicht, steht der Hinweis auf „zu klären“."},
    ]


def hinweis_eintrag(h: dict[str, Any], heute: str) -> tuple[dict[str, Any], bool]:
    """Ein Hinweis als Eintrag für „Zu entscheiden“ – (eintrag, offen). Zurückgestellte („später“) und abgeschlossene
    gelten als nicht offen und stehen unter „verworfen“ mit „Wieder öffnen“."""
    a = h.get("antwort") or {}
    st = str(a.get("status") or "offen")
    unter = [SCHWERE_NAME.get(h.get("schwere"), "Hinweis"), str(h.get("bereich") or "")]
    if h.get("frist"):
        unter.append(f"Frist {_datum(h['frist'])}")
    if st != "offen":
        unter.append(hs.STATUS_TEXT.get(st, st) + (f" bis {_datum(a.get('spaeter'))}" if st == "spaeter" else ""))
    text = [str(h.get("text") or "").strip()]
    if a.get("notiz"):
        text.append(f"Notiz: {a['notiz']}")
    offen = bool(h.get("offen", True))
    e: dict[str, Any] = {
        "id": str(h["id"]), "datum": str(h.get("datum") or heute)[:10], "titel": str(h.get("titel") or ""),
        "unter": " · ".join(x for x in unter if x), "hinweis": "\n".join(x for x in text if x),
    }
    if isinstance(h.get("betrag"), (int, float)) and h["betrag"]:
        e["betrag"] = h["betrag"]
    if offen:
        e["aktionen"] = ([dict(AKTION_VERTRAG_NEIN), dict(AKTION_VERTRAG_JA)] if h.get("art") == FRAGLICH and h.get("vertrag")
                         else [dict(AKTION_ERLEDIGT), dict(AKTION_NICHTS)])
        if h.get("vertrag") and h.get("art") in BEENDEN:
            e["aktionen"].append({"key": "beendet", "name": BEENDEN[h["art"]], "icon": "mdi:file-document-remove-outline",
                                  "frage": "Keine Zahlung mehr erwarten? Der Vertrag fällt aus „Nächste Zahlungen“, "
                                           "Prognose und Fixkosten. Rückgängig im Tab „Verträge“ unter „Beendet“."})
        e["aktionen"].append(dict(AKTION_ANDERS))
        e["felder"] = _felder(st, str(a.get("spaeter") or ""), str(a.get("notiz") or ""))
    else:
        e["aktionen"] = [dict(AKTION_OFFEN)]
    return e, offen


def hinweis_antwort(aktion: str, werte: dict[str, Any] | None) -> dict[str, Any]:
    """Aktion aus „Zu entscheiden“ → {antwort, spaeter, notiz} für ``async_antwort`` – ValueError mit Text für den
    Nutzer, wenn etwas fehlt. „beendet“ behandelt der Koordinator (Vertrag)."""
    werte = werte or {}
    if aktion in ("erledigt", "hat_sich_erledigt", "offen"):
        return {"antwort": aktion, "spaeter": None, "notiz": None}
    if aktion != "anders":
        raise ValueError(f"Unbekannte Aktion „{aktion}“.")
    zustand = str(werte.get("zustand") or "").strip()
    eigen = " ".join(str(werte.get("eigene_antwort") or "").split())[:60]
    if eigen:  # eigene Antwort geht vor dem Zustand
        return {"antwort": "eigen:" + eigen, "spaeter": str(werte.get("wieder_am") or "").strip()[:10] or None,
                "notiz": str(werte.get("notiz") or "").strip() or None}
    if zustand not in FORM_ZUSTAND:
        raise ValueError("Bitte einen Zustand wählen.")
    spaeter = str(werte.get("wieder_am") or "").strip()[:10] or None
    return {"antwort": zustand, "spaeter": spaeter if zustand == "spaeter" else None,
            "notiz": str(werte.get("notiz") or "").strip() or None}


def gruppen(hinweise: list[dict[str, Any]] | None, heute: str, mit_verworfen: bool = False,
            suchen: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Gruppe für ``assistent_offen`` aus ``ergebnis["hinweise"]`` – Wichtiges zuerst, jede Kennung nur einmal."""
    offen_h: list[dict[str, Any]] = []
    zu_h: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    rang = {"hoch": 0, "mittel": 1}
    for h in sorted(hinweise or [], key=lambda x: rang.get(x.get("schwere"), 2)):
        hid = str(h.get("id") or "")
        if not hid or hid in gesehen:
            continue
        gesehen.add(hid)
        e, offen = hinweis_eintrag(h, heute)
        f = abfrage(h) if offen and suchen else None
        if f is not None:  # ab 1.60.0: die Buchungen stehen in der Frage
            unklar = h.get("art") == "zweck_unklar"
            erg = suchen({**f, "pro_seite": 40 if unklar else MAX_ZEILEN})
            e.update(belege(h, erg))
            if unklar and (felder := zweck_felder(erg)):
                e["felder"] = felder
                e["aktionen"] = [{"key": "zweck", "name": "Zweck eintragen …", "icon": "mdi:text-box-edit-outline",
                                  "haupt": True, "formular": True}, dict(AKTION_NICHTS)]
        (offen_h if offen else zu_h).append(e)
    return [
        {"key": GRUPPE_HINWEISE, "titel": "Kontoauszüge: Hinweise", "icon": "mdi:bank-outline",
         "text": "Hinweise aus peBs Kontoauszüge (Übersicht „Wichtig“ und Tab „Prüfungen“).\n"
                 "„Erledigt“ und „Nichts zu tun“ schließen ab; „Anders beantworten …“ bietet zu prüfen, zu klären, "
                 "wartet auf Antwort, später, nein – mache ich nicht und ignoriert, dazu eine Notiz.\n"
                 "Fehlt die Zahlung eines Vertrags, gibt es zusätzlich „Vertrag ist beendet“.\n"
                 "„Ist das ein Vertrag?“ beantwortest du mit „Kein Vertrag“ oder „Ja, ist ein Vertrag“.\n"
                 "Abgeschlossenes verschwindet hier und in der Karte; „Wieder öffnen“ holt es zurück.\n"
                 "Unter jedem Hinweis stehen die Buchungen, auf denen er beruht – mit Buchungstext, Konto, Kategorie und "
                 "der Rechnung, wenn eine zugeordnet ist. Bei „Zweck unklar“ trägst du den Zweck gleich hier ein.",
         "leer": "Keine offenen Hinweise.", "eintraege": offen_h, "verworfen": zu_h if mit_verworfen else []},
    ]
