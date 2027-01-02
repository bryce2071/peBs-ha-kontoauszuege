"""Gegenprüfungen und Vorschläge: Lücken im Export, doppelte Abbuchungen, Rücklastschriften, ausgebliebene Zahlungen,
Preiserhöhungen, neue und doppelte Verträge, kleine Abos, Gebühren, Dispo, Prognose, Ausreißer, Notgroschen.

Jeder Hinweis hat eine feste ID (für „erledigt“/„ignorieren“), eine Schwere (hoch, mittel, info), einen Bereich und
bei Bedarf eine Quelle aus wissen.py. Gehören bestimmte Buchungen dazu, steht in „filter“, wie der Dienst „buchungen“
sie findet (gleiche Felder: kategorie, von, bis, auswertung, ids, suche …) – damit zeigt die Karte unter dem Hinweis
„Buchungen“. Hinweise zu einem Vertrag haben stattdessen „vertrag“.
"""

from __future__ import annotations

import re
from typing import Any

from . import hinweise as hs
from . import importe, wissen
from .auswertung import LIQUIDE, fluss
from .hilfen import datum_de as d
from .hilfen import eur, kurz_id, monat, monat_plus, monatsname, plus_tage, prozent, r2, tage, text_norm

# Abgaben, Gebühren und Beiträge: keine Angebote zum Vergleichen, kein Sonderkündigungsrecht
ABGABE = re.compile(r"steuer|abgabe|gemeinde|stadt|landratsamt|finanzamt|bundeskasse|rundfunk|abfall|muell|wasser|"
                    r"abwasser|kita|kindergarten|schule|verein|spende|krankenkasse|sozialversicherung|elternbeitrag|"
                    r"gebuehr|kirche|gewerkschaft|kammer", re.I)
# Vertragsarten, die ein Haushalt meist nur einmal braucht (Art aus Kategorie und Name)
EINMAL_JE_HAUSHALT: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Privathaftpflicht", re.compile(r"haftpflicht(?!.*(kfz|auto|hund|pferd|tier|bauherr|gewaesser))")),
    ("Hausrat", re.compile(r"hausrat")),
    ("Rechtsschutz", re.compile(r"rechtsschutz")),
    ("Wohngebäude", re.compile(r"wohngebaeude|gebaeudeversicherung")),
    ("Video-Streaming", re.compile(r"netflix|disney|prime video|\bsky\b|\bdazn\b|wow tv|rtl\+|\bjoyn\b|paramount|"
                                   r"magenta tv|waipu")),
    ("Musik-Streaming", re.compile(r"spotify|apple music|deezer|tidal|youtube music|amazon music")),
    ("Cloud-Speicher", re.compile(r"google one|google storage|icloud|dropbox|onedrive|magentacloud")),
    ("Internet-Anschluss", re.compile(r"\bdsl\b|glasfaser|kabel internet|festnetz")),
    ("Fitnessstudio", re.compile(r"fitness|mcfit|clever fit")),
)
ABO_KATEGORIEN = re.compile(r"streaming|medien|software|cloud|freizeit|abo|zeitung|zeitschrift|app|spiele|musik|"
                            r"mitglied", re.I)


BEREICH = "Regelmäßige Buchungen"  # bis 1.68 „Verträge“


def _h(art: str, schluessel: Any, schwere: str, bereich: str, titel: str, text: str, **extra: Any) -> dict[str, Any]:
    return {"id": f"{art}:{kurz_id(schluessel, laenge=8)}", "art": art, "schwere": schwere, "bereich": bereich,
            "titel": titel, "text": text, **{k: v for k, v in extra.items() if v is not None}}


def _suchtext(name: Any) -> str:
    """Name als Suchtext für „filter“ – ohne Wörter mit führendem „-“, die in der Suche ausschließen würden."""
    return " ".join(w for w in str(name or "").split() if not w.startswith("-"))


def _vertraege_jahr(liste: list[dict[str, Any]], stand: str) -> dict[str, Any]:
    """„filter“ für Hinweise zu mehreren Verträgen: deren Zahlungen der letzten 12 Monate (Hinweis rechnet „im Jahr“)."""
    return {"vertraege": [v["id"] for v in liste], "von": plus_tage(stand, -365), "bis": stand}


LUECKE_WARTEN = 10  # so viele Tage vor dem Export kann die Bank noch nachbuchen – bis dahin keine Frage
LUECKE_ALT = 730  # ältere Lücken ändern an den heutigen Zahlen nichts mehr


def luecken_einordnen(salden: dict[str, dict[str, Any]], stand: str, export: str,
                      zeilen: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Alle Lücken, neueste zuerst, mit ``lage`` (ab 1.62.0): „wartet“ = gerade erst entstanden, der nächste Export kann
    sie von selbst schließen; „offen“ = bleibt, dazu gibt es einen Hinweis; „alt“ = älter als zwei Jahre. ``export`` =
    Datum des neuesten Exports. „zeile“ (ab 1.65.0) = die Buchung steht im Export, ist aber nicht lesbar (``zeilen``) –
    gefragt wird dann nach der Zeile (``zeile`` = ihre Kennung), nicht noch einmal nach der Lücke."""
    aus = []
    for s in salden.values():
        for lu in s.get("luecken") or []:
            lage = ("wartet" if tage(lu["bis"], export) < LUECKE_WARTEN else
                    "alt" if tage(lu["bis"], stand) > LUECKE_ALT else "offen")
            aus.append({**lu, "lage": lage, "hinweis": f"luecke:{kurz_id((lu['konto'], lu['bis']), laenge=8)}"})
    for z in zeilen or []:
        if lu := importe.luecke_zu(z, aus):
            lu.update(lage="zeile", zeile=z.get("kennung"))
    return sorted(aus, key=lambda lu: (lu["bis"], lu["konto"]), reverse=True)


def luecken(liste: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Hinweise zu den Lücken, die auch nach einem späteren Export bleiben (``luecken_einordnen``)."""
    aus = []
    for lu in liste:
        if lu["lage"] != "offen":
            continue
        konto, betrag = lu["konto"], abs(lu["differenz"])
        ab = lu["differenz"] < 0
        aus.append(_h("luecke", (konto, lu["bis"]), "mittel", "Prüfung",
                      f"Fehlt eine Buchung? {konto}: {eur(betrag)} {'Abbuchung' if ab else 'Gutschrift'}",
                      f"Am {d(lu['nach'])} standen {eur(lu['vorher'])} auf dem Konto. Die nächste Buchung am "
                      f"{d(lu['bis'])} geht aber von {eur(lu['weiter'])} aus. Dazwischen {'gingen' if ab else 'kamen'} also "
                      f"{eur(betrag)} {'ab' if ab else 'dazu'}, zu denen im Finanzguru-Export keine Buchung steht. Auf dem "
                      f"Konto selbst fehlt nichts – nur hier fehlen {eur(betrag)} bei den "
                      f"{'Ausgaben' if ab else 'Einnahmen'}. Was du tun kannst: in der App der Bank (nicht in "
                      f"Finanzguru, dort fehlt sie ja) bei diesem Konto in diesen Tagen nach {eur(betrag)} sehen. Derselbe "
                      f"Betrag auf einem anderen Konto ist eine andere Buchung. Kennst du die Buchung oder ist sie dir egal, "
                      f"„Erledigt“ antippen.",
                      datum=lu["bis"], betrag=lu["differenz"], konto=konto,
                      # die vorhandenen Buchungen des Kontos rund um die Lücke (letzter passender Tag bis Lücke)
                      filter={"konto": konto, "von": lu["nach"], "bis": lu["bis"]}))
    return aus[:12]


# ---------------------------------------------------------------- Regelmäßig oder Einzelfall? (ab 1.62.0)
# Bis 1.67 hieß die Frage „Ist das ein Vertrag?“. Der Nutzer (2.1.2027, Anlass: Steuerausgleich): „Nein, es ist eine
# regelmäßige Buchung“ – es gab dafür nur „Vertrag“ oder „kein Vertrag“, und letzteres hätte sie aus der Vorschau geworfen.

def fraglich(v: dict[str, Any]) -> str | None:
    """Warum ein erkannter Vertrag vermutlich keiner ist – None, wenn nichts dagegen spricht oder der Nutzer ihn schon
    selbst bearbeitet hat. Zwei Fälle, bewusst eng:

    - nur zwei Zahlungen mit verschiedenen Beträgen und ohne Vertrags- oder Kundennummer (z. B. zwei Einkäufe über
      denselben Zahlungsdienst, zufällig ein Jahr auseinander),
    - nur Finanzguru nennt es einen Vertrag, und die größte Zahlung ist mindestens doppelt so hoch wie die kleinste.

    Regelmäßige Buchungen (``regelbuchung``, z. B. Steuerausgleich) schwanken von Natur aus – da gibt es nichts zu fragen."""
    if v.get("status") == "beendet" or v.get("ignoriert") or v.get("umbuchung") or v.get("angepasst") \
            or v.get("regelbuchung"):
        return None
    betraege = [abs(x[1]) for x in v.get("verlauf") or []]
    if len(betraege) < 2 or min(betraege) <= 0:
        return None
    if v.get("quelle") == "peBs" and v.get("sicherheit") == "niedrig" and not v.get("mit_nummer") \
            and max(betraege) - min(betraege) >= 0.01:
        return (f"Es gibt erst {v['anzahl']} Zahlungen, und sie sind verschieden hoch ({eur(betraege[0])} am "
                f"{d(v['verlauf'][0][0])}, {eur(betraege[-1])} am {d(v['verlauf'][-1][0])}). Das können auch einzelne "
                "Einkäufe sein, die zufällig so weit auseinanderliegen.")
    if v.get("quelle") == "finanzguru" and max(betraege) >= 2 * min(betraege):
        return (f"Nur Finanzguru führt das als Vertrag, und die Beträge schwanken stark: von {eur(min(betraege))} bis "
                f"{eur(max(betraege))} bei {v['anzahl']} Zahlungen.")
    return None


def vertrag_fraglich(vertraege: list[dict[str, Any]]) -> list[dict[str, Any]]:
    aus = []
    for v in vertraege:
        grund = fraglich(v)
        if not grund:
            continue
        ein = v["richtung"] == "einnahme"
        aus.append(_h("vertrag_fraglich", v["id"], "info", BEREICH,
                      f"Regelmäßig oder Einzelfall? {v['name']} ({eur(v['betrag'])} {v['zyklus']})",
                      f"{grund} Zurzeit zählt es mit {eur(v['jahresbetrag'])} im Jahr zu deinen festen "
                      f"{'Einnahmen' if ein else 'Ausgaben'} und steht in der Vorschau der nächsten Zahlungen.\n"
                      "„Regelmäßig: ein Vertrag“: bleibt so, mit Hinweis bei Preiserhöhungen.\n"
                      "„Regelmäßig: kein Vertrag“: kommt immer wieder, ohne dass es ein Vertrag ist. Erwartet wird jedes Mal der "
                      "letzte Betrag, und es darf ein Plus oder ein Minus sein.\n"
                      "„Einzelfall“: zählt dort nicht mehr mit; die Buchungen selbst bleiben.",
                      datum=v["letzte"], betrag=v["betrag"], vertrag=v["id"]))
    return aus


# Rechnungs- bzw. Belegnummer: nur, wenn sie auch so heißt („Rechnung 4711012“, „RG-Nr. 2026-1188“, „Invoice 55012“).
# Kunden-, Vertrags- und Mandatsnummern stehen in jeder Abbuchung gleich und sagen nichts über dieselbe Rechnung.
_RECHNUNGSNR = re.compile(r"\b(?:rechnungs?|rechng|rechn|rg|rgnr|rnr|re|invoice|inv|faktura|belegs?)[\s.:#/-]*"
                          r"(?:nummer|number|nr|no)?[\s.:#/-]*(?!kd|kn|vn|vk)([a-z]{0,4}[-/]?\d[\d/-]{3,})")
MONAT_AB = 20  # ab so vielen Tagen Abstand ist es der nächste Monat, keine zweite Abbuchung derselben Zahlung


def _referenz(b: dict[str, Any]) -> str | None:
    """Verwendungszweck mit längerer Nummer (mindestens 5 Ziffern) – gleich heißt: gleicher Text samt Nummer."""
    z = re.sub(r"\s+", " ", text_norm(b.get("zweck"))).strip()
    return z if re.search(r"\d{5,}", z) else None


def _rechnungsnummer(b: dict[str, Any]) -> str | None:
    """Ausdrücklich genannte Rechnungs-/Belegnummer im Verwendungszweck (ohne Trennzeichen), sonst None."""
    for m in _RECHNUNGSNR.finditer(text_norm(b.get("zweck"))):
        nr = re.sub(r"[^a-z0-9]", "", m.group(1))
        if sum(c.isdigit() for c in nr) >= 4:
            return nr
    return None


def _dauernummer(liste: list[dict[str, Any]], nr: str) -> bool:
    """Steht dieselbe „Rechnungsnummer“ in mindestens drei Abbuchungen mit Monatsabstand (Dauerrechnung, z. B. Miete),
    gehört sie zum Vertrag und nicht zu einer einzelnen Rechnung."""
    kern = ""
    anzahl = 0
    for b in liste:  # nach Datum sortiert
        if _rechnungsnummer(b) == nr and (not kern or tage(kern, b["datum"]) >= MONAT_AB):
            kern, anzahl = b["datum"], anzahl + 1
    return anzahl >= 3


def doppelte(buchungen: list[dict[str, Any]], stand: str) -> list[dict[str, Any]]:
    """Gleiche Abbuchung (Konto, Betrag, Gegenpartei, Verwendungszweck) innerhalb von zwei Tagen; mit gleichem Text samt
    Nummer bis ``MONAT_AB`` Tage; mit gleicher, ausdrücklich genannter Rechnungsnummer bis 45 Tage auseinander. Kam der
    Betrag zurück, ist es kein Hinweis.

    Ab 1.61.1: Monatliche Abbuchungen mit gleicher Kundennummer sind verschiedene Monate, keine doppelte Abbuchung."""
    von = plus_tage(stand, -400)
    gutschriften: dict[tuple[Any, ...], list[str]] = {}
    for b in buchungen:
        if b["betrag"] > 0 and b["datum"] >= von:
            gutschriften.setdefault((b.get("_haendler"), round(b["betrag"], 2)), []).append(b["datum"])
    gruppen: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for b in buchungen:
        if b["datum"] < von or b["betrag"] > -10 or b.get("split") in ("Teilbuchung", "Restbetrag"):
            continue
        if b.get("_bargeld") or b.get("_umbuchung") or b.get("_gebuehr"):
            continue
        # nur Lastschriften: doppelte Kartenzahlungen sind fast immer zwei Einkäufe
        if not b.get("mandat") and "lastschrift" not in text_norm(b.get("umsatzart")):
            continue
        zweck = re.sub(r"\d", "", text_norm(b.get("zweck")))[:60]
        gruppen.setdefault((b["konto"], round(b["betrag"], 2), b.get("_haendler"), zweck, b.get("mandat") or ""),
                           []).append(b)
    aus = []
    for (konto, betrag, haendler, _zweck, mandat), liste in gruppen.items():
        liste.sort(key=lambda b: b["datum"])
        for a, b in zip(liste, liste[1:], strict=False):
            abstand = tage(a["datum"], b["datum"])
            ref = _referenz(a)
            rnr = _rechnungsnummer(a)
            gleiche_rnr = bool(rnr) and rnr == _rechnungsnummer(b) and not _dauernummer(liste, rnr)
            gleiche_ref = bool(ref) and ref == _referenz(b) and (gleiche_rnr or abstand < MONAT_AB)
            if abstand > 2 and not (gleiche_ref and abstand <= 45):
                continue
            if a.get("eref") and b.get("eref") and a["eref"] != b["eref"] and not mandat and not gleiche_ref:
                continue
            bis_erstattung = plus_tage(b["datum"], 60)
            if any(a["datum"] <= g <= bis_erstattung for g in gutschriften.get((haendler, round(-betrag, 2)), [])):
                continue  # Betrag kam zurück
            frist = plus_tage(b["datum"], 56)
            rueckgabe = (f"SEPA-Lastschriften lassen sich 8 Wochen lang zurückgeben – diese bis {d(frist)}."
                         if frist >= stand else "SEPA-Lastschriften lassen sich 8 Wochen lang zurückgeben.")
            text_kurz = (b.get("zweck") or "").strip()[:40]
            grund = (f"gleiche Rechnungsnummer im Verwendungszweck („{text_kurz}“)" if gleiche_rnr and abstand > 2
                     else f"nur {abstand} Tage auseinander, gleicher Verwendungszweck („{text_kurz}“)" if abstand > 2
                     else "gleicher Empfänger, gleicher Verwendungszweck")
            aus.append(_h("doppelt", (a["uid"], b["uid"]), "hoch" if gleiche_ref and frist >= stand else "mittel",
                          "Prüfung", f"Doppelt abgebucht? {b.get('_name')}",
                          f"{eur(-betrag)} wurde am {d(a['datum'])} und am {d(b['datum'])} vom Konto „{konto}“ "
                          f"abgebucht – {grund}, keine Erstattung gefunden. Beim Empfänger nachfragen oder "
                          f"zurückgeben lassen: {rueckgabe}",
                          datum=b["datum"], betrag=-betrag, buchungen=[a["uid"], b["uid"]], frist=frist,
                          filter={"ids": [a["uid"], b["uid"]]}))
    return aus[-15:]


def ruecklastschriften(buchungen: list[dict[str, Any]], stand: str) -> list[dict[str, Any]]:
    von = plus_tage(stand, -400)
    aus = []
    for b in buchungen:
        if b["datum"] < von or not b.get("_ruecklastschrift"):
            continue
        if b["betrag"] > 0:
            titel = f"Rücklastschrift: {b.get('_name')}"
            text = (f"Am {d(b['datum'])} kamen {eur(b['betrag'])} zurück – eine Lastschrift wurde nicht eingelöst oder "
                    "zurückgegeben. Die Forderung bleibt bestehen: Zahlung klären, damit keine Mahnung oder Kündigung "
                    "folgt.")
            schwere = "hoch"
        else:
            titel = f"Gebühr für Rücklastschrift: {b.get('_name')}"
            text = f"Am {d(b['datum'])} wurden {eur(-b['betrag'])} für eine Rücklastschrift berechnet."
            schwere = "mittel"
        # „Buchungen“: alle Zahlungen dieser Gegenpartei – die Rücklastschrift mit der ursprünglichen Abbuchung
        suche = _suchtext(b.get("_name"))
        aus.append(_h("ruecklastschrift", b["uid"], schwere, "Prüfung", titel, text, datum=b["datum"],
                      betrag=abs(b["betrag"]), buchungen=[b["uid"]], q="ruecklastschrift",
                      filter={"suche": suche} if suche else {"ids": [b["uid"]]}))
    return aus[-10:]


def vertragshinweise(vertraege: list[dict[str, Any]], stand: str) -> list[dict[str, Any]]:
    aus = []
    aktive = [v for v in vertraege if not v.get("ignoriert") and not v.get("umbuchung")]
    for v in aktive:
        if v["status"] == "überfällig" and v["sicherheit"] != "niedrig":
            einnahme = v["richtung"] == "einnahme"
            versicherung = "versicher" in text_norm(f"{v['kategorie']} {v['unterkategorie']} {v['name']}")
            wichtig = (einnahme and v["betrag"] >= 100 and v["sicherheit"] == "hoch") or versicherung
            schwere = "hoch" if wichtig else "mittel" if v["betrag"] >= 20 else "info"
            erwartet = v.get("naechste")
            if v.get("regelbuchung"):  # ab 1.68.0: Termin und Betrag schwanken – erinnern, nicht warnen
                aus.append(_h("ausgeblieben", (v["id"], v["letzte"]), "info", BEREICH, f"Noch nicht da: {v['name']}",
                              f"{v['name']} kommt regelmäßig ({v['zyklus']}), zuletzt am {d(v['letzte'])} mit "
                              f"{'+' if einnahme else '−'}{eur(v['betrag'])}. Die nächste Buchung war um den {d(erwartet)} "
                              "erwartet, als Plus oder Minus. Steht sie noch aus, kannst du den Hinweis auf „später“ stellen; "
                              "kommt keine mehr, „Kommt nicht mehr“ antippen.",
                              datum=erwartet, betrag=v["betrag"], vertrag=v["id"], regelbuchung=True))
                continue
            if einnahme:
                text = (f"{v['name']} kam zuletzt am {d(v['letzte'])} ({eur(v['betrag'])}, {v['zyklus']}). Die nächste "
                        f"Gutschrift war um den {d(erwartet)} erwartet und fehlt im Export.")
            else:
                text = (f"{v['name']} wurde zuletzt am {d(v['letzte'])} abgebucht ({eur(v['betrag'])}, {v['zyklus']}). "
                        f"Die nächste Abbuchung war um den {d(erwartet)} erwartet."
                        + (" Bei Versicherungen kann der Schutz entfallen, wenn der Beitrag nicht bezahlt wird."
                           if versicherung else "")
                        + " Ist der Vertrag beendet, „Beendet“ antippen – dann fehlt er nicht mehr bei den nächsten "
                          "Zahlungen und in der Prognose.")
            aus.append(_h("ausgeblieben", (v["id"], v["letzte"]), schwere, BEREICH,
                          f"{'Gutschrift' if einnahme else 'Abbuchung'} ausgeblieben: {v['name']}", text,
                          datum=erwartet, betrag=v["betrag"], vertrag=v["id"]))
        for p in v.get("preisaenderungen") or []:
            if v["variabel"] or tage(p["datum"], stand) > 365 or p["neu"] <= p["alt"] or v["status"] == "beendet":
                continue
            if v["sicherheit"] == "niedrig" or v.get("sparen") or (p.get("jahr_mehr") or 0) < 2:
                continue
            mehr = p.get("jahr_mehr") or 0
            schwere = "mittel" if (p.get("prozent") or 0) >= 10 or mehr >= 30 else "info"
            if v["richtung"] == "ausgabe" and ABGABE.search(text_norm(f"{v['kategorie']} {v['unterkategorie']} "
                                                                       f"{v['name']}")):
                aus.append(_h("hoeher", (v["id"], p["datum"]), "info", BEREICH,
                              f"Höher: {v['name']} +{str(p.get('prozent')).replace('.', ',')} %",
                              f"Seit {d(p['datum'])} {eur(p['neu'])} statt {eur(p['alt'])} je Zahlung ({v['zyklus']}) "
                              f"– {eur(mehr)} mehr im Jahr. Bescheid prüfen, falls die Erhöhung nicht angekündigt "
                              "war.", datum=p["datum"], betrag=mehr, vertrag=v["id"]))
                continue
            if v["richtung"] == "einnahme":
                aus.append(_h("erhoehung_ein", (v["id"], p["datum"]), "info", BEREICH,
                              f"Mehr Geld: {v['name']}",
                              f"Seit {d(p['datum'])} kommen {eur(p['neu'])} statt {eur(p['alt'])} "
                              f"({'+' if (p.get('prozent') or 0) >= 0 else ''}"
                              f"{str(p.get('prozent')).replace('.', ',')} %"
                              f", {eur(mehr)} im Jahr).", datum=p["datum"], betrag=mehr, vertrag=v["id"]))
                continue
            aus.append(_h("preiserhoehung", (v["id"], p["datum"]), schwere, BEREICH,
                          f"Teurer: {v['name']} +{str(p.get('prozent')).replace('.', ',')} %",
                          f"Seit {d(p['datum'])} {eur(p['neu'])} statt {eur(p['alt'])} je Zahlung ({v['zyklus']}) – "
                          f"{eur(mehr)} mehr im Jahr. Angebote vergleichen; bei Preiserhöhungen gibt es oft ein "
                          "Sonderkündigungsrecht.", datum=p["datum"], betrag=mehr, vertrag=v["id"],
                          q="sonderkuendigung"))
        # anderes Konto bzw. neues Mandat, gleicher Vertrag (vertraege._nachfolger_zusammen, ab 1.32.0) – statt
        # „Neu erkannt“ für den neuen und „keine Abbuchung mehr“ für den alten Teil
        w = (v.get("kontowechsel") or [None])[-1]
        if w and v["status"] != "beendet" and tage(w["datum"], stand) <= 180 and not v["sparen"]:
            einnahme = v["richtung"] == "einnahme"
            verb = "gutgeschrieben" if einnahme else "abgebucht"
            anderes = w.get("von") != w.get("nach")
            titel = f"{'Anderes Konto' if anderes else 'Neues Lastschrift-Mandat'}: {v['name']}"
            if anderes:
                text = (f"{v['name']} ({eur(v['betrag'])} {v['zyklus']}) wird seit {d(w['datum'])} "
                        f"{'auf' if einnahme else 'vom'} Konto „{w.get('nach')}“ {verb}, bis {d(w['bis'])} "
                        f"{'auf' if einnahme else 'von'} „{w.get('von')}“. Der Vertrag läuft weiter, nur das Konto ist "
                        "neu. Hast du das nicht selbst umgestellt, beim Empfänger nachfragen.")
            else:
                text = (f"{v['name']} ({eur(v['betrag'])} {v['zyklus']}) wird seit {d(w['datum'])} mit einem neuen "
                        f"Lastschrift-Mandat {verb} (Konto „{w.get('nach')}“). Der Vertrag läuft weiter. Hast du "
                        "nichts geändert, beim Empfänger nachfragen.")
            aus.append(_h("kontowechsel", (v["id"], w["datum"]), "info", BEREICH, titel, text, datum=w["datum"],
                          betrag=v["betrag"], vertrag=v["id"]))
        if v["status"] != "beendet" and tage(v["erste"], stand) <= 90 and v["richtung"] == "ausgabe" \
                and not v["sparen"] and v["sicherheit"] != "niedrig":
            aus.append(_h("neu", v["id"], "info", BEREICH, f"Neu erkannt: {v['name']}",
                          f"Seit {d(v['erste'])} {eur(v['betrag'])} {v['zyklus']} ({eur(v['jahresbetrag'])} im Jahr). "
                          "Bewusst abgeschlossen? Probe-Abos laufen oft unbemerkt weiter.", datum=v["erste"],
                          betrag=v["jahresbetrag"], vertrag=v["id"]))
        # Zahlung seit Kurzem nicht mehr da – gekündigt oder ein Problem? (nicht, wenn du ihn als beendet markiert hast)
        if v["status"] == "beendet" and not v.get("gekuendigt") and not v.get("beendet_eigen") \
                and v["sicherheit"] != "niedrig" and v["zyklus_tage"] <= 92 and tage(v["letzte"], stand) <= 120:
            einnahme = v["richtung"] == "einnahme"
            versicherung = "versicher" in text_norm(f"{v['kategorie']} {v['unterkategorie']} {v['name']}")
            aus.append(_h("weg", (v["id"], v["letzte"]), "mittel" if einnahme or versicherung else "info", BEREICH,
                          f"Seit {d(v['letzte'])} keine {'Gutschrift' if einnahme else 'Abbuchung'} mehr: {v['name']}",
                          f"{v['name']} lief {v['zyklus']} über {eur(v['betrag'])} und ist seit {d(v['letzte'])} nicht "
                          "mehr gekommen. Gekündigt oder beendet? Dann „Beendet“ antippen – der Hinweis verschwindet."
                          + (" Bei Versicherungen kann der Schutz entfallen, wenn der Beitrag nicht bezahlt wird."
                             if versicherung and not einnahme else ""),
                          datum=v["letzte"], betrag=v["betrag"], vertrag=v["id"]))
        # als beendet markiert, aber danach wieder gebucht – der Vertrag läuft weiter
        if v.get("beendet_aufgehoben"):
            einnahme = v["richtung"] == "einnahme"
            neu = next((x for x in v.get("verlauf") or [] if x[0] > v["beendet_aufgehoben"]), None) \
                or [v["letzte"], v["betrag"]]
            aus.append(_h("wieder_gebucht", (v["id"], v["beendet_aufgehoben"]), "mittel", BEREICH,
                          f"Wieder {'gutgeschrieben' if einnahme else 'abgebucht'}: {v['name']}",
                          f"Du hattest {v['name']} als beendet markiert (letzte Zahlung "
                          f"{d(v['beendet_aufgehoben'])}). Am {d(neu[0])} kam aber wieder eine Zahlung über "
                          f"{eur(neu[1])} – der Vertrag zählt deshalb wieder als laufend. War das eine letzte "
                          "Abrechnung, „Trotzdem beendet“ antippen.",
                          datum=neu[0], betrag=neu[1], vertrag=v["id"]))
        # gekündigt, aber es wird weiter gebucht
        if v.get("weiter_nach_kuendigung"):
            einnahme = v["richtung"] == "einnahme"
            aus.append(_h("nach_kuendigung", (v["id"], v["gekuendigt"]), "mittel" if einnahme else "hoch", BEREICH,
                          f"Trotz Kündigung {'gutgeschrieben' if einnahme else 'abgebucht'}: {v['name']}",
                          f"{v['name']} ist zum {d(v['gekuendigt'])} gekündigt, am {d(v['letzte'])} wurden aber noch "
                          f"{eur(v['betrag'])} {'gutgeschrieben' if einnahme else 'abgebucht'}. Der Vertrag zählt "
                          "deshalb weiter als laufend. Kündigungsbestätigung prüfen – oder das Datum im Vertrag "
                          "korrigieren.", datum=v["letzte"], betrag=v["betrag"], vertrag=v["id"]))
    # Doppelte Verträge gleicher Art
    nach_art: dict[str, list[dict[str, Any]]] = {}
    for v in aktive:
        if v["status"] == "beendet" or v["richtung"] != "ausgabe":
            continue
        text = text_norm(f"{v['kategorie']} {v['unterkategorie']} {v['name']} {v.get('name_erkannt') or ''}")
        art = next((name for name, muster in EINMAL_JE_HAUSHALT if muster.search(text)), None)
        if art:
            nach_art.setdefault(art, []).append(v)
    for art, liste in nach_art.items():
        namen = {text_norm(v["name"]) for v in liste}
        if len(liste) >= 2 and len(namen) >= 2:
            summe = sum(v["jahresbetrag"] for v in liste)
            aus.append(_h("doppelt_vertrag", tuple(sorted(v["id"] for v in liste)), "info", BEREICH,
                          f"Mehrfach: {art}",
                          "Mehrere laufende Verträge gleicher Art: " + ", ".join(
                              f"{v['name']} ({eur(v['betrag'])} {v['zyklus']})" for v in liste)
                          + f" – zusammen {eur(summe)} im Jahr. Alle nötig?", betrag=summe,
                          vertraege=[v["id"] for v in liste], filter=_vertraege_jahr(liste, stand)))
    # Kleine Abos
    klein = [v for v in aktive if v["status"] != "beendet" and v["richtung"] == "ausgabe" and v["monatsbetrag"] < 25
             and v["sicherheit"] != "niedrig"
             and ABO_KATEGORIEN.search(text_norm(f"{v['kategorie']} {v['unterkategorie']}"))]
    if len(klein) >= 3:
        summe = sum(v["jahresbetrag"] for v in klein)
        aus.append(_h("abos", len(klein), "info", BEREICH, f"{len(klein)} kleine Abos: {eur(summe)} im Jahr",
                      "Kleinbeträge summieren sich: " + ", ".join(f"{v['name']} {eur(v['betrag'])}" for v in
                                                                 sorted(klein, key=lambda v: -v["jahresbetrag"])[:8])
                      + ". Welche werden wirklich genutzt?", betrag=summe, vertraege=[v["id"] for v in klein],
                      filter=_vertraege_jahr(klein, stand)))
    return aus


def gebuehren(buchungen: list[dict[str, Any]], stand: str) -> list[dict[str, Any]]:
    von = plus_tage(stand, -365)
    je: dict[str, float] = {}
    dispo = 0.0
    ausland = 0.0
    for b in buchungen:
        betrag = b.get("_gebuehr_betrag") or 0.0
        if b["datum"] < von or not betrag or b.get("split") in ("Teilbuchung", "Restbetrag"):
            continue
        je[b["konto"]] = je.get(b["konto"], 0.0) + betrag
        t = text_norm(f"{b.get('gegenpartei')} {b.get('zweck')}")
        if re.search(r"sollzins|dispo|ueberziehung", t):
            dispo += betrag
        if re.search(r"auslandseinsatz|fremdwaehrung", t):
            ausland += betrag
    summe = sum(je.values())
    if summe < 10:
        return []
    teile = ", ".join(f"{k}: {eur(v)}" for k, v in sorted(je.items(), key=lambda x: -x[1]))
    text = f"Bankentgelte und Zinsen der letzten 12 Monate: {teile}."
    if dispo > 0:
        text += f" Davon Dispo-/Sollzinsen {eur(dispo)} – Rücklage auf dem Konto spart diese Zinsen."
    if ausland > 0:
        text += f" Auslandseinsatzentgelte {eur(ausland)}."
    text += " Ein Vergleich der Kontomodelle kann sich lohnen."
    return [_h("gebuehren", stand[:4], "mittel" if summe >= 60 or dispo > 0 else "info", "Vorschlag",
               f"Bankgebühren: {eur(summe)} in 12 Monaten", text, betrag=r2(summe),
               # Buchungen mit Entgelt oder Zinsen – bei Abhebungen mit Entgelt die ganze Abhebung
               filter={"gebuehren": True, "von": von, "bis": stand})]


def konto_hinweise(konten: list[dict[str, Any]], monate: list[dict[str, Any]], puffer: float, stand: str,
                   prognose: dict[str, Any] | None) -> list[dict[str, Any]]:
    aus = []
    for k in konten:
        if k.get("negativ_tage") and k["typ"] == "Girokonto":
            aus.append(_h("minus", (k["name"], stand[:7]), "mittel", "Konten",
                          f"Im Minus: {k['name']} an {k['negativ_tage']} Tagen",
                          f"In den letzten 12 Monaten lag das Konto an {k['negativ_tage']} Tagen im Minus, am tiefsten "
                          f"am {d(k.get('min_datum'))} mit {eur(k.get('min_12m'))}. Dispozinsen sind teuer – "
                          "ein Puffer "
                          "oder ein früherer Übertrag vom Tagesgeld hilft.", konto=k["name"], betrag=k.get("min_12m"),
                          # die 30 Tage bis zum tiefsten Stand: was das Konto so weit ins Minus zog
                          filter={"konto": k["name"], "von": plus_tage(k["min_datum"], -30), "bis": k["min_datum"]}
                          if k.get("min_datum") else {"konto": k["name"], "von": plus_tage(stand, -365), "bis": stand}))
    if prognose and prognose["tiefpunkt"]["saldo"] < puffer:
        tief = prognose["tiefpunkt"]
        schwere = "hoch" if tief["saldo"] < 0 else "mittel"
        aus.append(_h("prognose", (tief["datum"][:7], schwere), schwere, "Konten",
                      f"Kontostand wird knapp: {eur(tief['saldo'])} am {d(tief['datum'])}",
                      f"Nach den regelmäßigen Buchungen und den üblichen Ausgaben sinkt der Stand der Girokonten bis "
                      f"{d(tief['datum'])} auf etwa {eur(tief['saldo'])} (Puffer: {eur(puffer)}). Rechtzeitig "
                      "umbuchen oder Ausgaben verschieben.", datum=tief["datum"], betrag=tief["saldo"]))
    ausgaben = [m["ausgaben"] for m in monate if not m.get("laufend")][-12:]
    if ausgaben and konten:
        je_monat = sum(ausgaben) / len(ausgaben)
        liquide = sum(k["kontostand"] for k in konten if k.get("kontostand") is not None and k["typ"] in LIQUIDE)
        giro = sum(k["kontostand"] for k in konten if k.get("kontostand") is not None and k["typ"] == "Girokonto")
        if je_monat > 0:
            reicht = liquide / je_monat
            if reicht < wissen.NOTGROSCHEN_MONATE[0]:
                aus.append(_h("notgroschen", stand[:7], "mittel", "Vorschlag",
                              f"Rücklage reicht {str(round(reicht, 1)).replace('.', ',')} Monate",
                              f"Auf Giro-, Tagesgeld- und PayPal-Konten liegen {eur(liquide)} – bei Ausgaben von "
                              f"{eur(je_monat)} im Monat. Als Faustregel gelten zwei bis drei Netto-Monatsgehälter "
                              "als Notgroschen.", betrag=r2(liquide), q="notgroschen"))
            elif giro > je_monat * 6:
                aus.append(_h("giro_viel", stand[:7], "info", "Vorschlag",
                              f"Viel Geld auf dem Girokonto: {eur(giro)}",
                              f"Das sind gut {int(giro // je_monat)} Monatsausgaben. Was nicht kurzfristig gebraucht "
                              "wird, könnte auf ein Tagesgeldkonto mit Zinsen.", betrag=r2(giro), q="notgroschen"))
    return aus


def ausreisser(kat: dict[str, Any], buchungen: list[dict[str, Any]], stand: str) -> list[dict[str, Any]]:
    aus = []
    vm = monat_plus(monat(stand), -1)
    vm_ende = plus_tage(f"{monat_plus(vm, 1)}-01", -1)
    for t in kat.get("trend") or []:
        if t["abweichung"] is not None and t["abweichung"] >= 0.5 and t["letzter_monat"] - t["schnitt"] >= 100:
            # Buchungen dazu: die Kategorie im Monat, so gezählt wie im Trend (ohne Umbuchungen, Teile statt
            # aufgeteiltem Original) – Abbuchungen minus Gutschriften ergeben genau den Betrag des Hinweises
            aus.append(_h("ausreisser", (t["name"], vm), "info", "Ausgaben",
                          f"Mehr als sonst: {t['name']} im {monatsname(vm)}",
                          f"{eur(t['letzter_monat'])} statt üblich {eur(t['schnitt'])} im Monat "
                          f"(+{prozent(t['abweichung'])}).", datum=f"{vm}-28", betrag=t["letzter_monat"],
                          filter={"kategorie": t["name"], "von": f"{vm}-01", "bis": vm_ende, "auswertung": True}))
    # einzelne große Ausgaben der letzten 45 Tage
    von = plus_tage(stand, -45)
    werte = sorted(-b["betrag"] for b in buchungen if b["betrag"] < 0 and not b.get("_umbuchung")
                   and plus_tage(stand, -365) <= b["datum"])
    grenze = max(500.0, werte[int(len(werte) * 0.98)] if len(werte) >= 50 else 500.0)
    for b in buchungen:
        if b["datum"] >= von and b["betrag"] < -grenze and not b.get("_umbuchung") and not b.get("_vertrag"):
            f = fluss(b)
            if not f or f[0] != "ausgabe":
                continue
            aus.append(_h("gross", b["uid"], "info", "Ausgaben", f"Große Ausgabe: {eur(-b['betrag'])}",
                          f"{b.get('_name')} am {d(b['datum'])} ({b.get('_haupt')}).", datum=b["datum"],
                          betrag=-b["betrag"], buchungen=[b["uid"]], filter={"ids": [b["uid"]]}))
    return aus[-8:]


def export_alt(stand: str | None, heute: str, ablage: str) -> list[dict[str, Any]]:
    if not stand:
        return [_h("kein_export", "start", "hoch", "Import", "Noch kein Finanzguru-Export",
                   f"Bitte den Export aus der Finanzguru-App ablegen: {ablage}.")]
    alter = tage(stand, heute)
    if alter <= 35:
        return []
    return [_h("export_alt", stand, "mittel" if alter > 60 else "info", "Import",
               f"Export ist {alter} Tage alt",
               f"Der letzte Finanzguru-Export ist vom {d(stand)}. Für aktuelle Zahlen einen neuen Export "
               f"ablegen: {ablage}.",
               datum=stand)]


def _abgleich_grund(v: dict[str, Any]) -> str:
    """Kurz und ohne Fachwörter: Warum hat nur einer der beiden diesen Vertrag? (ab 1.62.0)"""
    n = v.get("anzahl") or 0
    if v.get("regelbuchung"):
        return f"regelmäßige Buchung mit wechselndem Betrag, {n} Zahlungen"
    if v["quelle"] == "finanzguru":
        if n == 1:
            return "bisher erst eine Zahlung – einen Takt kann ich daraus nicht ablesen, Finanzguru kennt den Anbieter"
        if v.get("variabel"):
            return f"{n} Zahlungen mit sehr verschiedenen Beträgen"
        return f"{n} Zahlungen, aber nicht regelmäßig genug für meine Erkennung"
    if v.get("umbuchung"):
        return "Umbuchung zwischen eigenen Konten, kein Vertrag"
    if "gebuehr" in text_norm(v.get("unterkategorie")):
        return "regelmäßige Bankgebühr"
    return f"{n} Zahlungen in festem Takt"


def finanzguru_abgleich(vertraege: list[dict[str, Any]]) -> dict[str, Any]:
    """Wer erkennt welchen laufenden Vertrag? Nur zur Information – Fragen dazu stellt ``vertrag_fraglich``. ``frage`` =
    zu diesem Eintrag gibt es den Hinweis „Regelmäßig oder Einzelfall?“."""
    laufend = [v for v in vertraege if v["status"] != "beendet" and not v.get("ignoriert")]

    def zeilen(quelle: str) -> list[dict[str, Any]]:
        return [{"id": v["id"], "name": v["name"], "betrag": v["betrag"], "zyklus": v["zyklus"],
                 "richtung": v["richtung"], "grund": _abgleich_grund(v),
                 **({"frage": f"vertrag_fraglich:{kurz_id(v['id'], laenge=8)}"} if fraglich(v) else {})}
                for v in sorted((v for v in laufend if v["quelle"] == quelle), key=lambda v: text_norm(v["name"]))[:60]]

    return {"nur_pebs": zeilen("peBs"), "nur_finanzguru": zeilen("finanzguru"),
            "beide": sum(1 for v in laufend if v["quelle"] == "beide")}


def antworten_anwenden(hinweise: list[dict[str, Any]], antworten: dict[str, dict[str, Any]], heute: str) -> None:
    """Antworten an die Hinweise hängen (ab 1.47.0 mit den Zuständen von „Zu tun“, ``hinweise.stand``): ``antwort`` =
    was die Karte zeigt (status, spaeter, wieder, zeit, von, notiz, verbund), ``offen`` = steht unter den offenen –
    auch „zu prüfen“, „zu klären“ und „wartet auf Antwort“; zurückgestellte bis zu ihrem Tag nicht."""
    for h in hinweise:
        a = antworten.get(h["id"])
        st = hs.stand(a, heute)
        h["offen"] = st["offen"]
        if a:
            h["antwort"] = st


def antworten_neu_anwenden(hinweise: list[dict[str, Any]], antworten: dict[str, dict[str, Any]],
                           heute: str) -> list[dict[str, Any]]:
    """Antworten auf die Hinweise des letzten Ergebnisses übernehmen, ohne neu auszuwerten (ab 1.33.0): alte Antworten
    weg, die gespeicherten anwenden, neu sortieren – wie in gesamt.berechnen, nur für die Hinweise."""
    for h in hinweise:
        h.pop("antwort", None)
    antworten_anwenden(hinweise, antworten, heute)
    return sortieren(hinweise)


def gleiche_offene(hinweise: list[dict[str, Any]], hid: str) -> list[dict[str, Any]]:
    """Der offene Hinweis hid und die offenen Hinweise derselben Art mit genau demselben Titel – dieselbe Sache, etwa
    zwei Jahresabos beim selben Händler, die beide gleich teurer wurden. Leer, wenn hid nicht (mehr) offen ist."""
    h = next((x for x in hinweise if x.get("id") == hid), None)
    if h is None or not h.get("offen", True):
        return []
    return [h] + [x for x in hinweise if x is not h and x.get("offen", True) and x.get("art") == h.get("art")
                  and x.get("titel") == h.get("titel")]


SCHWERE = {"hoch": 0, "mittel": 1, "info": 2}


def sortieren(hinweise: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(hinweise, key=lambda h: (not h.get("offen", True), SCHWERE.get(h["schwere"], 3),
                                           -(abs(h.get("betrag") or 0))))


def zweck_unklar(buchungen: list[dict[str, Any]], stand: str) -> list[dict[str, Any]]:
    """Ab 1.43.0: je Monat (laufender und voriger) ein Hinweis mit den Buchungen, deren Zweck sich nicht finden ließ."""
    aus = []
    for m in (monat(stand), monat_plus(monat(stand), -1)):
        liste = [b for b in buchungen if b["datum"][:7] == m and not b.get("_bon_teil") and not b.get("_umbuchung")
                 and (b.get("_zweck_fund") or {}).get("art") == "unklar"]
        if not liste:
            continue
        liste.sort(key=lambda b: (-abs(b["betrag"]), b["uid"]))
        namen = ", ".join(f"{b.get('_paypal_fuer') or b.get('_name') or b.get('gegenpartei') or 'ohne Namen'} "
                          f"({eur(abs(b['betrag']))})" for b in liste[:4])
        aus.append(_h("zweck_unklar", m, "info", "Prüfung",
                      f"Zweck unklar: {len(liste)} {'Buchung' if len(liste) == 1 else 'Buchungen'} im {monatsname(m)}",
                      f"Weder die Bank noch ein Beleg sagt, wofür {'sie war' if len(liste) == 1 else 'sie waren'}: {namen}"
                      f"{' und weitere' if len(liste) > 4 else ''}. Weißt du es, trag es bei der Buchung unter „Notiz“ ein – "
                      "dann steht es dort als Zweck.",
                      datum=max(b["datum"] for b in liste), filter={"ids": [b["uid"] for b in liste]}))
    return aus
