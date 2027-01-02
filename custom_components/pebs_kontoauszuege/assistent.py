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
GRUPPE_ZEILEN = "import_zeilen"  # ab 1.65.0: Zeilen im Export, aus denen keine Buchung wurde
FORM_ZUSTAND = ("zu_pruefen", "zu_klaeren", "wartet", "spaeter", "falsch", "abgelehnt", "ignoriert")
SCHWERE_NAME = {"hoch": "Wichtig", "mittel": "Prüfen"}
# Hinweisarten, bei denen „Vertrag ist beendet“ die Antwort sein kann (wie BEENDEN_HINWEISE in der Karte)
BEENDEN = {"ausgeblieben": "Vertrag ist beendet", "weg": "Vertrag ist beendet", "wieder_gebucht": "Trotzdem beendet"}

# „Regelmäßig oder Einzelfall?“ (ab 1.62.0, mit drei Antworten ab 1.68.0) statt „Erledigt“/„Nichts zu tun“
FRAGLICH = "vertrag_fraglich"
AKTION_VERTRAG_JA = {"key": "erledigt", "name": "Ja, ein Vertrag", "icon": "mdi:file-sign", "haupt": True}
AKTION_REGEL = {"key": "regelbuchung", "name": "Ja, regelmäßige Buchung", "icon": "mdi:calendar-sync-outline", "haupt": True}
AKTION_VERTRAG_NEIN = {"key": "kein_vertrag", "name": "Nein, Einzelfall", "icon": "mdi:file-document-remove-outline",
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
        titel += ", neueste zuerst" if h.get("art") == FRAGLICH or h.get("regelbuchung") else " dieses Vertrags, neueste zuerst"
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
        e["aktionen"] = ([dict(AKTION_VERTRAG_JA), dict(AKTION_REGEL), dict(AKTION_VERTRAG_NEIN)] if h.get("art") == FRAGLICH and h.get("vertrag")
                         else [dict(AKTION_ERLEDIGT), dict(AKTION_NICHTS)])
        if h.get("vertrag") and h.get("art") in BEENDEN:
            e["aktionen"].append({"key": "beendet", "icon": "mdi:file-document-remove-outline",
                                  "name": "Kommt nicht mehr" if h.get("regelbuchung") else BEENDEN[h["art"]],
                                  "frage": "Keine Zahlung mehr erwarten? Der Eintrag fällt aus „Nächste Zahlungen“, "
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
                 "„Regelmäßig oder Einzelfall?“ hat drei Antworten: ein Vertrag, eine regelmäßige Buchung ohne Vertrag (Betrag "
                 "wechselt, Plus oder Minus, z. B. vom Finanzamt) oder ein Einzelfall, der nicht mehr erwartet wird.\n"
                 "Abgeschlossenes verschwindet hier und in der Karte; „Wieder öffnen“ holt es zurück.\n"
                 "Unter jedem Hinweis stehen die Buchungen, auf denen er beruht – mit Buchungstext, Konto, Kategorie und "
                 "der Rechnung, wenn eine zugeordnet ist. Bei „Zweck unklar“ trägst du den Zweck gleich hier ein.",
         "leer": "Keine offenen Hinweise.", "eintraege": offen_h, "verworfen": zu_h if mit_verworfen else []},
    ]


# ---------------------------------------------------------------- Unlesbare Zeilen im Export (ab 1.65.0)

def _zeile_eintrag(p: dict[str, Any], tipp: dict[str, Any] | None, konten: list[str], heute: str) -> dict[str, Any]:
    teil = p.get("teil") or {}
    konto = str(teil.get("konto") or "")
    gruende = " · ".join(p.get("gruende") or [])
    saetze = ["Diese Zeile steht im Export, ich kann sie aber nicht ganz lesen. Sie fehlt deshalb noch in deinen Buchungen"
              + (f", und der Kontostand von „{konto}“ passt so nicht zur Bank." if konto else ".")]
    if tipp and teil.get("betrag") is None:
        saetze.append(f"Der Kontostand verrät den Betrag: Zwischen {_datum(tipp['nach'])} und {_datum(tipp['bis'])} fehlen genau "
                      f"{_eur(tipp['differenz'])}. Er ist unten schon eingetragen.")
    elif tipp:
        saetze.append(f"Nach dem Kontostand liegt die Buchung zwischen {_datum(tipp['nach'])} und {_datum(tipp['bis'])}.")
    saetze.append("Am sichersten: in der Banking-App nachsehen, unten ergänzen und übernehmen.")
    namen = list(dict.fromkeys([*([konto] if konto else []), *konten]))
    zeile: dict[str, Any] = {"id": f"zeile:{p['kennung']}", "datum": teil.get("datum") or "", "betrag": teil.get("betrag"),
                             "titel": str(teil.get("gegenpartei") or f"Zeile {p['zeile']}"), "text": str(teil.get("zweck") or ""),
                             "angaben": [[str(n), str(w)[:200]] for n, w in p.get("daten") or []]}
    return {
        "id": p["kennung"], "datum": teil.get("datum") or heute, "titel": f"Zeile {p['zeile']} im Export: {gruende}",
        "unter": " · ".join(x for x in (konto, str(p.get("datei") or "")) if x), "hinweis": "\n".join(saetze),
        "details": [zeile], "details_titel": "Die ganze Zeile aus der Datei",
        "aktionen": [
            {"key": "uebernehmen", "name": "Als Buchung übernehmen …", "icon": "mdi:playlist-plus", "haupt": True, "formular": True},
            {"key": "keine_buchung", "name": "Ist keine Buchung", "icon": "mdi:close-circle-outline",
             "frage": "Diese Zeile nicht übernehmen? Sie zählt dann in keiner Summe mit. Unter „Wieder öffnen“ holst du sie zurück."}],
        "felder": [
            {"key": "datum", "name": "Buchungstag", "typ": "datum", "pflicht": True, "wert": teil.get("datum") or ""},
            {"key": "betrag", "name": "Betrag", "typ": "zahl", "einheit": "€", "pflicht": True,
             "wert": teil["betrag"] if teil.get("betrag") is not None else (tipp or {}).get("differenz"),
             "hinweis": "Abbuchung mit Minus davor, z. B. -3,50."},
            {"key": "konto", "name": "Konto", "typ": "auswahl", "pflicht": True, "wert": konto,
             "optionen": [*([] if konto else [{"wert": "", "name": "– bitte wählen –"}]), *({"wert": n, "name": n} for n in namen)]},
            {"key": "gegenpartei", "name": "Empfänger oder Absender", "typ": "text", "wert": str(teil.get("gegenpartei") or "")},
            {"key": "zweck", "name": "Verwendungszweck", "typ": "text", "wert": str(teil.get("zweck") or "")}],
    }


def zeilen_gruppe(offen: list[dict[str, Any]], fertig: list[dict[str, Any]],
                  tipp: Callable[[dict[str, Any]], dict[str, Any] | None], konten: list[str], heute: str) -> dict[str, Any]:
    """Je unlesbarer Zeile eine Frage mit der ganzen Zeile und einem Formular zum Ergänzen."""
    zu = []
    for p in fertig:
        e = _zeile_eintrag(p, None, konten, heute)
        e.pop("felder")
        e["unter"] += " · " + ("als Buchung übernommen" if p.get("antwort") == "buchung" else "ist keine Buchung")
        zu.append({**e, "hinweis": "", "aktionen": [dict(AKTION_OFFEN)]})
    return {
        "key": GRUPPE_ZEILEN, "titel": "Kontoauszüge: Zeilen, die ich nicht lesen kann", "icon": "mdi:file-question-outline",
        "text": "Zeilen aus dem Finanzguru-Export ohne lesbaren Buchungstag oder Betrag. Keine davon wird still weggelassen: Sie "
                "bleibt hier, bis du sie beantwortest.\n"
                "„Als Buchung übernehmen …“ öffnet die Felder; was lesbar war, steht schon drin.\n"
                "„Ist keine Buchung“ lässt die Zeile weg, etwa bei einer Summenzeile.\n"
                "Kommt dieselbe Zeile im nächsten Export lesbar, gilt der Export und nichts zählt doppelt.\n"
                "„Wieder öffnen“ nimmt die Antwort zurück, samt der daraus entstandenen Buchung.",
        "leer": "Alle Zeilen sind gelesen.", "eintraege": [_zeile_eintrag(p, tipp(p.get("teil") or {}), konten, heute) for p in offen],
        "verworfen": zu}
