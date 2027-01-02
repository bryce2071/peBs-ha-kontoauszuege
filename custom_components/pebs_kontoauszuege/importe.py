"""Importe zum Nachkontrollieren (ab 1.64.0, ohne Home Assistant): welche Buchungen neu waren, was in einer Datei nicht
lesbar war – und was davon der Nutzer schon gesehen hat.

- Neue Buchungen zählen je Import, bis sie als gesehen markiert sind (``gesehen`` am Import, ``uids`` = die neuen Buchungen;
  ab 1.67.0 auch einzeln: ``gesehen_uids``). ``neue`` gibt sie je Konto – so zählt die Karte hoch: Buchung → Konto → Reiter.
- Probleme hängen an der Datei (``daten["dateien"][Pfad]``). Jeder Export enthält alle Buchungen von Anfang an; dieselbe Zeile
  steht also in jedem wieder drin und zählt über ihre Kennung nur einmal (``daten["import_gesehen"]`` = angesehene Kennungen).
- Grundregel des Nutzers (2.1.2027, ab 1.65.0): Eine Zeile, aus der keine Buchung wurde, wird nie still weggelassen. Sie lässt
  sich nicht als „gesehen“ wegklicken, sondern bleibt eine Frage, bis er sie beantwortet: als Buchung übernehmen (Fehlendes
  ergänzt) oder „ist keine Buchung“ (``daten["import_zeilen"]`` = {Kennung: {art: buchung|keine, uid, zeit}}).
"""

from __future__ import annotations

import hashlib
from typing import Any

from . import buchungen as bu
from . import finanzguru
from .hilfen import text_norm

MAX_UIDS = 1000  # mehr neue Buchungen auf einmal: der erste Import überhaupt – der zählt nicht als „neu zum Ansehen“
GESEHEN_MAX = 500


def _name(pfad: str) -> str:
    return pfad.rstrip("/").rsplit("/", 1)[-1]


def kennung(i: dict[str, Any]) -> str:
    """Kennung eines Imports (Zeit und Datei) – auch für Importe aus früheren Versionen."""
    return hashlib.sha256(f"{i.get('zeit')}|{i.get('datei')}".encode()).hexdigest()[:12]


def eintrag(gelesen: dict[str, Any], zahlen: dict[str, Any], zeit: str) -> dict[str, Any]:
    """Was an einem neuen Import zusätzlich gemerkt wird."""
    uids = zahlen.get("uids") or []
    zu_viele = len(uids) > MAX_UIDS
    return {**{k: v for k, v in zahlen.items() if k != "uids"}, "uids": [] if zu_viele else list(uids),
            "gesehen": zeit if zu_viele or not uids else None, "zeilen": gelesen.get("zeilen"),
            "probleme": gelesen.get("probleme_anzahl"), "nicht_uebernommen": gelesen.get("nicht_uebernommen")}


def datei_angaben(gelesen: dict[str, Any], neu: int = 0) -> dict[str, Any]:
    """Was je Datei gemerkt wird: Zeilen, Probleme mit Datenzeile und wie viele Buchungen durch sie neu dazukamen."""
    return {"zeilen": gelesen.get("zeilen"), "anzahl": len(gelesen.get("buchungen") or []), "neu": neu,
            "probleme": gelesen.get("probleme") or [], "probleme_anzahl": gelesen.get("probleme_anzahl") or 0,
            "nicht_uebernommen": gelesen.get("nicht_uebernommen") or 0,
            "fehlende_spalten": gelesen.get("fehlende_spalten") or []}


def umstellen(daten: dict[str, Any]) -> bool:
    """Importe aus der Zeit vor 1.64.0: ihre neuen Buchungen nachtragen (``erstmals`` = Stand des Exports) und bis auf den
    letzten als gesehen führen; je Datei die neuen Buchungen ihrer Importe zusammenzählen."""
    alte = [i for i in daten.get("importe") or [] if "gesehen" not in i]
    if not alte:
        return False
    je_stand: dict[str, list[str]] = {}
    for uid, b in (daten.get("buchungen") or {}).items():
        je_stand.setdefault(str(b.get("erstmals") or ""), []).append(uid)
    neu_je_stand: dict[str, int] = {}
    for i in alte:
        neu_je_stand[i.get("stand") or ""] = neu_je_stand.get(i.get("stand") or "", 0) + (i.get("neu") or 0)
    letzter = (daten.get("importe") or [])[-1]
    for i in alte:
        uids = je_stand.get(i.get("stand") or "", [])
        # nur, wenn es aufgeht: mehrere Exporte vom selben Tag lassen sich nicht mehr trennen
        passt = bool(i.get("neu")) and i["neu"] == len(uids) == neu_je_stand[i.get("stand") or ""] and len(uids) <= MAX_UIDS
        i["uids"] = sorted(uids) if passt else []
        i["gesehen"] = None if i is letzter and i["uids"] else i.get("zeit")
    for pfad, e in (daten.get("dateien") or {}).items():
        if "neu" not in e:
            e["neu"] = sum(i.get("neu") or 0 for i in daten["importe"] if i.get("datei") == _name(pfad))
    return True


def _gueltige(daten: dict[str, Any], i: dict[str, Any]) -> list[str]:
    """Neue Buchungen eines Imports, die es noch gibt (Finanzguru ersetzt vorgemerkte später durch die echte)."""
    bestand = daten.get("buchungen") or {}
    return [u for u in i.get("uids") or [] if u in bestand and not bestand[u].get("entfernt")]


def _ungesehen(daten: dict[str, Any], i: dict[str, Any]) -> list[str]:
    """Neue Buchungen eines Imports, die noch nicht als gesehen markiert sind."""
    weg = set(i.get("gesehen_uids") or [])
    return [] if i.get("gesehen") else [u for u in _gueltige(daten, i) if u not in weg]


def neue(daten: dict[str, Any]) -> list[dict[str, Any]]:
    """Noch nicht angesehene neue Buchungen je Konto (ab 1.67.0), Konten von A bis Z: [{konto, ids, summe}]."""
    bestand = daten.get("buchungen") or {}
    je: dict[str, list[str]] = {}
    for u in dict.fromkeys(u for i in daten.get("importe") or [] for u in _ungesehen(daten, i)):
        je.setdefault(str(bestand[u].get("konto") or ""), []).append(u)
    return [{"konto": k, "ids": ids, "summe": round(sum(bestand[u]["betrag"] for u in ids), 2)}
            for k, ids in sorted(je.items(), key=lambda x: text_norm(x[0]))]


def uebersicht(daten: dict[str, Any], anzahl: int = 15) -> list[dict[str, Any]]:
    """Die letzten Importe und alle noch nicht angesehenen für die Karte, neueste zuerst (``uids`` = nur noch gültige,
    ``ersetzt`` = inzwischen ersetzte)."""
    alle = daten.get("importe") or []
    aus = []
    for i in reversed([i for n, i in enumerate(alle) if n >= len(alle) - anzahl or not i.get("gesehen")]):
        uids = _gueltige(daten, i)
        aus.append({**{k: v for k, v in i.items() if k != "gesehen_uids"}, "id": kennung(i), "uids": uids,
                    "offen": len(_ungesehen(daten, i)), "ersetzt": len(i.get("uids") or []) - len(uids)})
    return aus


def _sortiert(daten: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Dateien, die beim letzten Prüfen im Ordner lagen, neuester Export zuerst."""
    da = [(p, e) for p, e in (daten.get("dateien") or {}).items() if e.get("da")]
    return sorted(da, key=lambda x: (finanzguru.export_datum(x[0]) or "", x[1].get("geaendert") or ""), reverse=True)


def dateien(daten: dict[str, Any]) -> list[dict[str, Any]]:
    """Dateien im Ordner mit dem Ergebnis ihres Imports. ``zustand``: ok, problem (Zeilen mit Problem), fehler (Datei nicht
    lesbar), ungeprueft (vor 1.64.0 eingelesen, wird nachgeprüft), wartet (noch nicht eingelesen)."""
    gesehen = set(daten.get("import_gesehen") or [])
    aus = []

    def zeile(p: dict[str, Any]) -> dict[str, Any]:
        z = {k: v for k, v in p.items() if k != "teil"}
        return {**z, "gesehen": p.get("kennung") in gesehen} if p.get("uebernommen") else {**z, "antwort": antwort(daten, p)}

    for pfad, e in _sortiert(daten):
        zustand = "fehler" if e.get("fehler") else "wartet" if not e.get("etag") else \
            "ungeprueft" if "probleme_anzahl" not in e else "problem" if e["probleme_anzahl"] else "ok"
        aus.append({"name": _name(pfad), "groesse": e.get("groesse"), "geaendert": e.get("geaendert"), "zeit": e.get("zeit"),
                    "anzahl": e.get("anzahl"), "zeilen": e.get("zeilen"), "neu": e.get("neu") or 0, "zustand": zustand,
                    "fehler": e.get("fehler") or "", "probleme_anzahl": e.get("probleme_anzahl") or 0,
                    "nicht_uebernommen": e.get("nicht_uebernommen") or 0,
                    "fehlende_spalten": e.get("fehlende_spalten") or [],
                    "ohne_antwort": sum(1 for p in e.get("probleme") or [] if not p.get("uebernommen") and not antwort(daten, p)),
                    "probleme": [zeile(p) for p in e.get("probleme") or []]})
    return aus


def probleme_offen(daten: dict[str, Any]) -> list[dict[str, Any]]:
    """Was offen ist, jede Zeile nur einmal – aus dem neuesten Export, in dem sie steht (``weitere`` = in so vielen anderen
    Dateien steht sie auch): Zeilen ohne Buchung bis zur Antwort (mit ``teil``), die übrigen bis „Gesehen“. Eine unlesbare
    Datei ist ein Problem ohne Zeile."""
    gesehen = set(daten.get("import_gesehen") or [])
    je: dict[str, dict[str, Any]] = {}
    for pfad, e in _sortiert(daten):
        liste = list(e.get("probleme") or [])
        if e.get("fehler") and not e.get("fehler_verbindung"):
            liste.insert(0, {"kennung": datei_kennung(pfad, e), "zeile": None, "gruende": [e["fehler"]], "uebernommen": False,
                             "daten": []})
        for p in liste:
            k = p.get("kennung")
            if not k or (antwort(daten, p) if p.get("zeile") and not p.get("uebernommen") else k in gesehen):
                continue
            if k in je:
                je[k]["weitere"] += 1
            else:
                je[k] = {**p, "datei": _name(pfad), "weitere": 0}
    return list(je.values())


def datei_kennung(pfad: str, e: dict[str, Any]) -> str:
    return hashlib.sha256(f"datei|{_name(pfad)}|{e.get('geaendert')}|{e.get('fehler')}".encode()).hexdigest()[:12]


def offen(daten: dict[str, Any]) -> dict[str, int]:
    """Was noch anzusehen ist: neue Buchungen und Probleme."""
    return {"neu": sum(len(x["ids"]) for x in neue(daten)),
            "probleme": len(probleme_offen(daten))}


def gesehen_setzen(daten: dict[str, Any], jetzt: str, importe: list[str] | None = None, probleme: list[str] | None = None,
                   zurueck: bool = False, buchungen: list[str] | None = None) -> dict[str, list[str]]:
    """Importe, Probleme bzw. einzelne neue Buchungen (ab 1.67.0) als gesehen markieren oder wieder zeigen. Ohne Angabe:
    alles, was offen ist. Gibt zurück, was geändert wurde (für „Rückgängig“)."""
    alles = importe is None and probleme is None and buchungen is None
    if alles and zurueck:
        return {"importe": [], "probleme": [], "buchungen": []}
    geaendert: dict[str, list[str]] = {"importe": [], "probleme": [], "buchungen": []}
    for i in daten.get("importe") or []:
        k = kennung(i)
        if (alles or k in (importe or [])) and bool(i.get("gesehen")) == zurueck:
            i["gesehen"] = None if zurueck else jetzt
            geaendert["importe"].append(k)
        if buchungen and zurueck:
            da = [u for u in i.get("gesehen_uids") or [] if u in buchungen]
            if da:
                i["gesehen_uids"] = [u for u in i["gesehen_uids"] if u not in da]
                i["gesehen"] = None
                geaendert["buchungen"] += da
        elif buchungen:
            da = [u for u in _ungesehen(daten, i) if u in buchungen]
            if da:
                i["gesehen_uids"] = [*(i.get("gesehen_uids") or []), *da]
                geaendert["buchungen"] += da
                if not _ungesehen(daten, i):  # die letzte – damit ist der ganze Import angesehen
                    i["gesehen"] = jetzt
    merk = daten.setdefault("import_gesehen", [])
    if zurueck:
        geaendert["probleme"] = [k for k in probleme or [] if k in merk]
        daten["import_gesehen"] = [k for k in merk if k not in geaendert["probleme"]]
    else:
        gesehen_moeglich = [p for p in probleme_offen(daten) if p.get("uebernommen") or not p.get("zeile")]
        da = [p["kennung"] for p in gesehen_moeglich]
        if alles:  # eine unlesbare Datei nur einzeln, nie nebenbei mit „alle“
            da = [p["kennung"] for p in gesehen_moeglich if p.get("zeile")]
        geaendert["probleme"] = [k for k in da if alles or k in (probleme or [])]
        daten["import_gesehen"] = (merk + geaendert["probleme"])[-GESEHEN_MAX:]
    return geaendert


# ---------------------------------------------------------------- Zeilen ohne Buchung (ab 1.65.0)

def _bekannt(daten: dict[str, Any], uid: str | None) -> bool:
    b = (daten.get("buchungen") or {}).get(uid or "")
    return bool(b) and not b.get("entfernt")


def antwort(daten: dict[str, Any], p: dict[str, Any]) -> str:
    """Was mit einer Zeile ohne Buchung ist: „“ offen, „buchung“ ergänzt, „keine“ = ist keine Buchung, „bekannt“ = die Buchung
    steht schon da (gleiche Buchungs-ID, aus einem früheren Export, in dem die Zeile noch lesbar war)."""
    e = (daten.get("import_zeilen") or {}).get(p.get("kennung") or "")
    if e and (e.get("art") != "buchung" or _bekannt(daten, e.get("uid"))):
        return str(e.get("art") or "")
    fg_id = (p.get("teil") or {}).get("id")
    return "bekannt" if fg_id and _bekannt(daten, f"fg:{fg_id}") else ""


def behalten(daten: dict[str, Any], gelesen: dict[str, Any]) -> set[str]:
    """Buchungen, deren Zeile in diesem Export da, aber nicht lesbar ist – sie gelten nicht als entfernt."""
    aus = set()
    for p in gelesen.get("probleme") or []:
        if p.get("uebernommen"):
            continue
        aus.add(str(((daten.get("import_zeilen") or {}).get(p.get("kennung") or "") or {}).get("uid") or ""))
        aus.add(f"fg:{(p.get('teil') or {}).get('id') or ''}")
    return aus - {"", "fg:"}


def nachzupruefen(e: dict[str, Any]) -> bool:
    """Datei, deren Zeilen noch nicht durchgesehen sind (vor 1.64.0 eingelesen) oder denen ``teil`` fehlt (1.64.0)."""
    return bool(e.get("da") and e.get("etag")) and ("probleme_anzahl" not in e or any(
        not p.get("uebernommen") and "teil" not in p for p in e.get("probleme") or []))


def luecke_zu(teil: dict[str, Any], luecken: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """Die Lücke im Kontostand (``buchungen.salden``), die zu einer unlesbaren Zeile gehört – nur, wenn genau eine passt. Sie
    verrät den Betrag (``differenz``) bzw. den Zeitraum (``nach``, ``bis``)."""
    passend = [x for x in luecken or [] if x.get("konto") == teil.get("konto")
               and (not teil.get("datum") or x["nach"] <= teil["datum"] <= x["bis"])
               and (teil.get("betrag") is None or abs(x["differenz"] - teil["betrag"]) < 0.005)]
    return passend[0] if len(passend) == 1 else None


def zeilen_offen(daten: dict[str, Any]) -> list[dict[str, Any]]:
    """Zeilen im Export ohne Buchung, zu denen die Antwort noch fehlt."""
    return [p for p in probleme_offen(daten) if p.get("zeile") and not p.get("uebernommen")]


def zeile_uebernehmen(daten: dict[str, Any], kennung_: str, werte: dict[str, Any], jetzt: str, trotzdem: bool = False
                      ) -> dict[str, Any]:
    """Eine unlesbare Zeile mit den ergänzten Angaben als Buchung übernehmen. Gibt es dieselbe Buchung schon, erst nachfragen
    (``frage``) – zwei gleiche Zahlungen am selben Tag sind möglich, aber selten."""
    p = next((x for x in zeilen_offen(daten) if x["kennung"] == kennung_), None)
    if p is None:
        return {"ok": False, "fehler": "Diese Zeile ist schon beantwortet oder steht in keinem Export mehr."}
    teil = p.get("teil") or {}
    datum = finanzguru._datum(werte.get("datum") or teil.get("datum"))
    betrag = finanzguru._zahl(werte.get("betrag") if werte.get("betrag") not in (None, "") else teil.get("betrag"))
    if not datum or betrag is None:
        return {"ok": False, "fehler": "Bitte Buchungstag und Betrag eintragen."}
    konto = str(werte.get("konto") or teil.get("konto") or "").strip()
    if not konto:
        return {"ok": False, "fehler": "Bitte das Konto wählen."}
    b = {f: teil.get(f) for f in bu.FELDER}
    b.update(datum=datum, betrag=round(betrag, 2), konto=konto, waehrung=teil.get("waehrung") or "EUR")
    for f, n in (("gegenpartei", 80), ("zweck", 300)):
        if str(werte.get(f) or "").strip():
            b[f] = finanzguru.ohne_iban(finanzguru._text(werte[f], n))
    bestand = daten["buchungen"]
    if konto != teil.get("konto"):  # Prüfsumme des Kontos von dort, sonst wäre es für die Zusammenführung ein anderes
        b["konto_kennung"] = next((x.get("konto_kennung") for x in bestand.values() if x.get("konto") == konto), None) or ""
    uid = bu.uid_fuer(b)
    gleiche = [x for x in bestand.values() if not x.get("entfernt") and x["konto"] == konto and x["datum"] == datum
               and abs(x["betrag"] - b["betrag"]) < 0.005]
    if gleiche and not trotzdem:
        name = gleiche[0].get("gegenpartei") or "ohne Empfänger"
        return {"ok": False, "fehler": "Diese Buchung gibt es vielleicht schon.",
                "frage": f"Am selben Tag steht in „{konto}“ schon eine Buchung über denselben Betrag ({name}). Ist das hier "
                         "wirklich eine zweite? Dann trotzdem übernehmen – sonst „Ist keine Buchung“ wählen."}
    n, basis = 1, uid
    while uid in bestand and not bestand[uid].get("entfernt"):
        n += 1
        uid = f"{basis}#{n}"
    bestand[uid] = {**b, "uid": uid, "erstmals": daten.get("stand") or datum,
                    "von_hand": {"kennung": kennung_, "zeit": jetzt, "datei": p.get("datei"), "zeile": p.get("zeile")}}
    daten.setdefault("import_zeilen", {})[kennung_] = {"art": "buchung", "uid": uid, "zeit": jetzt}
    return {"ok": True, "uid": uid, "text": "Als Buchung übernommen."}


def zeile_keine(daten: dict[str, Any], kennung_: str, jetzt: str) -> dict[str, Any]:
    daten.setdefault("import_zeilen", {})[kennung_] = {"art": "keine", "zeit": jetzt}
    return {"ok": True, "text": "Gemerkt: Diese Zeile ist keine Buchung."}


def zeile_offen(daten: dict[str, Any], kennung_: str) -> dict[str, Any]:
    """Antwort zurücknehmen; eine daraus ergänzte Buchung geht wieder weg."""
    e = (daten.get("import_zeilen") or {}).pop(kennung_, None)
    if e is None:
        return {"ok": False, "fehler": "Zu dieser Zeile gibt es keine Antwort."}
    b = daten["buchungen"].get(e.get("uid") or "")
    if b and (b.get("von_hand") or {}).get("kennung") == kennung_:
        del daten["buchungen"][e["uid"]]
    return {"ok": True, "text": "Die Frage steht wieder offen."}


def zeilen_beantwortet(daten: dict[str, Any]) -> list[dict[str, Any]]:
    """Beantwortete Zeilen (jede einmal) mit ``antwort`` – für „Wieder öffnen“ im Berater."""
    je: dict[str, dict[str, Any]] = {}
    for pfad, e in _sortiert(daten):
        for p in e.get("probleme") or []:
            a = (daten.get("import_zeilen") or {}).get(p.get("kennung") or "")
            if a and not p.get("uebernommen"):
                je.setdefault(p["kennung"], {**p, "datei": _name(pfad), "antwort": a.get("art")})
    return list(je.values())
