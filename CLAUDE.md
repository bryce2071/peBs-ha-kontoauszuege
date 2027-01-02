# Hinweise für Claude

**Erster Schritt bei jeder Änderung** (Regel des Nutzers vom 2.1.2027): die Prüfliste durchgehen – `docs/pruefliste.md` im Repo
peBs-ha-assistent. Sind alle festen Regeln in dieser Karte enthalten und richtig umgesetzt, und stimmen die Hilfetexte hinter dem
Fragezeichen noch? Was fehlt oder falsch ist, gleich mit ändern und ihm danach sagen. Schnellprüfung (zeigt nur Abweichungen):
`python werkzeuge/karten_pruefen.py <Repo-Ordner>` im Repo peBs-ha-assistent.

## Versionsnummern und Releases

- Umbenannt am 28.12.2026: Das Repo hieß bis dahin `peBs-kontoauszuege`. GitHub leitet alte Adressen weiter; der Marketplace
  behält in Home Assistant Ordner, Domain und Karten-Adresse unverändert – dort heißt also nichts neu.
- Jede Änderung an `custom_components/` bekommt eine neue Versionsnummer `x.y.z`: Fehlerbehebung → z, neue Funktion → y, große Umstellung → x.
- Die Nummer steht an diesen Stellen und muss überall gleich sein (der Test `tests/test_paket.py` prüft das):
  - `custom_components/pebs_kontoauszuege/manifest.json` („version“)
  - `custom_components/pebs_kontoauszuege/const.py` (`VERSION`)
  - `custom_components/pebs_kontoauszuege/frontend/pebs-kontoauszuege-karte.js` (`VERSION`)
- Nach dem Push auf `main` legt die Action „Release“ (`.github/workflows/release.yml`) Tag und GitHub-Release mit dieser Nummer an (ohne „v“, z. B. `1.0.0`). Die Commit-Texte seit dem letzten Release werden zu den Release-Notes – deshalb als Betreff „x.y.z: Was ist neu“ und darunter kurz auf Deutsch, was sich ändert.
- Ohne neue Nummer gibt es kein Release, und der Marketplace in Home Assistant bietet kein Update an. Tags und Releases nicht von Hand anlegen oder verschieben.
- In Home Assistant installieren: warten, bis GitHub das Release zeigt (`git ls-remote --tags origin`), dann im Marketplace `update_information` und `download` für dieses Repo, danach den Neustart eintragen: Neustart nur über die Neustart-Zentrale (`pebs_logs_auswertung.neustart`, siehe CLAUDE.md in peBs-ha-logs-auswertung) – nie selbst neu starten.
- Pushen andere Sitzungen gleichzeitig (so am 09.12.2026): vor dem Push `git fetch`, auf `origin/main` neu aufsetzen und die eigene Nummer über das neueste Release hinaus erhöhen – eine Nummer, die nicht höher als das letzte Release ist, lehnt die Action ab. Antwortet die MCP-Verbindung zu Home Assistant mit „Bad Gateway“, startet Home Assistant meist gerade neu: ein bis zwei Minuten warten, mit `ha_get_hacs_info` nachsehen, was schon installiert ist, erst dann wiederholen.

## Erklärungen in der Karte

- Jede neue oder geänderte Funktion auch in den zugeklappten Erklärungen der Karte beschreiben – „Wichtig zu wissen“ (`_hilfeAllgemein`, vor den Tabs) und „So funktioniert's“ des betroffenen Tabs (`_hilfeTab`) –, damit man sie später nachlesen kann.
- Auf jeder beteiligten Seite: Nutzt eine Funktion eine andere peBs-Integration (z. B. Bestellliste, Google Play, Einkäufe, peBs Assistent), auch dort in deren Karte erklären.
- Baustein `_hilfe(key, titel, punkte, nachsatz)`: `<details class="pebs-hilfe" data-hilfe="…">`, leere Punkte fallen weg; Aufgeklapptes bleibt beim Neuzeichnen offen (`_hilfeOffen`). Eingebaut am 7.12.2026 (1.2.0).

## Datenschutz

- Das Repo ist öffentlich: keine echten Kontonummern, IBANs, Beträge, Namen, Händler aus echten Exporten oder Buchungstexte in Code, Tests oder Commits. Tests nutzen den erfundenen Haushalt in `tests/beispiel.py` (Musterstadt, Musterdorf).
- Die Integration liest nur (WebDAV PROPFIND/GET) und speichert keine Zugangsdaten. IBANs werden nie gespeichert, nur `finanzguru.kennung()` (Prüfsumme).
- Diagnose ohne Buchungstexte, Beträge, Kontonamen und Ordnerpfade.

## Aufbau

- Reine Logik ohne Home Assistant (testbar mit `python -m pytest tests`): `finanzguru.py` (Excel lesen – gleiche Datei wie in Strom & Wasser und Versicherungen, dort beim nächsten Release mitziehen), `buchungen.py` (zusammenführen ohne Doppelte, Suche, Monatsauszug, Kontostand-Kette), `kategorien.py` (Kategorie, Händler, Umbuchung, Steuer-Art), `bestellungen.py` (Abgleich mit peBs Bestellliste: Amazon & Co. → Bestellung → Kategorie aus der Warengruppe), `vertraege.py` (wiederkehrende Buchungen → Verträge), `auswertung.py` (Monate, Jahre, Kategorien, Konten, Prognose, Steuer, Erstattungen), `pruefungen.py` (Hinweise mit fester ID), `gesamt.py` (alles zusammen), `wissen.py` (Steuerwerte und Richtwerte mit Quelle und Stand), `hilfen.py`.
- Home-Assistant-Teil: `koordinator.py` (Ordner prüfen, Import, Speicher, Auswertung, Eingaben), `quellen.py` (WebDAV), `config_flow.py`, `sensor.py`, `button.py`, `calendar.py`, `diagnostics.py`, Karte in `frontend/`.
- Die Karte bekommt das Ergebnis von `gesamt.berechnen` über den Dienst `daten`; Buchungen holt sie seitenweise über `buchungen`. Neue Felder in der Karte mit `?.`/`ok()` absichern.
- Teil `kategorien_namen` von `daten` (`gesamt.berechnen`: alle Kategorien als „Haupt/Unter“, Namen können Kommas
  enthalten) liest peBs Kostenaufstellung: welche Kategorien sie an Buchungen holt und ab Kostenaufstellung 1.4.0 die
  Vorschläge beim Tippen im Feld „Kategorien aus dem Konto“ einer Gruppe. Ändern sich Name oder Aufbau des Teils, dort
  mitziehen (`quellen.konto_holen`, `Kern.konto_namen`).
- Hinweise (`pruefungen.py`) mit `filter` (Felder wie im Dienst `buchungen`, z. B. `kategorie`, `konto`, `von`, `bis`,
  `auswertung`, `ids`, `vertraege`, `gebuehren`, `suche`) zeigen in der Karte „Buchungen“ (`_a_hinweisbuchungen`,
  Zeitraum „eigen“ aus `von`/`bis`, Marke „Hinweis: …“); Vertragshinweise nutzen `vertrag`. Ab 1.18 haben alle
  Hinweisarten, die auf Buchungen beruhen, einen; ohne bleiben nur prognose, notgroschen, giro_viel und die
  Export-Hinweise (Test `test_weitere_hinweise_mit_buchungen`). Eine neue Hinweisart mit Buchungen bekommt einen
  `filter`, der genau sie findet – bei Beträgen mit Test „Summe der Treffer = Betrag des Hinweises“.
  Je Art (1.15.0–1.18.1, Wunsch des Nutzers: „Hierzu benötige ich schon die Buchungen“): „Mehr als sonst“ = Kategorie
  im Monat mit `auswertung` (wie `auswertung.fluss`: ohne Umbuchungen, Teile statt aufgeteiltem Original – Abbuchungen
  minus Gutschriften = Betrag des Hinweises); „Doppelt abgebucht?“ und „Große Ausgabe“ = `ids` (bis 1.14 suchte die
  Karte nach dem Titeltext und fand nichts); Rücklastschrift = `suche` nach dem Namen (`_suchtext`, ohne Wörter mit
  „-“ vorn); Lücke = `konto` vom letzten passenden Tag bis zur Lücke; Im Minus = `konto`, 30 Tage bis `min_datum`
  (tiefster Stand); Bankgebühren = `gebuehren` (Buchungen mit `_gebuehr_betrag` und `echt`, Abhebungen mit Entgelt
  ganz in der Liste; die Antwort hat dann `summe_gebuehren` = Betrag des Hinweises, in der Karte die Kachel „Entgelte
  und Zinsen“ statt „Gutschriften“); kleine Abos und Mehrfach = `vertraege`, 12 Monate (`_vertraege_jahr`; der Hinweis
  rechnet mit dem heutigen Preis, die Summe kann abweichen). Aus einem Hinweis zeigen die Kacheln Cent (`nk`), ein
  ganzer Monat heißt im Zeitraum „November 2026“ (`zeitraumText`); leere `ids`/`vertraege` = keine Treffer. Tests:
  `test_mehr_als_sonst_zeigt_die_buchungen_des_monats`, `test_hinweise_mit_genau_ihren_buchungen`,
  `test_im_minus_zeigt_das_konto_im_jahr`; Erklärung je Art zugeklappt im Tab „Prüfungen“ unter „So funktioniert's“.
- Eingang des peBs Assistenten: `ablage()` liest dessen Optionen (`import_ordner`, `ordner_beobachten`; `hilfen.assistent_eingang`) und zeigt den Ordner als Ablage – der Assistent legt erkannte Exporte in den Ordner aus `ablage.ordner` und ruft `importieren` auf. Ändern sich diese Optionen im Assistenten, hier mitziehen. Der Dienst `daten` liefert `status` und `ablage` live (nicht aus dem Ergebnis der letzten Auswertung).
- Finanzguru-Ordner ab 1.13.0 (`koordinator._ordner`): eingetragen; sonst aus peBs Ordnerstruktur (`ablageorte.py`,
  gleiche Datei in Versicherungen, Krankenkassenleistungen und Strom & Wasser – dort mitziehen; Thema
  `const.ORDNER_THEMEN`, gemeinsame Bereiche zuerst), aber nur dort, wo `quellen.finanzguru_in` einen Unterordner mit
  „finanzguru“ oder einen Export findet; sonst der gesuchte (`finanzguru_suchen`); gibt es nirgends einen, wird der
  Konten-Ordner die Ablage (`daten["ordner"]["quelle"] = "ordnerstruktur"`, in `ablage()` als `quelle`).
- Buchungstext (ab 1.31.0): `buchungen.kurz` gibt `mandatsreferenz`, `glaeubiger_id`, `eref` nur, wenn vorhanden
  (`sepa_angaben`: IBANs verdeckt, Platzhalter wie „NOTPROVIDED“ weg; `mandat` bleibt bool für andere Integrationen).
  Karte (ab 1.42.0): `_empfaengerZeile` (fett; bei PayPal `empfaenger` · für `paypal_fuer`, bei Eingang „Absender“) und
  darunter `_zweckZeile` (farbig, fehlt er: rot) – immer, auf- und zugeklappt, ab 1.45.1 immer ganz (`.zt`/`.bankt` ohne
  `line-clamp`, vorher drei bzw. eine Zeile – Wunsch des Nutzers: „ganzer Text“, nicht wieder kürzen); `zweckTeile` trennt technische Nummern ab
  (grau dahinter, nichts geht verloren), auch in den Details unter Hinweisen. `_sepaTeile` im Detail,
  in `_buchungText` (Kopieren) und als letzte drei CSV-Spalten. Test: `tests/test_buchungstext.py`.
- Claude hakt ab (ab 1.33.0, peBs Assistent ab 1.68.0): Dienst `eintrag_erledigt` (`koordinator.async_eintrag_erledigt`;
  ziel `hinweis:<id>`, auftrag, grund, antwort, rueckgaengig, ziele → ok, text, ziele) hakt den Hinweis und die offenen
  gleicher Art mit genau demselben Titel ab (`pruefungen.gleiche_offene`) – Antwort mit `von: "claude"` und `auftrag` in
  `daten["antworten"]`; zurückgenommen wird nur, solange `von`/`auftrag` passen. Antworten wirken ohne Auswertung
  (`_antworten_uebernehmen` → `pruefungen.antworten_neu_anwenden` unter `_sperre`, dazu `kennzahlen.hinweise_offen`,
  danach `SIGNAL_NEU` und `VERBUND_EREIGNIS` wie nach einer Auswertung; ohne Ergebnis `async_berechnen`) – auch der Dienst
  `antwort` und `verbund_status` (vorher wartete „Erledigt“ eine ganze Auswertung). Abhaken und Zurücknehmen durch Claude
  melden jeden geänderten Hinweis wie eigene Antworten an die Zentrale (`_verbund_melden`). Karte:
  `_hinweisWg` gibt offenen Hinweisen `erledigen` (domain, ziel, was) an den Baustein, Marke „erledigt · von Claude“
  (`_hinweisHtml`), Hilfe in „Wichtig zu wissen“ und im Tab „Prüfungen“. Baustein „Weitergeben“: Knopf „Antworten“ unter
  der letzten Antwort (`fragenFormular(karte, k, auf)`, das Feld steht in `fragenHtml` unter der Antwort, Dienst `frage`
  mit `antwort_auf`), `erledigen` an `frage`, `erledigtHtml`/`erledigtZurueck` – gleich in peBs Assistent 1.68.0 und seit
  20.12.2026 in allen peBs-Karten mit diesem Baustein (nur hier mit `erledigen`); Versicherungen (ab 1.26.0) und
  Hausanalyse (ab 1.18.0) haben eigene Rückfragen mit eigenem „Antworten“. Ändern sich Dienst, Felder oder Antwort, im Assistenten (`kern._eintrag_erledigen`)
  mitziehen. Test: `test_gleiche_offene_hinweise_und_antworten_ohne_auswertung`.
- Auszug für alle Konten (ab 1.37.0): `buchungen.auszug_alle` (Dienst `auszug` ohne `konto`, Antwort `konto` „“) – Zeilen je
  Konto aus `auszug`, nach Tag gemischt, `stand` = Stand des jeweiligen Kontos; Summen ohne Umbuchungen. Karte:
  `_auszugKonto` „“ = alle (ab 1.51.0 Vorgabe beim Öffnen, Wunsch des Nutzers; vorher das erste Konto), Monate aus `_auszugMonate`, Konto als Marke
  (`_buchungZeile(b, mitStand, mitKonto)`). Test: `test_auszug_alle_konten`.
- Andere Integrationen nutzen `pebs_kontoauszuege.buchungen` (Suche, Zeitraum, Richtung, Betrag, `empfaenger`, `beleg`, `bestellung`, `ids`, `vertraege`, `gebuehren`, `auswertung`, `kennung`) mit `return_response`.
- Wer `buchungen`/`daten` von außen nutzt (Abgleich seit 7.12.2026; Felder und Antwort nicht ändern, ohne dort
  mitzuziehen): peBs Bestellliste (Karte, Erstattungen bei Storno/Rücksendung: `suche`, `von`, `pro_seite`, `seite`,
  `umbuchungen`, dazu `daten` → `kennzahlen.von`/`stand`), peBs Leasingrechner (`kern.async_konto_laden`: Raten des
  Leasinggebers, hört auf das Ereignis `pebs_kontoauszuege_import`), peBs Fahrtenbuch (`konto.py`, Tankzahlungen).
- Suche über Wortgrenzen (ab 1.0.2): `buchungen._passt` vergleicht jedes Suchwort auch mit dem Text ohne Leerzeichen
  („mediamarkt“ findet „Media Markt“). Das macht die Suche breiter (auch „arval“ in „Tar Vala“) – wer damit eine
  Gegenpartei zuordnet, prüft selbst auf Wortanfänge (so Bestellliste und Leasingrechner).
- Schnellere Suche (ab 1.52.3, Anlass 29.12.2026: Die Stillstand-Messung in peBs Logs-Auswertung zeigte je 5–6 Sekunden am Stück in
  `_passt`): `such_texte`/`empfaenger_texte` merken den Suchtext an der Buchung (`_such`, `_such_name`); er gilt, solange
  dieselbe Liste `_belege` daran hängt. Wer nach der Auswertung noch etwas an `vorbereitet` ändert, das die Suche findet,
  muss `_such` entfernen. Neue Suchfelder in `such_texte` ergänzen. `suchen`, `auszug` und `verbund.suchen` laufen im
  Hintergrund-Thread (`async_suchen`, `async_auszug`, `async_verbund_suchen`) – sie dürfen an Buchungen nichts ändern außer
  diesen beiden Feldern. Test: `test_suchtext_wird_gemerkt_und_gilt_nur_fuer_dieselben_belege`.
- Einträge pro Seite (ab 1.1.0, Wunsch vom 7.12.2026): Auswahl `PRO_SEITE_AUSWAHL` unter der Buchungsliste (`_seitenHtml`,
  `data-proseite`, dazu « und » für erste und letzte Seite); `_proSeiteJetzt` gilt nur in der geöffneten Ansicht,
  „Als Standard speichern“ (`_a_proseitespeichern`) ruft den Dienst `einstellungen` (`pro_seite` 5–500) – gespeichert in
  `daten["einstellungen"]` des Speichers, damit auf allen Geräten gleich; der Dienst `daten` liefert den Teil
  `einstellungen` (Vorgabe `PRO_SEITE_STANDARD` = 50). Weitere Ansicht-Einstellungen dort ergänzen, nicht im Browser.
- Doppelte Abbuchung (ab 1.0.3, genauer ab 1.61.1, `pruefungen.doppelte`): gleiche Abbuchung binnen 2 Tagen; mit gleichem
  Text samt Nummer (`_referenz`: mindestens 5 Ziffern) bis 19 Tage (`MONAT_AB` = 20); nur mit ausdrücklich genannter,
  gleicher Rechnungsnummer (`_rechnungsnummer`: „Rechnung …“, „RG-Nr. …“, „Invoice …“) bis 45 Tage – nicht, wenn diese
  Nummer in mindestens drei Abbuchungen mit Monatsabstand steht (`_dauernummer`). Anlass 1.61.1 (Nutzer, 2.1.2027): zwei
  Monatsabschläge eines neuen Stromvertrags (25.11. und 28.12., gleiche Kundennummer) galten als doppelt, weil jede Zahl ab
  5 Ziffern als Rechnungsnummer zählte; ein Vertrag ist erst ab drei Zahlungen erkannt und half daher nicht. Merksatz:
  gleiche Kunden-, Vertrags- oder Mandatsnummer in verschiedenen Monaten ist nie ein Beleg für „doppelt“. Kommt binnen 60 Tagen
  eine Gutschrift desselben Händlers mit gleichem Betrag, kein Hinweis; `frist` = zweite Abbuchung + 56 Tage
  (SEPA-Rückgabe), Schwere „hoch“, solange die Frist läuft. Anlass: doppelt eingezogene Leasingrate (Nov. 2026).
- Zusätzliche Abbuchung im Vertrag (ab 1.0.3): `vertraege._ohne_zusatz` nimmt einzelne Buchungen kurz nach der vorigen
  (unter 35 % des üblichen Abstands, höchstens 15 % der Reihe) aus der Zykluserkennung – vorher verhinderte eine doppelte
  Abbuchung den ganzen Vertrag; sie gehören trotzdem zum Vertrag (`uids`, `summe`) und stehen in `zusatz`
  (Karte: „Zusätzlich abgebucht (nicht im Zyklus)“).
- Gewinnsparen (ab 1.0.2): `kategorien.GEWINNSPAREN` – Lose der eigenen Bank zählen als „Sparen/Gewinnsparen“, nie als
  Bankgebühr (`ist_gebuehr`), auch wenn Finanzguru sie als Gebühr führt.
- „Nächste Abbuchung“/„Nächste Gutschrift“ (ab 1.0.2) nur aus laufenden Verträgen (Status „aktiv“, keine Umbuchung),
  nicht aus überfälligen. Der Kalender „Zahlungen“ legt nur die Termine an,
  die gebraucht werden (ab 1.52.2; `CalendarEvent` prüft jeden Termin, alle auf einmal hielten Home Assistant rund eine
  halbe Sekunde an) – nie die ganze Liste umwandeln.
- `finanzguru.py` ist dieselbe Datei wie in Strom & Wasser und Versicherungen (seit 7.12.2026 überall mit
  `ohne_iban`); Stand 27.12.2026 weicht Versicherungen ab: dort liefert `krypto_zahlungen` zusätzlich `umbuchung` –
  beim Kopieren in beide Richtungen erhalten.
- Kennung prüfen (ab 1.49.0, für den GiroCode im peBs Assistenten): Feld `kennung` im Dienst `buchungen` =
  `finanzguru.kennung(IBAN)` (Schema nimmt nur 12 Hex-Zeichen – nie eine IBAN). Filtert nichts, sondern hängt
  `kennung` an die Antwort (`buchungen.kennung_pruefen` über die Treffer samt Umbuchungen): `gleich`/`gleich_zuletzt`
  (Gegen-IBAN = diese), `ueberwiesen_anders`/`anders_zuletzt` (eigene Überweisungen und Daueraufträge an eine andere
  IBAN – Lastschriften nicht, Firmen ziehen oft von einem anderen Konto ein; der Assistent fragt mit `empfaenger` und
  `richtung: aus`), `eigenes_konto` (über alle Buchungen). `kurz` gibt weiter keine Kennungen heraus. Der Assistent
  bildet die Kennung in `girocode.kennung` nach – ändert sich `finanzguru.kennung`, dort mitziehen. Test:
  `test_kennung_pruefen` in `tests/test_suche.py`.
- Eigener Zeitraum (ab 1.30.0): In der Karte ist „Eigener Zeitraum …“ (`zeitraum: "eigen"`) immer wählbar; darunter
  `_eigenHtml` mit Von/Bis (vorbelegt aus `_zeitraumGrenzen` des bisherigen Zeitraums), Betrag ± Abweichung
  (`betragLesen`, deutsches Format → `min`/`max` mit halbem Cent Spiel, `_eigenFilter`) und Empfänger. Betrag und
  Empfänger gelten nur bei „eigen“ und bleiben bis „Filter zurücksetzen“ gemerkt. `empfaenger` im Dienst: Wörter wie
  `suchwoerter`, nur in `buchungen.empfaenger_text` (Gegenpartei, `_name_eigen`, `_name`, `_empfaenger`,
  `_paypal_fuer` – nicht der Zweck). Vorschläge: Teil `empfaenger_namen` von `daten` (`buchungen.empfaenger_namen`,
  häufigste zuerst, höchstens `EMPFAENGER_NAMEN_MAX`). Tests: `tests/test_suche.py`.
- Suche und Summen (ab 1.19.1, `buchungen.suchen`): `suchwoerter` – kurze Wörter (bis `KURZ_WORT` Zeichen, ohne
  Ziffern) nur am Wortanfang (davor kein Buchstabe; Ziffern trennen, weil Kartenzahlungen Wörter an Nummern kleben),
  `*wort` überall, lange Wörter und Zahlen wie früher überall bzw. ohne Leerzeichen. `summe_aus`/`summe_ein`/`saldo`/
  `kategorien` zählen jede Zahlung einmal: ohne Umbuchungen (Anzahl und Summe je Richtung in `umbuchungen`, die Karte
  zeigt sie unter den Kacheln) und ohne das aufgeteilte Original, wenn Teile davon (`original_id`) unter den Treffern
  sind. Tests: `tests/test_suche.py`.
- Farben der Beträge (ab 1.21.0/1.22.0, Wunsch des Nutzers): `betragFarbe(v)` – Gutschrift `plus` (grün), Abbuchung
  ab `ABBUCHUNG_ORANGE` (100 €) Klasse `orange` (`ORANGE` = #ef6c00, bewusst dunkler als `--warning-color`, damit es
  auf Weiß lesbar bleibt), ab `ABBUCHUNG_ROT` (1.000 €) `minus` (rot), kleinere in der normalen Schriftfarbe; in Cent
  gerechnet, die Grenzen zählen mit. Gilt in `_buchungZeile` (Buchungen, Auszug, Buchungen zu Hinweisen), nicht für
  Umbuchungen (grau, siehe unten). `terminFarbe(t)` (Betrag ohne Vorzeichen, Richtung aus `richtung`) für anstehende
  Zahlungen: `_terminZeile` (Übersicht „Nächste Zahlungen“, Verträge „Zahlungen der nächsten Wochen“) und Kachel
  „Nächste Abbuchung“ (`_kpi`, CSS `.kpi .w.orange`). Die Liste der Verträge selbst bleibt wie vorher (Einnahmen grün).
  Bis 1.20.2 fehlte in `_buchungZeile` ein Leerzeichen (`class="b${…}"`) – Gutschriften waren weder grün noch fett noch
  rechtsbündig. Erklärung zugeklappt unter „So funktioniert's“ in Buchungen, Auszug, Übersicht und Verträge.
- Umbuchungen zugeklappt (ab 1.23.0, Wunsch des Nutzers: „geghostet“, Zeile hellgrau, Betrag in Klammern, oben
  zuklappbar, Standard zu – alles zusammen umgesetzt): Dienst `buchungen` mit `umbuchungen: false` nimmt sie nur aus
  der Liste (`treffer`: Seiten, `anzahl`, `von`/`bis`); Summen, Kategorien und `umbuchungen` rechnen mit `alle`
  (Treffer samt Umbuchungen), damit die Kacheln beim Auf- und Zuklappen gleich bleiben; dazu `umbuchungen_ausgeblendet`.
  Karte: `_f.umb` (Standard `false` = zugeklappt; `_filterSetzen`, also auch „Filter zurücksetzen“, und neues Öffnen
  klappen wieder zu), `_filterDaten` schickt `umbuchungen: false`, außer bei `_umbImmer()` (Liste aus einem Hinweis,
  `ids` wie bei „Beide zeigen“, `vertraege`, `vertrag` – Sparraten sind oft Umbuchungen); dann gibt es keinen Schalter.
  Leiste `_umbLeiste(r)` über der Liste (Knopf `umbumschalten`, Anzahl aus `umbuchungen`); bleibt die Liste nur wegen
  zugeklappter Umbuchungen leer: „Nur Umbuchungen gefunden – „Aufklappen“ zeigt sie“. Zeilen `.zeile.umb` blass
  (`opacity` außer `.det`) auf grauem Grund, Betrag in Klammern ohne Farbe (`umbb`); im Auszug stehen sie immer (grau),
  damit der laufende Kontostand nachvollziehbar bleibt. „Als CSV herunterladen“ folgt der Liste. Test:
  `test_umbuchungen_zugeklappt` in `tests/test_suche.py`. Erklärung zugeklappt in Buchungen und Auszug.
- PayPal-Paare (ab 1.20, `paare.py`): Zahlung im PayPal-Konto ↔ Abbuchung bei Kreditkarte/Girokonto derselben Zahlung.
  `gesamt.vorbereiten` ruft `paare.erkennen` vor Bestellungen und Google (Belege: „PayPal“ im Text der Abbuchung,
  nicht Zettle; bei Kreditkarten derselbe Händler, Google-Wörter zählen nicht) und `paare.google_paare` danach
  (`_google.zuordnung == "paar"` mit derselben `beleg`-Kennung; trägt die Abbuchung selbst einen Beleg „PayPal“, geht
  er an die Zahlung im PayPal-Konto; ab 1.20.1 ohne Beleg auf beiden Seiten Google ↔ Google bei der Kreditkarte mit
  `GOOGLE_FENSTER`, läuft auch ohne Belege). Gleicher Betrag, `FENSTER` Tage von der Zahlung bis zur Abbuchung, eins zu eins;
  vorhandene Umbuchungen (Finanzguru) zuerst – eine Zahlung bekommt nur eine Abbuchung. Die Abbuchung wird `_umbuchung`
  (ohne `_google_vertrag`), beide bekommen `_paar` (rolle, id, konto, datum, name, grund, herkunft
  `finanzguru`/`erkannt`/`eigen`, tage, beide_zaehlen); eigene Angabe `anpassungen.buchungen[uid].umbuchung`
  (`_umbuchung_eigen`) geht vor. Karte: `_paarZeile`/`_paarHtml`, Tab „Prüfungen“ `pruefungen.paypal_paare`
  (`paare.uebersicht`). Tests: `tests/test_paare.py` (erfundene Daten). `google.py` bleibt unverändert (gleiche Datei
  wie in peBs Google Play).
- Empfänger bei PayPal (ab 1.27.0, `paare.empfaenger_setzen` am Ende der Paare in `gesamt.vorbereiten`): Abbuchungen bei
  Bank oder Karte mit „PayPal“ im Text oder als Abbuchung eines Paars bekommen `_empfaenger` „PayPal (<PayPal-Konto>)“
  und `_paypal_fuer` (Händler des Paars, sonst „Ihr Einkauf bei …“, sonst die Gegenpartei) – in `buchungen.kurz` als
  `empfaenger`/`paypal_fuer`. Ohne Paar bleibt die Abbuchung eine Ausgabe (keine Umbuchung). Der peBs Assistent zeigt
  den Empfänger bei möglichen Zahlungen – ändern sich die Felder, dort mitziehen. Karte: `_paarZeile`/`_paarHtml`.
- peBs Bestellliste (ab 1.14): `koordinator._bestellungen_holen` ruft vor jeder Auswertung `bestellliste.bestellungen`
  (Zeilen wie in deren Karte, Korrekturen eingerechnet); `bestellungen.py` ordnet Buchungen von Sammelhändlern
  (`SAMMELHAENDLER`) zu, `gesamt.bestellungen_anwenden` setzt die Kategorie (Quelle `bestellung`, nach `eigen`, vor
  `regel`) und `_bestellung`/`_kat_hinweis`. Die Zuordnung (mit `posten` je Artikel) liegt in `daten["bestellungen"]` und
  gilt weiter, wenn die Bestellliste nicht antwortet; `lovelace_updated` für deren Dashboards (`quelle`, `daten`) löst
  nach `BESTELL_NACHLAUF_S` eine neue Auswertung aus. Eigene Zuordnung Warengruppe → Kategorie: `anpassungen.warengruppen`
  (Dienst `warengruppe`). Ändern sich Felder oder Antwort von `bestellliste.bestellungen`, hier mitziehen.
- Falsche Finanzguru-Kategorie bei Sammelhändlern (ab 1.14): `bestellungen.unzuverlaessig` prüft je Händler und
  Finanzguru-Kategorie die zugeordneten Buchungen (ohne Umbuchungen); ab `MINDEST_GEPRUEFT` geprüften und weniger als
  der Hälfte passend gilt sie bei den übrigen Buchungen dieses Händlers nicht: `gesamt.bestellungen_anwenden` setzt dort
  `UNBEKANNT` („Shopping/Online & Handel“, Quelle `peBs`) mit `_kat_hinweis` (Karte: Marke „allgemein“). Eigene
  Kategorie und Regel gehen vor; Erstattungen werden so keine Einnahme. Eine PayPal-„Automatische Aufladung“ zum selben
  Kauf (gleiches Konto und Betrag, höchstens `FENSTER_PAAR` Tage) bekommt dieselbe Kategorie. Anlass (Dez 2026):
  Finanzguru gab allen Amazon-Buchungen dieselbe falsche Kategorie; eine Sammelkategorie wie „Sonstiges/<Händler>“
  fällt genauso darunter.
- Stichwörter der Warengruppen (`bestellungen.kategorie_fuer`) treffen als Teil eines Worts (`w in a` nach `text_norm`):
  so wählen, dass sie nicht in anderen Wörtern stecken („decke“ traf „Deckel“, „stuhl“ traf „Brennenstuhl“).
  `zuordnen` überspringt mehrdeutige Kombinationen mit verschiedenen Kategorien – eine geänderte Zuordnung kann deshalb
  die Zahl der zugeordneten Buchungen leicht ändern.
- Belege anderer Integrationen: `pebs_kontoauszuege.belege` hängt Rechnungen an Buchungen (`anpassungen.buchungen[uid].belege`,
  in `buchungen.belege_setzen`) – ohne neue Auswertung, nur Anzeige und Suche. Der peBs Assistent ruft das nach seinem
  Zahlungsabgleich auf; „Zuordnung lösen“ in der Karte ruft dort `pebs_assistent.zahlung` (aktion `loesen`). Ändern sich
  Felder oder Antwort, im Assistenten (`kern.py`, Zahlungsabgleich) mitziehen. `zuruecksetzen` einer Buchung lässt die
  Belege stehen. Ab Assistent 1.90.0 kommen auch Rechnungen aus E-Mails (id „m…“, Art mit „(E-Mail)“); der Link öffnet dort
  den Reiter E-Mails. Wunsch des Nutzers: möglichst jede Buchung hat ihre Rechnung und umgekehrt, Links in beide
  Richtungen; Rechnungen ohne Buchung zeigt der Assistent unter „Zahlungen“ › „Ohne Buchung“.
  Ab 1.11.0 (Wunsch des Nutzers vom 09.12.2026: jede Rechnung automatisch auch hier der Buchung zuordnen): höchstens
  `MAX_BELEGE` je Buchung, `entfernen` ohne `buchung` nimmt den Beleg von allen Buchungen, ein gleicher Beleg wird
  übersprungen; `koordinator.async_belege` ändert unter der Sperre nur die vorbereiteten Buchungen (keine neue
  Auswertung). Dienst `buchungen`: Filter `beleg` („mit“/„ohne“), die Suche findet auch Art und Titel der Rechnung.
  Karte: grüne Marke „Rechnung“ an der Buchung, Kasten `_belegeHtml` (Link über `window.pebsAssistent.oeffnen` mit
  `ansicht: "dokument"`, „Zuordnung lösen“), Auswahl „nur mit/ohne Rechnung“ (nur, wenn es Belege gibt), CSV-Spalte
  „Rechnung“. `?pebs_suche=…` (`_sprungLesen`) zeigt die Buchungen mit diesem Suchtext über alle Zeiträume – so springt
  „In den Kontoauszügen ansehen“ im Assistenten her; jede Adresse gilt nur einmal. Test: `test_belege_an_buchungen`.
- Verträge (ab 1.16): `vertraege.nummern_zuordnen` erkennt Vertrags-/Kunden-/Ratenplannummern im Verwendungszweck
  (ohne SEPA-Felder, Telefon-, Bestell-, End-to-End-Nummern; „neu (bisher: alt)“ verbindet). Gruppen mit Nummer
  kommen vor Mandat/Gegenpartei, weil Versicherer oft alle Verträge über ein Sammelmandat einziehen; was in einer
  Nummer-Gruppe zu keinem Vertrag gehört, läuft wie früher über Mandat bzw. Gegenpartei. Nachfolger (Preissprung > 12 %)
  nur bei gleicher Signatur (Nummern) bzw. ohne Nummer bei gleicher Familie und Unterkategorie; Vorgeschichte und
  Fortsetzung je Nummer in `_verlaengern`; gleiche Namen bekommen Art + Nummer. Unter einer Kundennummer
  laufende Ratenpläne o. Ä. (weitere Nummer, parallel zu anderen Zahlungen) trennt `_teile_nach_unternummer` vor dem
  Clustern (1.16.1). Felder mit `_` gehen nicht in die
  Ausgabe (`gesamt.berechnen`). Tests: `tests/test_vertragsnummern.py` (erfundene Daten).
- Kennungen (`vertraege.ids_vergeben`, ab 1.28.2): Jede gemeinsame Buchung zählt für jede bekannte Kennung (frühere
  Versionen hinterließen mehrere Kennungen mit denselben Buchungen); bei Gleichstand gewinnt `zuletzt` (Stand der
  letzten Vergabe), dann die weiter vorn gemerkte (vorn stehen die Verträge des letzten Laufs). Eigene Angaben
  (`anpassungen.vertraege`) und Antworten auf Vertragshinweise hängen an der Kennung – sie darf nicht wandern.
  Test: `test_ids_bleiben_bei_mehreren_frueheren_kennungen`.
- Abos über PayPal (ab 1.28): `gesamt.berechnen` gibt `vertraege.erkennen` nur Buchungen ohne `paare.spiegel` (Abbuchung
  eines Paars, Umbuchung im PayPal-Konto) – den Vertrag trägt die Zahlung im PayPal-Konto; unverbundene Abbuchungen
  (Raten, fehlende Zahlung im PayPal-Konto) bleiben. `gesamt.abbuchungskonten` setzt `abbuchung_konto` bei Verträgen im
  PayPal-Konto (`paare.abbuchung_konto`); `auswertung.prognose` rechnet sie dort ein, `kalender_termine` gibt es als
  `ueber` weiter, dazu `nicht_gebucht` (Tag vor `stand`, Vertrag noch „aktiv“) – Karte `_terminZeile`.
  `gesamt.sammelmandate_markieren` setzt `_sammelmandat` (PayPal im Text oder dasselbe Mandat wie eine solche
  Lastschrift – nicht nach der Zahl der Namen: Versicherer ziehen alle Verträge über ein Mandat ein, und Finanzguru nennt
  sie je Vertrag verschieden, 1.28.1); `vertraege._mandat` ignoriert solche Mandate (Gruppe nach Händler, keine
  Glaubwürdigkeit, keine „Lastschrift“). `paare.haendler_angleichen` gibt Lastschriften von PayPal ohne Zahlung im
  PayPal-Konto (kein Paar, keine Umbuchung) den Händler von dort (`_vertrag_haendler`, gleiches Wort und genau derselbe
  Betrag), `vertraege._gruppenschluessel` nimmt ihn vor `_haendler` (1.28.1). `paare.erkennen`: Girokonto ohne „PayPal“ im Text nur als Umbuchung und mit demselben Händler; eine
  Abbuchung vor der Zahlung kommt beim Girokonto nach den anderen Kanten. `vertraege._ketten` ordnet nach dem Takt der
  Reihen (`_takt`, `_abweichung`), `vertraege._fortsetzen` hängt bei halb-/ganzjährlichen Verträgen ohne Nummer die
  übrigen Zahlungen der Gruppe im Takt an (Betrag innerhalb `FORTSETZUNG_FAKTOR`), aber nur, wenn danach keine übrig
  bleibt. Tests: `tests/test_paypal_vertraege.py` (erfundene Daten).
- Abbuchung ohne Zahlung im PayPal-Konto (ab 1.29.0, `paare.ausgaben_ohne_zahlung`, in `gesamt.vorbereiten` direkt nach
  `paare.erkennen`, vor Bestellungen und Google): Finanzguru-Umbuchung bei Bank/Karte, PayPal-Lastschrift
  (`paare._paypal_lastschrift`: „PayPal“ im Text, `_sammelmandat` oder „Ihr Einkauf bei“), ohne Paar, ohne eigene
  Angabe, Händler genannt (`_haendler_name` ohne PayPal) und im PayPal-Konto keine freie Zahlung (ohne `_paar`) mit
  gleichem Betrag bzw. gleichem Händlerwort und ≤ `AUSGABE_AEHNLICH` Abstand, `AUSGABE_NACHHER` Tage vor bis
  `AUSGABE_VORHER` Tage nach der Abbuchung → `_umbuchung` False und `_paypal_ausgabe` (fuer, aufladung, konto – die
  Aufladung mit demselben Betrag ±`AUFLADUNG_TAGE`). Sonst bleibt sie Umbuchung mit `_paypal_bleibt` (`grund` „paypal“:
  PayPal selbst/leer = Raten, „Später bezahlen“, Geld an Personen; „zahlung“ mit id, datum, name, betrag, konto).
  `verbinden` macht eine Abbuchung mit `_paypal_ausgabe` wieder zur Umbuchung (herkunft „finanzguru“). `empfaenger_setzen`
  nimmt ab 1.29 auch `_sammelmandat`/`_paypal_ausgabe`/`_paypal_bleibt` (Konto aus der Aufladung). In `buchungen.kurz`
  als `paypal_ausgabe`/`paypal_bleibt`, Übersicht in `paare.uebersicht` (`ausgabe`, `bleibt`, Summen, ids,
  `bleibt_gruende`). Karte: `_paarZeile`, `_ohnePaarHtml` (Knöpfe über `paarzaehlen` ja/nein/auto), `_paypalPaare`,
  `_a_paypalzeigen`. Tests: `tests/test_paypal_ausgaben.py` (erfundene Daten).
- Anderes PayPal-Konto (ab 1.38.0, `paare.fremde_mandate`, in `gesamt.vorbereiten` vor `paare.erkennen`): Mandat von
  PayPal ohne passende Zahlungen im PayPal-Konto des Exports (`FREMD_MIND`, `FREMD_PAARE`; nur neben einem eigenen
  Mandat, `EIGEN_PAARE`; ohne Mandat über „PP.1234“ im Zweck) → `_paypal_fremd` {mandat, name}. Solche Abbuchungen
  bekommen nie ein Paar und kein `_paypal_bleibt` „zahlung“; `_empfaenger` „PayPal (<Name> bzw. anderes
  PayPal-Konto)“. Sie zählen immer als Ausgabe (ab 1.39.0 auch ohne Händler,
  `_paypal_ausgabe.fuer` „“) und stehen in der Übersicht nur unter `fremd`. Namen: `anpassungen.paypal_konten` (Dienst `paypal_konto`). In
  `buchungen.kurz` als `paypal_fremd`, Übersicht `paypal_paare.fremd`, Karte `_paypalFremd`. Test:
  `tests/test_paypal_fremd.py` (erfundene Daten).
- PayPal-Belege (ab 1.40.0, `paypal_belege.py`): `lesen` (Mail → Beleg; Arten zahlung, karte, person, bestellt, eingang,
  erstattung, rate, spaeter, plan), `anwenden` in `gesamt.berechnen` nach `vorbereiten` – nur Anzeige und Suche, ändert
  weder Umbuchung noch Kategorie oder Verträge. Setzt `_paypal_beleg` (mit `kauf` bei Raten), `_paypal_ohne_beleg` und
  fehlendes `_paypal_fuer`. Belege mit anderem Namen in der Anrede gehören nur zu Abbuchungen mit `_paypal_fremd`.
  Abruf `koordinator._paypal_lauf` (eigener Speicher `daten["paypal"]`, auch neben peBs Google Play), Dienst
  `paypal_holen`, Teil `paypal` von `daten`; in `kurz` `paypal_beleg`/`paypal_ohne_beleg`. Karte: `_ppBelegZeile`,
  `_ppBelegHtml`, `_paypalBox`. Ändert sich das Lesen: `paypal_belege.LESER_VERSION` erhöhen. Test:
  `tests/test_paypal_belege.py` (erfundene Mails).
  Für ein anderes PayPal-Konto (z. B. des Partners) kommen Belege nur über eine automatische Weiterleitung seiner
  PayPal-Mails an das gelesene Postfach (Absender unverändert, sonst greift `SUCHE` nicht); bisher nur mit erfundenen
  Mails getestet. Die PayPal-Aktivitäten selbst sind bei Privatkonten nicht automatisch abrufbar.
  Offen (Wunsch vom 27.12.2026): Import der PayPal-Aktivitäten als CSV für alte Zahlungen – erst mit einer echten Datei
  den Aufbau prüfen; dazu muss der peBs Assistent die Datei im Eingang erkennen. In Paperless wird nichts gesucht.
- Belege von GitHub (ab 1.41.0, `haendler_belege.py`): Mails „Payment Receipt“ kommen im Abruf der PayPal-Belege mit
  (`paypal_belege.SUCHE`) und liegen in `daten["paypal"]["belege"]` mit `art` „haendler“ (id „hb<uid>“); `gesamt.berechnen`
  trennt sie von den PayPal-Belegen. `anwenden` setzt `_haendler_beleg` (haendler, artikel, dollar, datum, nr,
  zuordnung „datum“/„paar“/„serie“), in `kurz` als `haendler_beleg` – nur Anzeige und Suche. Karte: `_hbText`,
  `_hbHtml`, Vorrang in `_ppBelegZeile`. Test: `tests/test_haendler_belege.py` (erfundene Mails).
- Amazon-Bestellbestätigungen (ab 1.43.0, `haendler_belege._amazon`/`_amazon_anwenden`): `bestellungen` [{nr, summe,
  posten [[Artikel, Preis]]}] je Mail; zugeordnet über die Bestellnummer im Verwendungszweck („nummer“), sonst Endbetrag
  („betrag“, `FENSTER_AMAZON`); was peBs Bestellliste zugeordnet hat (`_bestellung`), bleibt.
  Zwei Mailformate: bis Ende 2024 („Endbetrag“, „Verkauft von:“) und ab 2025 („Bestellt: …“, „Verkauf durch“, „Summe“ –
  gilt nur bei einer Bestellung je Mail, ab 1.43.1). Temu schickt Mails ohne Artikelnamen, dort gibt es nichts zu lesen.
  Ändert sich das Lesen dieser Mails, wie bei PayPal `paypal_belege.LESER_VERSION` erhöhen (liest dann alle neu, dauert
  viele Minuten).
- Wofür war die Buchung (ab 1.43.0, `zweck.py`): `setzen` in `gesamt.berechnen` nach den Verträgen → `_zweck_fund` {art
  notiz|beleg|bank|name|vertrag|kategorie|umbuchung|unklar, text, quelle, grund}; Text „“ bei art „bank“ (dann zeigt die
  Karte den Verwendungszweck). `kurz` gibt `zweck_fund` über `zweck.fund` (Belege des Assistenten zählen ohne neue
  Auswertung). Filter `zweck: unklar`, Übersicht `pruefungen.zweck`, Hinweis `pruefungen.zweck_unklar` (je Monat, Kennung am
  Monat). Karte: `_zweckZeile`, `_zweckAbschnitt`. Neue Belegquelle: in `zweck._beleg` ergänzen. Tests:
  `tests/test_zweck.py`, `tests/test_haendler_belege.py`.
  Reihenfolge der Quellen: Notiz → Beleg → Zahlung des PayPal-Paars → klarer Banktext (`_SAGT`) → Name → Vertrag →
  Umbuchung → Kategorie → sonstiger Banktext; danach die übliche Kategorie des Ladens (`_ueblich`, nicht bei `_SAMMEL`).
  Zuletzt, statt „unklar“ (ab 1.50.1): `_kurzer_text` – von Hand geschriebener kurzer Text („fuer Musterding“), bei einer
  Überweisung oder nach „für …“ genügt ein eigenes Wort; nichtssagende (`_NICHTSSAGEND`: „bekannt“, „Verschiedenes“)
  bleiben unklar. Nicht früher prüfen, sonst verdrängt er Name, Vertrag und Kategorie.
- Letzte Zahlung zu anderem Preis (ab 1.46.0, Wunsch des Nutzers vom 27.12.2026 – Anlass: ein Abo lief ein Jahr zum
  alten Preis, dann einen Monat teurer und war danach zu Ende; „zuletzt“ nannte den Monat davor): `vertraege._schluss_passt`
  – genau zum nächsten Termin (Toleranz des Zyklus), Betrag innerhalb `SCHLUSS_FAKTOR` (halb bis doppelt) und auch mit
  ihr ist der Vertrag beendet (`_beendet_nach`, dieselbe Grenze wie der Status in `_vertrag`). Ohne Nummer
  `_schluss_anhaengen` nach `_fortsetzen` (nur, wenn von der Gruppe seit der ersten Vertragszahlung genau diese eine übrig
  ist und sie zu genau einem Vertrag passt – sonst könnte es ein Einkauf beim Händler sein), mit Nummer in `_verlaengern`
  (danach keine freie Zahlung mit derselben Signatur). `_vertrag(…, schluss=True)`: zählt für `letzte`, `anzahl`, `summe`,
  `verlauf`, `beendet_seit`; `betrag`, `jahresbetrag` und `preisaenderungen` kommen aus den Zahlungen davor; Feld
  `schlusszahlung` {datum, betrag, vorher, prozent, vorige}. Der Status ändert sich dadurch nie (nur beendete Verträge),
  Hinweise zu Preisen bleiben aus. `_ende_anwenden`: Eine Schlusszahlung hebt „beendet“ (vom Nutzer markiert) nicht auf,
  wenn `vorige` ≤ Markierung. Solange der Vertrag mit ihr weiterlaufen könnte, bleibt die alte Regel (einzelne andere
  Monatszahlung ist kein neuer Preis, z. B. Gehalt mit Weihnachtsgeld). Karte: Marke „letzte Zahlung ±x %“
  (`_schlussText`), Zeile im Detail und im Kopiertext, Hilfe im Tab „Verträge“. Tests: `tests/test_schlusszahlung.py`
  (erfundene Daten).
- Krypto-Käufe (ab 1.48.0, `krypto.py`, in `gesamt.vorbereiten` nach `paare.haendler_angleichen`): Gutschrift in einem
  Krypto-Konto (`kategorien.konto_typ` „Krypto“: Wallet, BTC, Bitcoin …) ↔ Kauf bei einer Börse (Ausgabe bei einem
  anderen Konto, `finanzguru.KRYPTO` im Text oder `_unter` „Krypto“, selbst keine Umbuchung – bei PayPal also die Zahlung
  im PayPal-Konto, nicht die Abbuchung). `FENSTER` (Tage vom Kauf bis zur Gutschrift), `ANTEIL` (Wert der Gutschrift zum
  Kauf), eins zu eins, engste zuerst; Index nach Datum (`bisect`). Beide bekommen `_krypto` (rolle kauf/gutschrift, id,
  datum, konto, betrag, tage; Gutschrift auch name), die Gutschrift `_umbuchung` und – wenn die Kategorie von Finanzguru
  oder peBs kommt – „Sparen/Krypto“ (`gesamt._kategorie_setzen`). Eigene Angabe „keine Umbuchung“ (`_umbuchung_eigen`)
  geht vor: dann keine Verbindung. `gesamt.berechnen` gibt `vertraege.erkennen` keine Gutschriften mit Kauf
  (`krypto.gegenbuchung`) – vorher wurden daraus Verträge „Unbekannt“ (Einnahmen/Kapitalerträge), und jeder Kauf zählte
  auch als Einnahme. `zweck.ermitteln` nimmt `krypto.zweck` nach Notiz und Beleg (art „umbuchung“, quelle „Kauf im
  Krypto-Konto“). `buchungen.kurz` → `krypto`; Übersicht `pruefungen.krypto` (`krypto.uebersicht`: konten, erste,
  verbunden, summe, ids, ohne_kauf(_anzahl/_ids), kaeufe_ohne(_anzahl/_ids); None ohne Krypto-Konto). Karte:
  `_kryptoZeile` (am Kauf „im … angekommen“; an der Gutschrift nur, wenn der Zweck darüber es nicht schon sagt),
  `_kryptoHtml` (Erklärung, „Kauf zeigen“/„Gutschrift zeigen“, „Doch als Einnahme zählen“ bzw. „Wieder automatisch“ über
  `_a_kryptozaehlen` → Dienst `buchung` mit `umbuchung` false/null), `_kryptoAbschnitt` im Tab „Prüfungen“,
  `_a_kryptozeigen`; Hilfe in „Buchungen“, „Verträge“ und „Prüfungen“. `finanzguru.krypto_zahlungen` (gleiche Datei in
  Versicherungen und Strom & Wasser) bleibt unverändert. Tests: `tests/test_krypto.py` (erfundene Daten).
- Ende eines Vertrags (ab 1.24, `vertraege._ende_anwenden`, aus `anpassen` mit `stand`): `anpassungen.vertraege[id].beendet`
  = Tag der letzten Zahlung beim Markieren (Dienst `vertrag` mit `beendet: true` – den Tag setzt
  `koordinator.async_vertrag` aus dem letzten Ergebnis) → Status „beendet“, `naechste` None, `beendet_eigen`; eine
  spätere Zahlung hebt das auf (`beendet_aufgehoben`, Hinweis `wieder_gebucht`). `gekuendigt` setzt `ende` (Termine und
  Prognose nur bis dahin) und beendet ab dem Tag (bis `stand`); eine Zahlung später als `nachfrist` (halber Zyklus + 7
  Tage) → `weiter_nach_kuendigung`, Hinweis `nach_kuendigung`, kein `ende`. `kalender`-Einträge haben `ausgeblieben`
  (Vertrag überfällig, Tag vor heute); die Karte fasst sie je Vertrag zu einer Zeile zusammen (`_terminListe`,
  `_terminZeile`) mit Knopf „Beendet“, ebenso Hinweise in `BEENDEN_HINWEISE`. Tests: `tests/test_beendet.py`.
- Google-Belege (ab 1.17): `google.py` liest Belege von Google Play und PayPal (Zahlungen an Google) aus Mails,
  führt Play- und PayPal-Beleg derselben Zahlung zusammen (`zusammenfuehren`, mit Abo-Serien und Erstattungen) und
  ordnet sie Buchungen zu (`zuordnen`: Betrag/Datum, `serie`, `paar` = Gegenbuchung derselben Zahlung). Die Mails holt
  `koordinator._google_lauf` alle `GOOGLE_INTERVALL_H` Stunden über `pebs_assistent.postfach_lesen` (Felder `suche`,
  `absender`, `ab`, `bekannte`, `max`, `text_len`, `textart`; Antwort `ok`, `mails` [uid, datum, von, betreff, text],
  `ordner`) – ändert sich das im Assistenten, hier mitziehen. Gespeichert in `daten["google"]` (`belege` je id,
  `gelesen` uid → id). Ändert sich das Lesen der Mails: `google.LESER_VERSION` erhöhen – dann werden alle neu gelesen.
  `gesamt.google_anwenden` setzt `_google`, `_google_kandidat` und `_google_vertrag` (Verträge je Produkt); die Karte
  bekommt `daten["google"]` (Übersicht und `abruf`) und je Buchung `google`/`google_ohne_beleg`. Test-Mails in
  `tests/test_google.py` sind erfunden – keine echten Belege, Beträge, Daten oder Produktnamen übernehmen.
  Laufzeit: `zuordnen` prüft Buchungen ohne „Google“ im Text nur über den Index nach Betrag (Cent) und Datum – nie
  jede Buchung für jeden Beleg (10 000 Buchungen × 200 Belege kosteten auf dem Home Assistant Yellow eine Minute).
  Produkte hängen am Kurznamen der App (`_app_kurz`), weil Entwickler den Titel im Store ändern.
- peBs Google Play (ab 1.19, Repo peBs-ha-google-play-importer): `google.py` ist dort dieselbe Datei – Änderungen in beiden
  Repos gleich halten. Ist sie eingerichtet (`koordinator._play_da`: Dienst `pebs_google_play.kaeufe`), liest diese
  Integration das Postfach nicht mehr selbst: `_google_von_play` übernimmt alle Belege von dort (`kaeufe` mit `ab`,
  Antwort `ok`, `leser`, `stand`, `anzahl`, `belege`), beim Dienst `google_holen` erst `pebs_google_play.aktualisieren`
  (`warten`). Das Ereignis `pebs_google_play_neue_belege` löst die Übernahme aus. `daten["google"]["quelle"]` ist
  `google_play` bzw. `postfach`; ohne peBs Google Play läuft das eigene Lesen wie bisher (fängt von vorn an, gleiche
  Kennungen). Ändern sich Dienst oder Felder dort, hier mitziehen.
  Beenden (ab 1.19.2): `_google_zeitplan` wartet nie auf das Ende eines Abrufs, `_google_beenden` (bei
  `EVENT_HOMEASSISTANT_STOP`) bricht laufende Abrufe ab, und das eigene Lesen speichert nach jeder Runde – vorher hielt
  ein langer erster Abruf das Beenden von Home Assistant minutenlang auf und fing nach dem Neustart von vorn an.
  `google.py` seit 1.20.2 auf dem Stand von peBs Google Play 1.1.0 (ältere Belege bis 2012, „Zahlungsart“,
  Stornierungen kein Kauf); `play_lesen` ohne `guthaben=True` lässt nur mit Play-Guthaben bezahlte Käufe weiter weg
  (keine Abbuchung).
- Ändert sich das Lesen so, dass alte Ergebnisse falsch wären: `LESER_VERSION` in `const.py` erhöhen – dann werden alle Exporte neu eingelesen.
- peBs Einkäufe (ab 1.26.0, Repo peBs-ha-einkaeufe): `koordinator._einkaeufe_holen` ruft vor jeder Auswertung
  `pebs_einkaeufe.bons` (je Bon `id`, `haendler`, `woerter`, `datum`, `summe`, `karte`, `bar`, `gutschein`,
  `aufteilung` [{kategorie „Haupt/Unter“ oder „“ = Kategorie der Buchung, betrag}], `anzahl`, `artikel`, `mehr`, `dok`,
  `paperless_id`, `stimmt`); das Ereignis `pebs_einkaeufe_neu` löst nach `EINKAEUFE_NACHLAUF_S` eine neue Auswertung aus.
  `einkaeufe.zuordnen` (Kartenzahlung mit genau dem Kartenbetrag, `FENSTER` Tage, Laden im Text – sonst nur eindeutig
  und höchstens `FENSTER_OHNE_NAMEN` Tage; eins zu eins), `gesamt.einkaeufe_anwenden` (zuletzt in `vorbereiten`) setzt
  `_einkauf` (`einkaeufe.bon_kurz`, mit `teile` bzw. `eigen`) und hängt die Teile an: Kopien mit uid
  `<uid>:t<n>`, `split` „Teilbuchung“, `_echt` False, `_bon_teil` (von, nr, anzahl, bon, haendler), Kategorie-Quelle
  „kassenzettel“, centgenau (`einkaeufe.teile_berechnen`); die Buchung bekommt `_analyse` False und `_bon_aufgeteilt`.
  Eine eigene Kategorie (`eigen`) geht vor – dann kein Aufteilen. `buchungen._passt`: Teile nur mit `auswertung`
  oder `kategorie` (dann ohne die aufgeteilte Buchung) bzw. ausdrücklich mit `ids`; Filter `einkauf` (mit, teile);
  Artikel vom Bon in der Suche; Summen ohne aufgeteilte Buchung, wenn Teile darunter sind. Zuordnung in
  `daten["einkaeufe"]` (gilt weiter, wenn peBs Einkäufe nicht antwortet); Teil `einkaeufe` von `daten`
  (`zuordnung` Bon → Buchung für peBs Einkäufe, Übersicht mit Bargeld und Kartenzahlungen ohne Buchung). Karte:
  Marke „Kassenzettel“/„laut Kassenzettel“, `_einkaufHtml`, `_einkaufAbschnitt` (Tab Kategorien), Sprung
  `window.pebsEinkaeufe.oeffnen`; die Rechnung des Assistenten zum selben Kassenzettel wird nicht doppelt gezeigt
  (`_belegeOhneBon`). Ändern sich Dienst, Felder oder Antwort von peBs Einkäufe, hier mitziehen. Tests:
  `tests/test_einkaeufe.py` (erfundene Daten). peBs Kostenaufstellung (ab 1.7.0) liest `einkauf` und `bon_teil` der
  Buchungen (Kassenzettel und Beleg derselben Zahlung zählen dort einmal) und bildet `einkaeufe.teile_berechnen` nach
  (`logik._anteil_buchung`: Teil = Artikel seiner Kategorie, „“ = Kategorie der Buchung) – ändert sich das, dort mitziehen.
- Mitgliedsbeiträge, fremde Bestellungen, Kontowechsel (ab 1.32.0): `bestellungen.zuordnen` – eine Bestellnummer im
  Verwendungszweck (`AMAZON_NR`, auch digitale „D01-…“) gilt allein; fehlt sie in der Bestellliste, keine Zuordnung
  über Betrag und Datum (Parameter `unbekannt` bekommt uid → Nummer). `MITGLIEDSBEITRAG` („AMZNPrime“, „Amazon Prim*“)
  bekommt nie einen Artikel. `gesamt.bestellungen_anwenden` setzt `_bestellnr`, `_bestellnr_fremd`, `_beitrag`; gemerkt in
  `daten["bestellungen"]` (`unbekannt`, `ab` = erste Bestellung der Bestellliste). `vertraege.zweck_art` (Verwendungszweck
  ohne Wörter mit Ziffern) teilt bei Sammelhändlern die Gruppe (`…|za:<art>`, Familie bleibt) – Beitrag und Bestellungen
  über dasselbe Mandat vermischen sich nicht mehr. `_nachfolger_zusammen`: gleicher Preis (±1 %) = keine Preisänderung;
  anderes Konto bzw. andere Gruppe = `kontowechsel` [{datum, bis, von, nach, mandat}] am Vertrag; „online & handel“
  (allgemeine Kategorie der Sammelhändler) zählt in `_gleiche_art` als allgemein. Hinweis `kontowechsel` („Anderes
  Konto: …“ bzw. „Neues Lastschrift-Mandat: …“, 180 Tage) statt „Neu erkannt“. Tests: `tests/test_kontowechsel.py`.
- Einkäufe sind keine Verträge (ab 1.34.0): `vertraege._einkaeufe(reihe)` – je Zahlung eine andere Bestellnummer im
  Verwendungszweck (`_bestellnr`, kein `_beitrag`) mit Beträgen > 5 % auseinander, oder zugeordnete Bestellungen
  (`_bestellung`, je eine andere `nr`) ohne Artikel in mindestens der Hälfte davon → `_glaubwuerdig` False (vor dem
  Mandat) und kein Finanzguru-Vertrag (`_finanzguru_ergaenzen`). `_mandat` zählt bei Bestellungen (`_bestellnr` ohne
  `_beitrag`) nicht – Amazon zieht jeden Einkauf über dasselbe Mandat ein. Spar-Abo (derselbe Artikel) und Beiträge
  bleiben Verträge. Tests: `tests/test_einkaeufe_kein_vertrag.py`.
- Details unter Hinweisen (ab 1.32.0): `verbund.vertrag_extras` setzt am Vertrag `deutung` (Tabelle `verbund.DEUTUNG`:
  was ein Buchungstext bei Sammelhändlern/PayPal bedeutet), `zweck_letzter`, `bestellkonto` (je Gläubiger+Mandat:
  Bestellungen mit Nummer seit `ab` bekannt/unbekannt → eigenes oder vermutlich anderes Konto beim Händler).
  `buchungen.kurz` liefert `bestellnr`, `bestellnr_fremd`, `beitrag`, `deutung`. Karte: `_hinweisDetailsHtml`
  (Kurzzeile „Details: …“, aufgeklappt `_offen` „hd:<id>“, nur Vertragsangaben; die Buchungen stehen seit 1.63.0 in der Zeile darunter, siehe „Aufklappen statt Springen“).
  Sprung `?pebs_hinweis=<id>` (Tab Prüfungen, Details offen) und `?pebs_vertrag=<id>` (Buchungen des Vertrags).
- peBs-Verbund (ab 1.32.0, Zentrale im peBs Assistenten ab 1.69.0, Beschreibung dort in `docs/verbund.md`):
  `verbund.hinweis_bezuege` setzt je Hinweis `bezuege` („buchung:<uid>“, „vertrag:<id>“, „bestellnr:<Nr>“,
  schwach „haendler:…“, „konto:…“; ab 1.35.0 „vertragsnr:…“ aus `verbund.vertragsnummern_bezuege` – Nummern, die in
  mindestens der Hälfte der letzten sechs Zahlungen des Vertrags stehen; ab 1.36.0 „bestellnr:…“ des Google-Belegs ohne
  „..N“, `verbund.google_nr` – auch in `verbund.suchen`, gleich wie peBs Google Play ab 1.4.0) und `schluessel` (= `PebsWeitergeben.schluessel` mit Quelle „peBs Kontoauszüge“ und
  id „hinweis:<id>“, `verbund.wg_schluessel`). Dienste: `verbund_eintraege` (Hinweise mit `status`
  offen|erledigt|ignoriert|spaeter, `thema` = Art, `link` {karte, parameter}), `verbund_status` (aus der Zentrale – setzt
  die Antwort mit `verbund` {von, von_name, status, zeit}, meldet nicht zurück), `verbund_suchen` (`verbund.suchen`:
  Buchungen/Verträge zu Bezügen). Eigene Antworten meldet `koordinator._verbund_melden` an `pebs_assistent.verbund_status`;
  nach jeder Auswertung Ereignis `pebs_verbund_geaendert`. Karte: gemeinsamer Baustein `PebsVerbund` (gleich in allen
  peBs-Karten, nach „Weitergeben“) unter jedem Hinweis; Marke „erledigt in … am …“ aus `antwort.verbund` (ab 1.47.0
  mit dem Zustand, z. B. „ignoriert in … am …“).

## Hinweise abhaken wie „Zu tun“ (ab 1.47.0)

- Wunsch des Nutzers (20./27.12.2026): Hinweise in allen peBs-Integrationen im gleichen Stil und mit denselben Antworten
  wie „Zu tun“ im peBs Assistenten. Vorlage: peBs Krankenkassenleistungen 1.14.0 (dort zuerst), gleich in peBs
  Update-Überwachung, Logs-Auswertung, Strom & Wasser, Versicherungen, Google Play und Hausanalyse.
- `hinweise.py` (ohne HA): `STATUS`/`ABSCHLUSS`/`OHNE_TUN`/`STATUS_TEXT` (Schlüssel wie `logik.AUFGABE_STATUS` im
  Assistenten – `hat_sich_erledigt` = „nichts zu tun“, `abgelehnt` = „nein – mache ich nicht“), `ALIAS` (alte Werte
  `ignorieren`, `zuruecksetzen` u. a.), `antwort_neu` („spaeter“ = status offen + `spaeter` ab morgen bis
  `SPAETER_MAX_TAGE`; ohne Tag `SPAETER_STANDARD_TAGE` = 30 wie früher; „offen“ = Antwort weg), `stand` (status mit
  „spaeter“ solange zurückgestellt, offen, zu, spaeter, wieder, zeit, von, notiz, auftrag, verbund), `VERBUND` (nichts zu
  tun → erledigt, nein → ignoriert, zu prüfen/zu klären/wartet → offen), `text` (Rückmeldung).
- Antworten in `daten["antworten"]` je Hinweis: {status, spaeter, zeit, von hand|claude|verbund, notiz, auftrag,
  verbund}. Bis 1.46 {art, notiz, zeit}: `hinweise.umstellen` stellt beim Laden um (`async_laden`), `neu_lesen`/`stand`
  lesen beide (Tests mit altem Format laufen weiter); altes „spaeter“ = 30 Tage ab `zeit`.
- `pruefungen.antworten_anwenden`: `h["antwort"]` = `hinweise.stand(...)` (nur wenn beantwortet), `h["offen"]` =
  stand.offen – zählt auch zu prüfen, zu klären, wartet; zurückgestellte bis zum Tag nicht. `verbund.status` aus
  `hinweise.VERBUND`. Dienst `antwort` (Schema `const.ANTWORTEN`, Feld `spaeter`) → `koordinator.async_antwort` (Antwort
  ok, status, spaeter, text, vorher – `vorher` für „Rückgängig“; „notiz“ ändert nur die Notiz). `verbund_status` aus der
  Zentrale: spaeter ohne Tag = 30 Tage. `eintrag_erledigt` speichert `status: erledigt`, `von: claude`.
- Karte: Konstanten `AUFGABE_STATUS`, `STATUS_NAME`, `STATUS_ABSCHLUSS`, `STATUS_OHNE_TUN`, `tagPlus`, `monatPlus`,
  `tagText`, `SPAETER_WAHL`, `statusWahl` (gleich wie in den anderen peBs-Karten mit Hinweisen); `_hinweisHtml` (Kreis
  `hhaken`, Chips „wieder da“ / „kommt … wieder“ + `hzurueckholen` / „erledigt am … · von Claude“ bzw. „… in … am …“,
  `select.st-wahl[data-hinweis]` → `_aenderung` → `_hStatusWahl`, Formular `_hSpaeterHtml` mit `hspaeter`/
  `hspaeterdatum`/`hspaeterweg`), `_hAntwort` (Dienst, neu laden, `_meldung(text, {aktion: "hzurueck", text:
  "Rückgängig"})`, `_a_hzurueck`), `_meldung`/`_meldungInhalt`/`_meldungZeigen` (Knopf in der Meldung, übersteht das
  Neuzeichnen), `_tab_pruefungen`: offene in den Bereichen, darunter `_hBereichHtml` „Zurückgestellt“ und „Erledigt“
  (zugeklappt, `hbereich`, Zahl `.g-zahl.grau` – zählt nicht mit, Fußknopf „… zuklappen“). Hilfe: „Wichtig zu wissen“
  und Tab „Prüfungen“. Test: `tests/test_hinweise_status.py`.

## Kacheln der Übersicht (ab 1.52.0)

- Wunsch des Nutzers (28.12.2026): Die ganze Kachel ist antippbar und zeigt, wie sich die Zahl zusammensetzt; Konten
  durch Antippen wählbar. Alle Kacheln: `_kpi(…, sprung, auf)`; aufgeklappt `_kzHtml` direkt unter den Kacheln
  (`this._kachel`, je Kachel `_kz_<key>` → [Symbol, Titel, Inhalt]); „Nächste Abbuchung“ und „Offene Hinweise“ springen.
- Auswahl: `daten["einstellungen"]["kacheln"][key]` (Dienst `einstellungen`, `const.KACHELN`; je Kachel gemischt, None =
  Vorgabe): `kontostand.konten` = nur diese; `einnahmen`/`ausgaben`/`laufend.ohne` = abgewählte Konten;
  `fixkosten.ohne` = Vertragskennungen (neue Verträge zählen so von selbst mit); `laufend.anzeige`. Sie gilt nur für die
  Kacheln (`_kzWerte`), nicht für Sensoren, Diagramme, Hinweise und den Tab „Verträge“.
- Jede Stufe muss die Zahl darüber ergeben: `auswertung.monate_konten` (Teil `monate_konten`, wird von der Monatssumme
  abgezogen – keine neue Auswertung nötig) und `buchungen` mit `fluss` (wie `auswertung.fluss`) und `ohne_konten`.
  Test: `test_kacheln_ergeben_ihre_summen`. Bis 1.51 nannte die Kachel „Fixkosten“ alle aktiven Verträge samt Einnahmen
  und Sparraten; jetzt nur die, die in die Summe zählen.

## Datum in der Karte

- Ab 1.36.1: Ein Datum ohne Jahr liest man als dieses Jahr. `datumK` zeigt „TT.MM.“ nur im laufenden Jahr, sonst
  `datum` (mit Jahr); Tage unter Diagrammen über `tageAchse` (alle „TT.MM.JJ“, sobald einer nicht aus diesem Jahr
  ist), `linien` ebenso, im `kalender` trägt der Januar das Jahr, wenn er über Neujahr geht. Neue Datumsanzeigen nie
  als „TT.MM.“ von Hand bauen. Marke beendeter Verträge: „beendet · zuletzt …“ (Tag der letzten Zahlung).
  `PebsWeitergeben.zeitText` (gemeinsamer Baustein) zeigt ältere Tage noch ohne Jahr – nur in allen Karten zusammen ändern.

## Position halten (gemeinsamer Baustein)

- `PebsPosition` steht vor den übrigen gemeinsamen Bausteinen und ist in allen peBs-Karten gleich (zuletzt aus peBs
  Einkäufe, Stand 28.12.2026) – Änderungen in allen Karten mitziehen. Eingebunden mit `PebsPosition.anbinden(this.shadowRoot)`
  direkt nach `attachShadow`: Was angetippt wurde, bleibt beim Neuzeichnen an seiner Stelle (verschwindet es, rückt das
  Nächste nach); ohne Tippen bleibt stehen, was oben im Bild ist. Eigenes Rollen, Mausrad, Tasten und eine Größenänderung
  des Bildes (Handy-Tastatur) beenden den Halt.
- Von selbst rollt die Karte nur über `PebsPosition.zeigen(el)`: nur so weit, dass der Anfang zu sehen ist
  (`{ ganz: true }`: das ganze Element, wenn es passt) – kein `scrollIntoView` mit `block: "start"`/`"center"`, nie von
  selbst ganz nach oben. `{ oben: true }` nur für Sprünge aus einer anderen Karte (Link mit Parameter).
- `_darstellen` ersetzt über `_inKarte` nur den Inhalt der `ha-card`, nie die `ha-card` selbst (ab 1.42.0): Eine neue
  `ha-card` (Lit) ist bis zum nächsten Microtask leer, die Seite rollt dann nach oben, und `PebsPosition` findet nichts zum
  Halten. `PebsPosition.tippen` nimmt ab 1.42.0 zuerst Elemente mit `data-…`/`id` und erst dann nur mit Klassen.
- `PebsPosition` ab 1.43.2: fängt `wurzel.innerHTML = …` ab und hält die Höhe der Karte, bis die neue `ha-card` ihren
  Inhalt zeigt (Lit zeichnet erst im nächsten Microtask – vorher rollte die Seite beim Tippen ganz nach oben); beim
  Tippen gelten zuerst Elemente mit `data-…`/`id`, dann erst Klassen. Gleich in allen peBs-Karten (seit 24.12.2026).
- `PebsPosition` ab 1.51.4 (28.12.2026) wieder gleich wie in allen peBs-Karten (aus peBs Einkäufe): kennt „Weitere zeigen“-Knöpfe: Mit dem Attribut `data-pebs-weiter` am Knopf (bei Umschaltern nur zugeklappt) hält er fest, was über dem Knopf steht, und neue Zeilen wachsen nach unten.

## ✕ zum Leeren (ab 1.9.0, gemeinsamer Baustein)

- Wunsch des Nutzers (8.12.2026): in jedem Eingabe- und Suchfeld ein ✕ zum Löschen des Eingetippten. `PebsLeeren` in
  `custom_components/pebs_kontoauszuege/frontend/pebs-kontoauszuege-karte.js` steht vor „Markieren und kopieren“ und ist in allen peBs-Karten mit Eingabefeldern gleich (am 8.12.2026 in
  14 Repos eingebaut) – Änderungen in allen Karten mitziehen; für neue Karten unverändert aus einer bestehenden nehmen.
  Eingebunden mit `PebsLeeren.anbinden(this.shadowRoot)` direkt nach `new PebsMarkieren(…)`. Neue Felder brauchen nichts: Der Baustein kennzeichnet sie selbst (MutationObserver, Attribut `data-pebs-x`).
- Verhalten: Steht etwas im Feld, zeigt es rechts ein ✕ – in Suchfeldern immer (`type="search"` oder „such“, „search“,
  „filter“ in Name, Klasse, Platzhalter bzw. `data-*` → `data-pebs-x="suche"`), in anderen Feldern nur mit Fokus, am
  Rechner auch beim Darüberfahren. Schmale Felder (unter 110 px, `data-pebs-x-eng`) bekommen ein kleineres ✕,
  mehrzeilige eins oben rechts (links vom Rollbalken). Tipp aufs ✕: Feld leer, `input` sofort, `change` beim Verlassen
  des Felds wie beim Tippen – oder sofort, wenn es nicht ausgewählt war; ein nicht ausgewähltes Suchfeld bekommt dabei
  keinen Fokus (am Handy geht keine Tastatur auf). Strg+Z gleich danach holt den Text zurück.
- Technik: Das ✕ ist ein Hintergrundbild im Feld (kein zusätzliches Element, das Layout bleibt); der Tipp in seinen
  Bereich wird in der Capture-Phase der Wurzel abgefangen (`pointerdown`, `mousedown`, `click`). Felder ohne Platzhalter
  bekommen `placeholder=" "`, damit `:placeholder-shown` „leer“ erkennt.
- Seit 28.12.2026 (Version 1.51.2): Kommt kein `pointerdown` an, prüft `mousedown` den Tipp – am Handy schluckt der
  Griff zum Vergrößern niedriger Textfelder (unten rechts, für Finger rund 30 px groß) sonst die Berührung, nur
  `mousedown` und `click` kommen an. Das betraf vor allem niedrige Textfelder (etwa 2 Zeilen ohne `min-height`).
- Ohne ✕ bleiben Datum und Uhrzeit, Haken, Schieber und Dateiauswahl, schreibgeschützte Felder und Felder mit
  `data-pebs-x="aus"` – für Felder mit eigenem Knopf zum Leeren (hier keins).
- Erklärt zugeklappt unter „Wichtig zu wissen“ (Punkt „✕ zum Leeren“) und im Tab Buchungen unter „So funktioniert's“ (`_hilfeTab`, Punkt „✕ im Suchfeld“).

## Zeitgeber erst nach dem Start (ab 1.43.3, gemeinsamer Baustein)

- `nach_start.py` ist in allen Integrationen mit diesem Baustein gleich (Änderungen überall mitziehen): `async_call_later`
  und `async_track_time_interval` von dort statt aus `homeassistant.helpers.event` nehmen – `tests/test_nach_start.py`
  prüft das. Die Zeit läuft erst ab dem fertigen Start. Grund: Home Assistant wartet am Ende des Starts auf alle
  angemeldeten Aufgaben, höchstens 5 Minuten; das Einlesen hielt den Start so lange auf. Auch der erste Lauf beim Start
  gehört dahin – kein `hass.async_create_task` in `async_start`.
  Eingebaut in (Stand 27.12.2026): Assistent, Kostenaufstellung, Versicherungen, Strom & Wasser, Gehaltsabrechnungen,
  Kontoauszüge, Krankenkassenleistungen, Diabetes-Live, Hausanalyse, Garantieablaufliste, Google Play, Laborwerte,
  Einkäufe, Update-Überwachung, Grundlast, YouTube-Serien, FRITZ!Box-Infos, BVB-Infos, Geräteverwaltung. Bewusst nicht:
  YourLoops und Medikamente (Alarme und Erinnerungen sollen nach einem Neustart nicht später kommen), Warmwasser und
  Aquarium (Steuerung), Logs-Auswertung (misst den Start selbst); Fahrtenbuch und Dawarich warten schon selbst mit
  `async_at_started`; die übrigen haben beim Start keine solche Aufgabe.

## Getrennte Verbindungen zur NAS (ab 1.51.1, gemeinsamer Baustein)

- `verbindung.py` ist in peBs Strom & Wasser, Krankenkassenleistungen, Kontoauszüge und Versicherungen gleich (bis auf den
  ersten Satz; Änderungen in allen vier mitziehen). Anlass (27.12.2026): Kurz nach dem Start trennte die NAS
  Verbindungen; aiohttp wiederholt PROPFIND nicht von selbst, und `aiohttp.ClientError` ist kein `OSError`.
- `@nochmal` an jedem lesenden Abruf in `quellen.py` (neue ebenso): bis zu drei Versuche (`PAUSEN_S`), dann
  `Verbindungsfehler` (ein `OSError`). Nie an Aufrufe, die auf dem Server etwas ändern. Zeitüberschreitungen werden nicht
  sofort wiederholt.
- `koordinator._alles_holen` (Zeitplan): Gab es Ausfälle (`verbindung.ausfaelle()`), holt es nach `NACHHOLEN_S` alles noch
  einmal, höchstens `NACHHOLEN_MAX`-mal. Scheitert die Ordnersuche, wird ihr Ergebnis nicht gemerkt.
- Hier: `quellen.propfind` gibt nur noch None, wenn der Ordner fehlt; ist die NAS nicht erreichbar, bleibt der gemerkte
  Finanzguru-Ordner stehen (vorher galt das als „Ordner nicht lesbar“, und er wurde neu gesucht).
- Tests: `tests/test_verbindung.py`.

## Zahlen vom Menü bis zum Eintrag (ab 1.44.0, Regel für alle peBs-Karten)

- Wunsch des Nutzers: Jede Zahl im Menü führt über Tab → Reiter der Karte → Bereich bis zum einzelnen Eintrag; auf jeder
  Ebene ergibt die Summe die Zahl darüber. Keine Zahl neben der Kartenüberschrift. Orange (`.g-zahl`) zählt im Menü mit,
  `.g-zahl.grau` ist nur eine Anzahl. Die Zahl links, am Tab und die Farben setzt „peBs Menü-Zahlen“
  (`www/peBs-menue-zahlen/peBs-menue-zahlen.js` in Home Assistant, Liste KARTEN) – ändert sich hier, was zählt, dort mitziehen.
- Hier: `_tab_pruefungen` – `stufen` (Wichtig, Prüfen, Hinweise) mit `.g-summe` und `section.g-bereich`; die Zahl am Reiter
  bleibt `.tabs .zahl` (Summe = `sensor.pebs_kontoauszuege_hinweise`).

## Fragen an Claude als orange Zahl (ab 1.50.0, Regel für alle peBs-Karten mit „Claude fragen“)

- Wunsch des Nutzers (27.12.2026): Alles, was er in Home Assistant in ein Claude-Feld eingibt, bekommt eine orange Zahl
  und zählt in jedem Bereich mit, wo das geht – vom Absenden, bis die Antwort gesehen ist.
- Der Baustein „Weitergeben“ (gleich in allen peBs-Karten, Stand peBs Assistent 1.97.0) schickt beim Fragen den Reiter
  mit (`pebsReiter()` der Karte) und hat die Helfer `claudeAnzahl` (je Eintrag, Schlüssel wie bei
  `PebsWeitergeben.knoepfe`), `claudeJeReiter` (Fragen ohne oder mit unbekanntem Reiter zählen beim angegebenen Reiter,
  so ergeben die Reiter zusammen alle Fragen der Karte), `claudeZahl` (orange mit Sprechblase, `.pebs-claude-zahl`) und
  `claudeNeu` (in `set hass`: neu zeichnen, wenn sich die Zahlen ändern). Daten: `sensor.pebs_assistent_in_arbeit`,
  Attribute `claude_schluessel` und `claude_reiter`. peBs Menü-Zahlen färbt die Zahl grau, wenn „Fragen an Claude“ der
  Karte nicht mitzählt.
- Hier: `_cz(...ids)` (Zahl je Eintrag bzw. Summe eines Bereichs), Reiter über `claudeJeReiter` (ältere Fragen ohne Reiter bei „Übersicht“). Einträge: Hinweise (`hinweis:`), Buchungen (`buchung:`), Verträge (`vertrag:`), Steuer (`steuer:<Jahr>:<Art>`). Bereiche: Wichtig/Prüfen/Hinweise und Zurückgestellt/Erledigt in „Prüfungen“, „Wichtig“ in der Übersicht, Vertragsgruppen (Chips) und „Alle erkannten Verträge“, Steuerjahre. Hilfe: `CLAUDE_HILFE` oben in „So funktioniert's“ der Reiter mit „Claude fragen“.
- Neue Einträge mit „Claude fragen“ bekommen die Zahl ebenso, neue Bereiche die Summe ihrer Einträge.

## Dubletten (Regel für alle peBs-Integrationen, festgelegt am 27.12.2026)

- Wunsch des Nutzers: Vor jedem automatischen Anlegen oder Übernehmen prüfen, ob es das schon gibt.
  - Sicher doppelt: das neue Exemplar von selbst weg, das ältere bleibt mit allem, was daran hängt. Nur eine Meldung
    „… war eine Dublette“ – keine Aufgabe, zählt nirgends mit –, mit „Zurückholen“, wo es geht.
  - Unsicher: eine Frage „Ist das doppelt?“ mit Ja und Nein und beiden Dokumenten bzw. Einträgen direkt darunter
    (nebeneinander, am Handy untereinander). Nur dann eine Aufgabe.
  - Anderes Datum, anderer Betrag, andere Nummer oder eine andere Person im Haushalt: kein Doppel, keine Frage.
- Dokumente (Paperless, Synology Drive) prüft und löscht nur peBs Assistent; hier geht es um die eigenen Einträge.
  Vorbild: Repo peBs-ha-assistent, `dubletten_logik.py`, `dubletten.py`, in der Karte `_dublettenHtml` und
  `_dubletteFrageHtml` (dort in der CLAUDE.md: „Dubletten ab“).
- Stand hier (geprüft am 27.12.2026, nichts zu ändern): `buchungen.zusammenfuehren` übernimmt jede Buchung nur einmal –
  über die Buchungs-ID, sonst über den Inhalt; zwei gleiche Zeilen im selben Export sind zwei echte Buchungen. Zwei
  Buchungen nie von selbst zusammenlegen oder ausblenden: „Doppelt abgebucht?“ (`pruefungen.doppelte`) meint echtes Geld
  (Händler hat zweimal abgebucht) und bleibt immer ein Hinweis zum Prüfen.

## Aktualisieren-Knopf und „Zuletzt aktualisiert“ (feste Regel für alle peBs-Karten, 27.12.2026)

- Jeder Knopf, der Daten neu holt, nutzt den gemeinsamen Baustein `PebsAktualisieren` (Attribut `data-pebs-ak`, unverändert
  aus den anderen Karten): Solange es läuft, dreht sich das ⟳; danach kurz ✓ (grün) oder rot mit dem Grund. Holt die
  Integration von selbst Daten, setzt die Karte `data-pebs-ak="laeuft"`.
- Beim Knopf steht immer `pebsStand(zeit)`: „Zuletzt aktualisiert: TT.MM.JJJJ, HH:MM Uhr“ – mit Datum, nicht „Stand“,
  „heute“ oder „vor 5 Min.“. `zeit` ist der letzte gelungene Abruf der Integration; lädt der Knopf nur die Ansicht neu,
  der Zeitpunkt dieses Ladens. Nach dem Aktualisieren muss dort die neue Zeit stehen.
- `pebsStand` steht direkt hinter `PebsAktualisieren` und ist in allen peBs-Karten gleich.

## „Als Aufgabe angelegt“ auf jedem Gerät (Baustein „Weitergeben“, ab 1.8.0)

- Wunsch des Nutzers (8.12.2026): den Hinweis „Als Aufgabe angelegt: …“ auf jedem Gerät sehen, nicht nur auf dem, mit
  dem die Aufgabe angelegt wurde. Der Baustein gibt beim Anlegen `verweis` (= `PebsWeitergeben.schluessel`) und Frist
  bzw. Termin (`frist`, `geplant`, JJJJ-MM-TT) an peBs Familienaufgaben (ab 1.13.0); `verweiseLaden` holt
  `familienaufgaben.verweise` für alle Karten der Seite (höchstens einmal je Minute, sofort nach dem Anlegen) und
  ersetzt nur den Hinweis; `angelegt(k)`: Liste aus Familienaufgaben vor dem Speicher des Geräts, erledigt → „· erledigt“,
  gelöscht → kein Hinweis. Gleich in allen peBs-Karten mit diesem Baustein – beim Übernehmen in neue Karten mitnehmen.
  Beschreibung samt Abgleich für Karten mit älterem Baustein: CLAUDE.md im Repo peBs-ha-familienaufgaben.

## Veröffentlichung: Lizenz, Haftungsausschluss, keine echten Daten

Das Repo ist öffentlich. Seit 6.12.2026 gilt (so für alle peBs-Repos festgelegt):

- Lizenz MIT (Datei `LICENSE`). Die README endet mit dem Abschnitt „Haftungsausschluss“ (privates Hobbyprojekt,
  kostenlos und ohne Gewähr, Nutzung auf eigene Gefahr, darunter eine englische Zeile) – beim Überarbeiten der
  README stehen lassen.
- Tests, Beispiele und Kommentare nur mit erfundenen Namen und Orten (z. B. „Musterstadt“): keine echten Namen,
  Adressen, Koordinaten, Kennzeichen, Vertrags- oder Versichertennummern, Zugangsdaten oder Messwerte.

## Auswahllisten von A bis Z (gemeinsamer Baustein, ab 1.53.0)

- Regel für alle peBs-Karten (Wunsch des Nutzers vom 30.12.2026): alle Pull-Down-Felder alphabetisch von A bis Z – deutsch
  sortiert, Groß/klein egal, Umlaute beim Grundbuchstaben, Zahlen nach ihrem Wert.
- Baustein `PebsAz` (steht vor „✕ zum Leeren“, in allen peBs-Karten gleich – Änderungen überall mitziehen), eingebunden mit
  `PebsAz.anbinden(…)` direkt nach `PebsLeeren.anbinden(…)`. Er sortiert nach jedem Zeichnen jede `<datalist>` und jedes
  `<select>` mit dem Attribut `data-pebs-az`; die Auswahl bleibt erhalten. Oben bleiben Einträge mit leerem Wert („alle“,
  „automatisch“, „bitte wählen“), unten Einträge zum Neuanlegen (Wert beginnt mit „+“ oder „__“, oder ist „-“).
- Kein `data-pebs-az` bekommen Listen mit eigener Reihenfolge: Zeiträume, Jahre, Sortierung, Zustand, Einheiten, Stufen,
  Ja/Nein. Eine `<datalist>` mit eigener Reihenfolge bekommt `data-pebs-az="aus"`.
- Hier gekennzeichnet – `pebs-kontoauszuege-karte.js`: `data-filter="konto"`, `data-filter="kategorie"`, `data-auszug="konto"`, `name="wgneu"`.
- Neue Auswahllisten mit Namen (Personen, Kategorien, Konten, Gruppen …) immer mit `data-pebs-az` anlegen. Vorbild für
  Sortieren schon beim Erzeugen: peBs Geräteverwaltung (`az`, `azPaare`). Erklärt zugeklappt in der Hilfe der Karte
  („Auswahllisten von A bis Z“).

## Fragezeichen und Zahnrad (ab 1.54.0, gemeinsamer Baustein `PebsLeiste`)

- Regel des Nutzers für alle peBs-Karten (30.12.2026, Muster: peBs FRITZ!Box-Infos 1.14.0): Erklärungen stehen nur hinter
  einem Fragezeichen, Einstellungen nur hinter einem Zahnrad – beide rechts außen in einer schmalen Zeile über der Karte.
  Nur die Zeichen öffnen (nicht die Zeile, kein Pfeil nach unten). Der Bereich geht direkt darunter auf: Erklärungen grün
  umrandet, Einstellungen blau (`#1976d2`), Kopf- und Fußzeile in der Rahmenfarbe mit Pfeil nach oben, beide schließen auf
  ganzer Breite. Abschnitte der Erklärungen als kräftige Balken: „Zu den Einstellungen“ (nur solange sie offen sind),
  „Zum Reiter …“ (nur der gerade offene Reiter – nicht überall dieselbe Hilfe), „Allgemein“.
- Baustein `PebsLeiste` (Block „Fragezeichen und Zahnrad (gleich in allen peBs-Karten)“, Vorlage: peBs-ha-update-ueberwachung (ab 1.3.0)) –
  unverändert übernehmen. Er hält Zeile und Bereiche in einem eigenen Knoten (`#pl`) und setzt ihn nach jedem Zeichnen an
  den Anfang des Schattenbaums: `PebsLeiste.zeichnen(this, { hilfe, einst, einstHilfe, geaendert, neu })` direkt nach
  dem Zeichnen, vor dem Anbinden der Klicks. Offen/zu: `PebsLeiste.offen(karte, name)`, `PebsLeiste.oeffnen(…)`.
- peBs Menü-Zahlen (ab 2.14.0): `pebsEinstellungenPlatz()` gibt `PebsLeiste.platz(this)` zurück – bei offenen
  Einstellungen `#pl-mz`, sonst `null`. Dort stehen die Schalter „Im Menü mitzählen“; Menü-Zahlen zeigt für die Karte kein
  eigenes Zahnrad mehr. Hat die Karte keine eigenen Einstellungen, zeigt sie das Zahnrad nur, wenn Menü-Zahlen nachfragt.
- In dieser Karte:
  - `_darstellen()` gibt `_hilfeTab(this._tab)` und `_hilfeAllgemein()` an `PebsLeiste` (mit `neu`); in der Karte selbst stehen keine Erklärungen mehr.
  - Der Reiter „Import & Hilfe“ heißt nur noch „Import“ (Kennung `import` unverändert) – seine Knöpfe und Listen bleiben dort.
- Auf- und Zuklappen: gemeinsamer Baustein `PebsKlappen` (unverändert aus peBs News 1.10.0), eingebunden mit
  `PebsKlappen.anbinden(shadowRoot)` – Doppelpfeil rechts an jeder aufklappbaren Zeile, ganze Zeile antippbar, Zeile
  „Zuklappen“ am Ende; ausnehmen mit `data-pebs-klapp="aus"`. Keine eigene `summary::after`-Gestaltung in der Karte.
- Neue Erklärungen weiter mit `_hilfe(…)` im betroffenen Reiter schreiben – sie landen von selbst hinter dem Fragezeichen.
  Nicht wieder unten in den Reiter oder als eigenen Reiter „Hilfe“/„Einstellungen“ bauen.
- Geprüft am 30.12.2026 im Test-Browser (echtes Chrome mit nachgebautem Home Assistant: Fragezeichen, Reiterwechsel,
  Zuklappen, Platz für Menü-Zahlen übersteht das Neuzeichnen); im echten Home Assistant vom Nutzer noch nicht angesehen.

### Zeilenfarben, Version in der Kopfzeile (ab 1.54.1, Baustein `PebsLeiste` wie in peBs-ha-youtube 1.26.5)

- Aufklappbare Zeilen im grünen und blauen Bereich hinterlegt (`--pl-zeile` grau, `--pl-zeile-offen` hellgrün/hellblau, oben und „Zuklappen“ unten) und schmaler.
- Im blauen Bereich keine Trennlinien (`section`, `hr`) und kein Leerraum vor den Überschriften-Balken.
- Versionsnummer rechts in der Kopfzeile: Getter `pebsVersion` der Karte (oder `version` an `PebsLeiste.zeichnen`); eigene Versionszeilen in Erklärungen/Einstellungen entfernt.

## Entscheiden im peBs Assistenten (ab 1.55.0)

- Wunsch des Nutzers (31.12.2026/1.1.2027): Fragen und Entscheidungen stehen nur noch im Persönlichen Assistenten
  (peBs Assistent ab 1.114.0, „Zu entscheiden“). Aus dieser Integration: alle Hinweise (Übersicht „Wichtig“ und Tab
  „Prüfungen“ sind dieselbe Liste) und „Beendet“ an einer ausgebliebenen Zahlung. Es bleiben in der Karte (vom Nutzer
  bestätigt): „Doch als Umbuchung“/„Doch mitzählen“ an der Buchung, Vertrag bearbeiten – Korrekturen, keine Fragen.
- Regel „jedes Thema nur einmal“ (Nutzer, 1.1.2027): „Beendet“ ist keine eigene Gruppe, sondern die Aktion `beendet`
  am Hinweis zum selben Vertrag (Arten in `assistent.BEENDEN` = `BEENDEN_HINWEISE` der Karte). Der Knopf an der
  Terminzeile (`_terminZeile`) springt zu diesem Hinweis (`_beendenHinweis`); gibt es keinen offenen, bleibt „Beendet“.
- Logik: `assistent.py` (ohne Home Assistant, Test `tests/test_assistent.py`) – `gruppen()` (Wichtiges zuerst,
  zurückgestellte und abgeschlossene unter `verworfen`), `hinweis_antwort()`. Dienste `assistent_offen` /
  `assistent_entscheiden`; gespeichert wird über `async_antwort` (mit Notiz, meldet an den Verbund) bzw. bei
  `beendet` über `async_vertrag(…, {beendet: True})`.
- Karte: `_imBerater()` → `_hinweisHtml` zeichnet nur Titel, Stand, Details, „Im Berater entscheiden“
  (`_a_berater`, Sprung mit `eintrag: <Kennung>`) und „Buchungen“. Ohne Assistent bleibt die alte Bedienung.
- In der Karte erklärt unter „Wichtig zu wissen“ und im Tab „Prüfungen“.

## Zustand als helles Feld mit Liste (ab 1.56.0, gemeinsamer Baustein `PebsAuswahl`)

- Wunsch des Nutzers (1.1.2027): Auswahlfelder sollen überall aussehen wie „Gerätekategorie“ in peBs Geräteverwaltung –
  helles Feld mit Wert und Pfeil, darunter klappt die Liste auf. Vorlage war „Stand“ in peBs Hausanalyse Live 1.31.0; nach
  seiner Freigabe am 1.1.2027 in allen Karten mit Zustands-Auswahl in einem Rutsch eingebaut (Krankenkassenleistungen,
  Kontoauszüge, Strom & Wasser, Versicherungen, Google Play, Update-Überwachung, Logs-Auswertung, Assistent).
- `PebsAuswahl` steht vor „✕ zum Leeren“ und ist in allen diesen Karten gleich – Änderungen überall mitziehen. Eingebunden
  mit `PebsAuswahl.anbinden(this.shadowRoot, "select.st-wahl")` direkt nach `PebsLeeren.anbinden(…)`.
- Das `<select class="st-wahl">` bleibt im HTML der Karte und in den Tests, wie es ist: Der Baustein blendet es aus
  (`pebs-aw-quelle`), stellt dahinter `button.pebs-aw-knopf` und beim Antippen `.pebs-aw-box` (ab 9 Einträgen mit
  Suchfeld, Gruppen aus `<optgroup>`), setzt beim Antippen einer Zeile den Wert und löst `change` aus. Nach dem
  Neuzeichnen der Karte öffnet er eine offene Liste wieder (Schlüssel aus den `data-…`-Attributen des Felds).
- Weitere Auswahlfelder der Karte bekommen den Baustein über die Auswahl im zweiten Argument von `anbinden` – bisher
  bewusst nur der Zustand; die übrigen Felder (Zeitraum, Sortierung, Filter …) sind normale Auswahlfelder geblieben.
- Hilfe: „Wichtig zu wissen“ (Punkt „Zustand als helles Feld mit Liste“). Geprüft am 1.1.2027 nur der Baustein allein im
  Test-Browser (Handybreite), nicht diese Karte im Bild.

## Auswahl als helles Feld mit Liste (ab 1.57.0, gemeinsamer Baustein `PebsAuswahl`, Fassung 2)

- Entscheidung des Nutzers (1.1.2027, aus der Liste aller 166 Auswahlfelder): Nur die von ihm genannten Felder bekommen
  das helle Feld mit Liste wie „Gerätekategorie“ in peBs Geräteverwaltung – hier: Warengruppe bei der Zuordnung Warengruppe → Kategorie (`name="wgneu"`), dazu wie bisher der Zustand (`select.st-wahl`). Alle anderen Auswahlfelder
  (Filter, Sortierung, Person, Einstellungen, Einheiten …) bleiben normale Auswahlfelder – nicht von selbst umbauen.
- `PebsAuswahl` (Fassung 2) steht vor „✕ zum Leeren“ und ist in allen Karten mit diesem Baustein gleich – Änderungen
  überall mitziehen. Eingebunden mit `PebsAuswahl.anbinden(wurzel, "<Auswahl>")` nach `PebsLeeren.anbinden(…)`; welche
  Felder, steht nur in dieser Auswahl. Das `<select>` bzw. `<input list>` bleibt im HTML, der Baustein blendet es aus
  und löst beim Wählen `change` (bei Feldern auch `input`) aus.
- Fassung 2 kann: `<input list="…">` (Vorschläge als Liste, Neues über „Suchen oder neu …“, leeren über die erste
  Zeile; `data-pebs-aw-neu="aus"` = nur Vorhandenes), `<select data-pebs-aw-neu>` (Neues über das Suchfeld, die neue
  `<option>` trägt `data-pebs-aw-eigen`; der Wert des Attributs nennt eine Option, die nicht gezeigt wird),
  `data-pebs-aw-schmal` (nur so breit wie der Text).
- Geprüft am 1.1.2027: der Baustein allein im Test-Browser (Handybreite); diese Karte nicht im Bild.

## „Stimmt nicht“ und eigene Antworten (ab 1.58.0)

- Wunsch des Nutzers (1.1.2027): „stimmt nicht“ und eigene Antworten nicht nur in der Hausanalyse, sondern in jeder
  Karte mit „Stand“/„Zustand“. In einem Rutsch eingebaut in Krankenkassenleistungen, Kontoauszüge, Strom & Wasser,
  Versicherungen, Google Play, Update-Überwachung und Logs-Auswertung (Vorlage: peBs Hausanalyse Live 1.28.0).
- `hinweise.py` (Block gleich in allen diesen Integrationen – Änderungen überall mitziehen): Zustand `falsch`
  („stimmt nicht“, Alias `stimmt_nicht`; Abschluss ohne Tun; Verbund: ignoriert). Eigene Antwort = Dienst-Wert
  `eigen:<Text>` (höchstens 60 Zeichen): `deuten` (Muster `DEUTUNG`, Reihenfolge zählt) → Zustand, sonst „zu klären“;
  „später“ ohne Tag = 30 Tage. Der Text steht als `eigen` an der Antwort und im Stand (`stand()`).
- Dienstschema: Der Zustand nimmt zusätzlich `eigen:…` (`vol.Match`). Mit Assistent: `assistent.py` – `FORM_ZUSTAND`
  mit `falsch`, Feld `eigene_antwort` (geht vor dem Zustand).
- Karte: `AUFGABE_STATUS` mit „stimmt nicht“; `select.st-wahl` trägt `data-pebs-aw-neu` (Neues über das Suchfeld von
  `PebsAuswahl`), `_hStatusWahl` schickt dann `eigen:<Text>`; `statusWahl(st, spaeter, eigen)` zeigt die Gruppe „eigene
  Antworten“ aus `EIGENE_ANTWORTEN` (gesammelt aus den Hinweisen, die eine tragen – keine eigene Liste im Speicher).
- Seit 1.59.0 wird daraus gelernt und nach Unklarem gefragt (nächster Abschnitt) – bis dahin bewusst nicht.
- Test: `tests/test_stimmt_nicht.py`. Karte nur mit `node --check` geprüft, nicht im Bild.

## Aus Antworten lernen, nach unklaren fragen (ab 1.59.0)

- Wunsch des Nutzers (1.1.2027): Die Karten sollen immer aus seinen Antworten lernen, und bei unklaren eigenen Antworten
  soll der Persönliche Assistent nachfragen – in allen eigenen Integrationen mit „Stand“/„Zustand“.
- `lernen.py` (gleich in Krankenkassenleistungen, Kontoauszüge, Strom & Wasser, Versicherungen, Google Play,
  Update-Überwachung, Logs-Auswertung, Assistent – Änderungen überall mitziehen; Vorlage Hausanalyse 1.28.0/1.30.0):
  Speicher `daten["lernen"]` = `wissen` (Antworten von Hand mit „stimmt nicht“, Notiz oder eigenem Text, höchstens 300) und
  `eigene` (Bedeutungen). Dieselbe Sache = Kennung ohne Datum (`spur`) oder gleicher Titel ohne Zahlen (`titel_spur`, nur zum
  Anzeigen). Ab zweimal „stimmt nicht“ zur selben Kennung: mittlere Stufe → Info, wichtige nie. Wird eine Antwort ersetzt
  oder zurückgenommen, fällt ihr Eintrag weg (`@lernend`).
- Unklar (`hinweise.deuten` leer) → Gruppe `antworten` in `assistent_offen` („Was bedeutet deine Antwort …?“, nur wenn es
  etwas zu fragen gibt); die Wahl gilt für alle gleichen Antworten, steht in `hinweise.GELERNT` und geht als Ereignis
  `pebs_antwort_bedeutung` an die anderen peBs-Integrationen – jede Frage nur einmal.
- Hier: `async_berechnen` und `_antworten_uebernehmen` → `lernen.anwenden`; `async_antwort` trägt `@lernend`. Zurückgestuft
  wird `schwere` mittel → info.
- Karte: `wissenHtml` (blauer Kasten `.pebs-wissen`, Feld `wissen.satz`). Erklärt unter „Wichtig zu wissen“ („Lernt aus deinen
  Antworten“) samt Aufbewahrung. Neue Integrationen mit Hinweisen: `lernen.py` ebenso einbauen.
- Test: `tests/test_lernen.py`.

## Jede Frage bringt ihre Belege mit (ab 1.60.0)

- Regel des Nutzers vom 2.1.2027 für alle peBs-Integrationen: Was er entscheiden soll, muss er dort ansehen können, wo er
  entscheidet – Dokumente, Buchungen, Messwerte, Quellen. Kein „ansehen in der Karte“, kein bloßer Dateiname; und erst
  selbst nachsehen, dann fragen. Neue Fragen ohne Belege nicht ausliefern (Prüfung: `pebs_assistent.fragen_pruefen`).
- `assistent.gruppen(…, suchen)`: `abfrage(h)` (der `filter` des Hinweises, sonst Vertrag bzw. `buchungen`) →
  `koordinator._buchungen_zu` (`buchungen.suchen`) → `details` mit bis 12 Buchungen (`buchung_zeile`; zugeordnete Rechnung
  als `dokument`). „Zweck unklar“: je Buchung ein Textfeld, Aktion `zweck` speichert sie als Notiz.
  Neue Hinweise in `pruefungen.py` brauchen `filter`, `vertrag` oder `buchungen`. Test: `test_belege_in_der_frage`.

### „Was bedeutet deine Antwort …?“ zeigt die Hinweise dazu (ab 1.60.1)

- `lernen.py` (gleich in allen Integrationen damit): Die Frage bringt unter `details` die Hinweise mit, bei denen so geantwortet
  wurde – Titel, Tag, Text, Notiz (Regel vom 2.1.2027: Jede Frage bringt alles zum Beantworten mit).

## Kassenzettel fehlt, Tankungen an der Buchung (ab 1.61.0)

- Anlass (Nutzer, 2.1.2027): Unter einer Buchung mit Kassenzettel stand eine Tankbuchung ohne jeden Hinweis – „sieht
  unfertig aus“, und er wusste nicht, ob der Beleg irgendwo liegt. Regel: Eine Zahlung im Laden zeigt ihren Beleg oder sagt,
  dass er fehlt, und bietet dort gleich den Weg (hochladen, suchen, gibt es nicht).
- `einkaeufe.beleg_erwartet` (Kartenzahlung; bei Kreditkarten und Lastschriften nur Laden-Kategorien; nicht Umbuchung,
  Vertrag, PayPal, Sammelhändler, Google, Bargeld) → `erwartet_setzen` (`_beleg_soll` „neu“/„alt“, Grenze `FEHLT_TAGE`,
  nach den Verträgen) → `beleg_fehlt(b)` live gegen `_BELEGE`. Neue Belegquelle: in `_BELEGE` ergänzen. In `kurz`
  `beleg_fehlt`, `ohne_beleg`; Dienst `buchung` Feld `ohne_beleg` („Gibt es nicht“); Filter `einkauf: fehlt`; Übersicht
  `einkaeufe.fehlt_anzahl`/`fehlt_summe`. Zählt bewusst in keiner orangen Zahl mit (gestrichelte graue Marke) – es sind
  viele, auch Zahlungen der Familie.
- `tanken.py`: Tankungen aus peBs Fahrtenbuch (`fahrtenbuch.liste` → `tankungen`, `assistent_offen` → Gruppe
  `tankzahlungen`) an die Buchung: `_tankung`, `_tank_offen`; gleiche Regel wie dort in `konto.py` (5 Cent, 3 Tage, ab 10 €)
  – dort mitziehen. `koordinator._tanken_holen` nie unter der Sperre aufrufen (das Fahrtenbuch fragt dabei selbst
  `buchungen` ab). Änderungen kommen über das Dispatcher-Signal `fahrtenbuch_aktualisiert` ohne neue Auswertung
  (`_tanken_neu`). `zweck._beleg` nennt Liter und Preis. Der Tankbeleg öffnet sich über `/api/fahrtenbuch/beleg/<id>`.
- `einkaeufe.zuordnen`: Bon ohne Zahlungsart (Karte, bar und Gutschein 0) zählt mit der Summe, aber nur mit dem Laden im
  Text; `_mit_trinkgeld` (Restaurant-Kategorie, Laden im Text, bis `TRINKGELD_MAX` mehr, genau ein Treffer) →
  `grund: "trinkgeld"`, `trinkgeld`.
- Karte: `_fehltHtml`, `_belegTreffer` (Dienst `pebs_assistent.beleg_suchen`, nur Treffer mit dem Betrag), `_tankungHtml`,
  `_dateiZeigen` (gemeinsame Ansicht des Assistenten ab 1.122.0, sonst neues Fenster). Von Hand gewählte Belege hängen mit
  `quelle: "paperless"` und der Paperless-Kennung an der Buchung. Signierte Links nie kürzer als `expires: 3600` (Regel für alle
  peBs-Karten, in 1.61.0 übersehen, behoben in 1.62.1): Abgelaufene zählen als falsche Anmeldung und können die Adresse sperren. „Tankbeleg“ heißt es nur, solange die Zahlung im
  Fahrtenbuch offen ist (`tank_offen`) – dort Verworfenes (Shop, Waschanlage) ist ein gewöhnlicher Kassenzettel.
- Tests: `tests/test_beleg_fehlt.py`; im Test-Browser (echtes Chrome, erfundene Daten) bedient und angesehen.

## Lücken im Export, „Regelmäßig oder Einzelfall?“, „Für dich“ (ab 1.62.0)

- Anlass (Nutzer, 2.1.2027): „Lücken im Export“ und „Abgleich mit Finanzguru“ nannten nur Zahlen und Namen – er wusste nicht,
  woher sie kommen und was er tun soll. Beim Nachrechnen waren von 16 „Lücken“ 15 keine, und der Betrag der echten war falsch.
- Regel für jeden Abschnitt, der nicht selbst eine Frage ist: erst ein Satz, was geprüft wird, dann `_fuerDich(art, text)`
  (nichts = grün, kann = blau/freiwillig, frage = orange mit Sprung in den Berater). Keine Liste ohne diese Angabe. Unter den
  Hinweisen trennt `.nur-info` den Teil „nur zur Information“ ab.
- `buchungen.salden`: Die Buchungen eines Tages stehen in beliebiger Reihenfolge im Export. `_tagesende` sucht den Endstand, von
  dem aus die Summe des Tages aufgeht; bei mehreren entscheidet der Anschluss an den nächsten Tag. Vorher galt am ersten Tag der
  erste Treffer und nach einer Lücke die zuletzt gelesene Zeile → erfundene Lücken, falscher Betrag und falscher
  Kontostand (Kachel „Kontostand“). Je Lücke `differenz`, `vorher`, `weiter`. Krypto-Konten (`konto_typ` „Krypto“) haben nie
  Lücken (`ungeprueft`).
- `pruefungen.luecken_einordnen` → `lage`: „wartet“ (weniger als `LUECKE_WARTEN` Tage vor dem neuesten Export – Finanzguru liefert auch
  angekündigte Buchungen mit Datum in der Zukunft), „offen“ (nur dann ein Hinweis, `luecken`), „alt“ (> `LUECKE_ALT`). Neueste
  zuerst – vorher fielen echte Lücken hinter vielen falschen aus der Liste der Hinweise heraus.
- `pruefungen.fraglich`/`vertrag_fraglich`: Hinweis „Regelmäßig oder Einzelfall?“ (bis 1.67 „Ist das ein Vertrag?“) nur in zwei engen Fällen (siehe dort), Antwort im Berater
  `erledigt` (ein Vertrag), `regelbuchung` (ab 1.68.0, siehe unten) oder `kein_vertrag` (Einzelfall → `async_vertrag(ignorieren)`). `vertraege.erkennen` setzt dafür `mit_nummer`.
  Nicht weiter fassen, ohne die Zahl der Fragen an echten Daten zu prüfen (bei ihm genau zwei).
- `finanzguru_abgleich`: je Zeile `grund` und bei Zweifeln `frage` (Kennung des Hinweises). Karte: `_lueckenAbschnitt`,
  `_abgleichAbschnitt` (zwei `<details class="ab-liste" data-hilfe>`; offen/zu merkt `_klappMerken`), „Einzelfall“ mit „Rückgängig“
  (`_a_keinvertrag`, `_a_dochvertrag`).
- Tests: `tests/test_luecken.py`; im Test-Browser (echtes Chrome) bedient und angesehen.

## Aufklappen statt Springen, Doppelpfeil an jeder Zeile (ab 1.63.0)

- Regeln des Nutzers (2.1.2027) für alle peBs-Karten: (1) „So wenig wie möglich rumspringen“ – was er antippt, öffnet sich
  genau dort als aufklappender Bereich; springen darf nur der Weg in den Persönlichen Berater. (2) Jede aufklappbare Zeile
  hat rechts einen Doppelpfeil (kein einfacher Pfeil links – der sieht aus wie ein Haken), reagiert auf ganzer Breite und
  hat unten eine Zeile „Zuklappen“, ebenfalls auf ganzer Breite.
- Baustein `PebsKlappen` (Stand 02.01.2027, gleich in allen Karten) kann das auch für Bereiche mit eigenem Verfahren:
  `${PebsKlappen.kopf(offen)}` in die Zeile oben (`kopf(offen, true)` mit dem Wort „aufklappen“, `kopf(offen, false, true)`,
  wenn der Inhalt in derselben Zeile steckt), `${PebsKlappen.fuss('data-aktion="…"')}` ans Ende mit denselben data-Angaben,
  `${PebsKlappen.kopfKlein(offen)}` an kleine Knöpfe. Keine eigenen `mdi:chevron-up/down` mehr in solche Zeilen.
- In dieser Karte: `_zuBuchungen(werte)` ist der einzige Weg zu Buchungen. Es klappt sie unter dem angetippten Element auf
  (`this._ein`: Nummer → Auslöser, Filter, Antwort; `_einZeichnen` setzt die Bereiche `.ein` nach jedem Zeichnen neu, auch
  Bereiche in Bereichen; `_einPre` trennt aufgeklappte Buchungen innen und außen). Nur die Liste im Tab „Buchungen“ selbst
  wird weiter gefiltert. Neue Auslöser: Aktion in `EIN_AKTIONEN` eintragen und `_zuBuchungen` rufen. Nach `_laden` holt
  `_einNeu` die offenen Bereiche neu. Unter „Nächste Zahlungen“ und den Kacheln steht der Vertrag selbst mit dabei.
- Übersicht: Kachel „Offene Hinweise“ und „alle …“ zeigen die Hinweise dort. „In peBs Einkäufe“ bleibt als Weg in die
  andere Karte; Artikel und Bon sind an der Buchung schon zu sehen.
- `PebsVerbund`: „Dazu in anderen Integrationen“ zeigt Buchungen dort (`PebsVerbund.buchungen(karte, id, filter, text)`).
- Geprüft im Test-Browser (echtes Chrome, erfundener Haushalt aus `tests/beispiel.py`): jeder Auslöser in jedem Tab öffnet
  sich an Ort und Stelle, der Tab wechselt nie.

## Import nachkontrollieren (ab 1.64.0)

- Wunsch des Nutzers (2.1.2027): nach einem Import irgendwo bei „Finanzen“ › „Kontoauszüge“ die Zahl der neuen Buchungen
  sehen, und im Tab „Import“ je Datei prüfen können: wirklich neu (hervorgehoben), insgesamt in der Datei, ob es ein Problem
  gab – dann mit Zeile und Datenzeile, sonst nichts davon.
- Logik: `importe.py` (ohne Home Assistant). Neue Buchungen hängen am Import (`uids` aus `buchungen.zusammenfuehren`,
  `gesehen` = Zeit oder None); mehr als `MAX_UIDS` auf einmal ist der erste Import und zählt nicht. Ersetzt Finanzguru eine
  davon, zählt sie nicht mehr (`ersetzt`). Zählung seit 1.67.0 am Reiter „Buchungen“, siehe „Neue Buchungen hochzählen“. Probleme hängen an der Datei (`daten["dateien"][Pfad]`), angesehene Kennungen in
  `daten["import_gesehen"]`: Jeder Export enthält alle Buchungen von Anfang an, dieselbe Zeile steht im nächsten wieder drin –
  deshalb zählt sie über `finanzguru._problem_kennung` (ohne Zeilennummer) nur einmal.
- `finanzguru.lesen` liefert dazu `zeilen`, `probleme` (zeile wie in Excel, gruende, uebernommen, daten, kennung; höchstens
  `MAX_PROBLEME`), `probleme_anzahl`, `nicht_uebernommen`. Vorher fielen Zeilen ohne lesbaren Tag oder Betrag still weg. Strom &
  Wasser (ab 2.11.0) und Versicherungen (ab 1.45.0) haben diese Fassung seit dem 2.1.2027 auch.
  `_datenzeile` verdeckt IBANs und Kontonummern – neue Spalten mit solchen Angaben dort ergänzen.
- `koordinator`: `da`/`groesse`/`geaendert` je Datei bei jedem gelungenen Auflisten; `fehler` (mit `fehler_verbindung`) bei
  Misserfolg, wird jedes Mal neu versucht und zählt nur, wenn die Datei selbst unlesbar ist. `_nachpruefen` sieht Dateien aus der
  Zeit vor 1.64.0 einmal durch, ohne sie neu zu übernehmen – deshalb `LESER_VERSION` nicht erhöht (das hätte alle Exporte neu
  importiert). `importe.umstellen` trägt beim Laden die neuen Buchungen früherer Importe nach (über `erstmals`).
- Dienst `import_gesehen` (importe, probleme, rueckgaengig; ohne Angabe alles); Teile `importe`, `dateien`, `import_probleme` von
  `daten` sind live. Sensor `neue_buchungen` (Attribut `probleme`) – daraus liest peBs Menü-Zahlen (ab 2.20.0) je einen Unterpunkt an
  den Reitern „Buchungen“ und „Import“, die Bereiche der Karte tragen dafür `data-anker="zg:importneu"`/`"zg:importprobleme"`.
- Karte: `_importProbleme` (oben, nur bei Problemen; der Abschnitt „Neu importiert“ entfiel mit 1.67.2), `_dateiZeile`, `_problemHtml`, `_neuZahl` (grün = neu, bewusst nicht orange:
  Orange zählt im Menü mit), Aktion `importbuchungen` klappt die neuen Buchungen an Ort und Stelle auf. „Letzter Import“ war nach
  jedem Neustart „–“ (stand nur im Arbeitsspeicher), kommt jetzt aus dem Verlauf.
- Tests: `tests/test_importe.py` (auch der Ablauf im Koordinator); im Test-Browser mit erfundenen Daten bedient und angesehen.

## Keine Zeile still weglassen (ab 1.65.0, Grundregel)

- Grundregel des Nutzers (2.1.2027), „die immer zu beachten ist bei allem, was du machst“: niemals eine Zeile, die nicht lesbar
  ist, weglassen, ohne ihn zu fragen – sonst gehen Buchungen verloren. Ziel dahinter: Die Summe je Konto soll der in seiner
  Banking-App entsprechen. Gilt für jedes Einlesen in jeder peBs-Integration. Neue Leser also nie mit `continue` oder
  `return None` still überspringen, sondern zählen, merken und fragen.
- `finanzguru.lesen`: Zeilen ohne Buchung stehen **alle** in `probleme` (`MAX_OHNE` nur gegen ganz kaputte Dateien) und tragen
  `teil` (`_buchung(roh, teil=True)`, das Lesbare). Gleich aussehende Zeilen bekommen eigene Kennungen (`-2`, `-3` …).
  `MAX_PROBLEME` gilt nur noch für übernommene Zeilen mit fehlender Angabe.
- `importe.py`: `daten["import_zeilen"]` = {Kennung: {art buchung|keine, uid, zeit}}. `antwort` (dazu „bekannt“ = die Buchung mit
  dieser ID steht aus einem früheren Export schon da), `zeilen_offen`, `zeile_uebernehmen` (gleicher Tag, Konto und Betrag schon da:
  `frage`, dann mit `trotzdem`), `zeile_keine`, `zeile_offen` (nimmt auch die Buchung zurück). „Gesehen“ und „Alle als gesehen“ wirken
  auf solche Zeilen nie, auf eine ganze unlesbare Datei nur einzeln.
- `behalten` → `zusammenfuehren(…, behalten)`: Ihre Buchungen gelten nicht als entfernt, solange die Zeile im Export unlesbar
  dasteht. Wird sie lesbar, gilt der Export (`von_hand` fällt weg, Tag und Betrag von dort) – erkannt an ID oder Inhalt, nichts doppelt.
- Frage im Berater: eigene Gruppe `import_zeilen` (`assistent.zeilen_gruppe`) mit ganzer Zeile und Formular. `luecke_zu`: Passt genau
  eine Lücke im Kontostand, ist der Betrag vorgeschlagen; die Lücke bekommt `lage` „zeile“ und fragt nicht selbst (jedes Thema nur
  einmal, `pruefungen.luecken_einordnen(…, zeilen)`).
- `teil` geht nie an die Karte (Prüfsummen der Konten). Karte: `berater|<Kennung>|import_zeilen`, Marke „von dir ergänzt“ (`von_hand`).
- Strom & Wasser (ab 2.11.0) und Versicherungen (ab 1.45.0) lesen seit dem 2.1.2027 ebenso und zählen unlesbare Zeilen in ihrer Karte;
  gefragt wird nur hier. Am 2.1.2027 ebenso durchgesehen und umgebaut: Einkäufe (1.24.0), Gehaltsabrechnungen (1.30.0),
  Krankenkassenleistungen (1.33.0), Bestellliste (1.23.0), Assistent (1.128.0). Einen Hinweis, sobald ein Konto im Export nicht mehr
  aktualisiert wird, will der Nutzer nicht („das sehe ich“, 2.1.2027) – nicht wieder vorschlagen.
- Tests: `tests/test_importe.py`.

## Volle Breite

Regel des Nutzers (30.12.2026) für alle peBs-Karten: Die Karte nutzt immer die ganze Breite, passend zum Gerät. Keine feste
Höchstbreite (`max-width` in Pixeln) und kein `margin: 0 auto` am äußeren Rahmen (`:host`, `ha-card`, äußerster Behälter); begrenzt
werden dürfen nur Teile im Inneren. Steht eine Karte allein auf einer Ansicht, gehört sie in eine Ansicht vom Typ `panel`.
In der Karte hinter dem Fragezeichen erklärt („Volle Breite“).

## „Kassenzettel ansehen“ an Ort und Stelle (ab 1.66.0)

- `_a_bondok` zeigt den Kassenzettel in der gemeinsamen Ansicht des Assistenten (`ansehen` mit `dokument`), statt dorthin zu springen;
  Feld `sprung` → Knopf „Im Assistenten“ in der Ansicht (ab Assistent 1.127.0). Der Titel einer zugeordneten Rechnung bleibt der
  Sprung in den Assistenten (Rechnung ↔ Buchung in beide Richtungen).

## Neue Buchungen hochzählen (ab 1.67.0)

- Wunsch des Nutzers (2.1.2027): Die neue Buchung selbst ist markiert, gibt das an ihr Konto weiter und dieses an den Reiter, „sodass das
  einfach nach oben mitgezählt wird“. Kette: Marke „neu“ an der Buchung → Konto in „Neu dazugekommen“ (oben im Tab „Buchungen“) →
  Reiter „Buchungen“ → Tab „Kontoauszüge“ → „Finanzen“ links. Jede Stufe ist die Summe darunter; gezählt wird nur auf diesem einen Weg.
  Im Tab „Import“ zählen nur die Probleme. Ab 1.67.2 stehen neue Buchungen dort auch nicht mehr oben (Nutzer, 2.1.2027: „da der Import
  ja fertig ist, müsste er auch nicht mehr angezeigt werden“) – nicht wieder einbauen; die grünen Zahlen in „Status“, „Dateien“ und
  „Importe“ bleiben zum Nachkontrollieren.
- `importe.neue(daten)` → Teil `neu` von `daten`: [{konto, ids, summe}], live, A bis Z. Einzeln gesehen: `gesehen_uids` am Import; mit der
  letzten bekommt der Import `gesehen`. Dienst `import_gesehen` Feld `buchungen`, Antwort `buchungen` für „Rückgängig“.
- Karte: `_neu()` (Menge der Kennungen, daraus entsteht die Marke beim Zeichnen – kein Feld an der Buchung), `_neuAbschnitt`
  (`.neu-ort`: Buchungen klappen auch im Tab „Buchungen“ dort auf statt die Liste zu filtern), `_a_neukonto`, `_a_neugesehen`,
  `_gesehenSetzen` (auch für Probleme im Tab „Import“), `_neuKonto(name)` („3 neu“ an Kontonamen in Auszug, Kachel, Analysen).
- Tests: `tests/test_importe.py`.

## Rückweg aus dem peBs Assistenten (Erklärung ab 1.67.1)

- Regel des Nutzers vom 2.1.2027 für alle peBs-Karten: Ein Sprung in den Berater endet genau beim Eintrag, „Zurück zu …“ und die
  Zurück-Geste führen wieder an dieselbe Stelle hier – ist der Eintrag dort erledigt, zum nächsten.
- Das macht allein `pebs-rueckweg.js` im Repo peBs-ha-assistent (ab 1.126.0, Abschnitt „Sprung direkt zum Eintrag“ in dessen
  CLAUDE.md); hier ist dafür kein Code nötig. Voraussetzung: Der Knopf trägt die Kennung in einem `data-`Merkmal, und dieselbe geht
  als `eintrag` an `oeffnen`. Neue Felder für Reiter oder Filter dort in `FELDER` aufnehmen oder in `pebsZustand()` nennen.
- Erklärt hinter dem Fragezeichen („Sprung in den Berater – und genau dorthin zurück“); `werkzeuge/karten_pruefen.py` prüft das.

## Regelmäßige Buchungen ohne Vertrag (ab 1.68.0)

- Anlass (Nutzer, 2.1.2027, zur Frage „Ist das ein Vertrag?“ beim Finanzamt): „Nein, es ist eine regelmäßige Buchung“ – der
  Steuerausgleich kommt jedes Jahr, mal als Gutschrift, mal als Abbuchung, immer mit anderem Betrag; als erwartete Buchung gilt die
  letzte Zahlung. „Vertrag“ sei als Wort dafür zweckentfremdet. Vorher gab es nur „Vertrag“ oder „Kein Vertrag“ (= ignorieren), und
  erwartet wurde der mittlere Wert der letzten drei Zahlungen.
- Merksatz: Nicht alles, was wiederkommt, ist ein Vertrag. In neuen Texten für wiederkehrende Zahlungen nicht „Vertrag“ als
  Oberbegriff nehmen, sondern „regelmäßige Buchung“ bzw. „Eintrag“. Der Tab heißt
  seit 1.69.0 „Regelmäßige Buchungen“ (seine Wahl, 2.1.2027: „Also wenn, dann regelmäßige Buchungen“); Kennung `vertraege` (Reiter, Dienst,
  Felder, Sensor) unverändert. Oberbegriff „regelmäßige Buchung“, darunter Verträge und Einträge mit der Marke „kein Vertrag“
  (`regelbuchung`); Bereich der Hinweise = `pruefungen.BEREICH`. Ältere Abschnitte hier nennen den Tab noch „Verträge“.
- Landeskassen zählen ab 1.69.0 nur mit Einkommensteuer im Verwendungszweck (`_LANDESKASSE`): In 1.68.0 galten auch Gebühren an die
  Landesoberkasse als Steuerausgleich. Aufgefallen erst an den echten Daten – neue Muster für Gegenparteien immer nach dem Neustart
  am Ergebnis prüfen (Anzahl und Saldo des Eintrags gegen die Buchungen).
- `vertraege.steuerausgleich` (Gegenpartei Finanzamt, ohne Kfz-, Grund-, Umsatzsteuer, Vorauszahlungen, Säumniszuschläge) →
  `_steuerausgleich` in `erkennen` vor allen Gruppen: Plus und Minus in einer Reihe (sonst trennt `_gruppenschluessel` nach Richtung),
  Nachträge binnen `REGEL_ZUSATZ` Tagen sind `zusatz`. Die Kennung bleibt über gemeinsame Buchungen (`ids_vergeben`) dieselbe.
- Eigene Angabe `anpassungen.vertraege[id].regelbuchung` (Dienst `vertrag`, Berater-Aktion `regelbuchung`, Haken am Eintrag):
  `regelbuchungen_anwenden` rechnet den Eintrag neu und nimmt über `_gegenrichtung` Zahlungen derselben Gegenpartei mit anderem
  Vorzeichen dazu, wenn sie im Takt liegen. `False` = ausdrücklich abgewählt (auch beim Steuerausgleich).
- `_vertrag(…, regel=True)`: `betrag`, `richtung`, `tag` von der letzten Zahlung, `variabel` True, keine Preisänderungen; `saldo`,
  `verlauf_vz` und `spanne` mit Vorzeichen, `plus_minus`. Gewartet wird so lange, wie die Termine bisher schwankten (`_schwankung`);
  danach Hinweis `ausgeblieben` als „Noch nicht da: …“ (Stufe info, Antwort „Kommt nicht mehr“).
- Für alle Einträge gilt seitdem: halbjährlich und jährlich ist auch bei „variabel“ die letzte Zahlung der erwartete Betrag.
- Karte: Marke „kein Vertrag“, `_vSumme` (Saldo mit Vorzeichen), Terminzeile und Kalender „wie zuletzt, kann Plus oder Minus
  werden“. „Kein Vertrag“ heißt jetzt „Einzelfall“ (weiter `ignorieren`).
- Tests: `tests/test_regelbuchung.py`.
- Reiterleiste (ab 1.69.1, `_reiterHalten`): Mit dem längeren Namen ist sie rund 1080 px breit und passt auf dem Tablet neben dem Menü
  nicht mehr ganz hin. Sie behält beim Neuzeichnen ihre Stelle und zeigt nach einem Wechsel den gewählten Reiter ganz.

- Ab 1.68.1: auch unter „Kartenzahlung laut Bon, aber keine Buchung“ (Kassenzettel, Reiter „Kategorien“) steht der Kasten
  „Für dich“. In den anderen Karten ist er seit dem 2.1.2027 der gemeinsame Baustein `PebsFuerDich`; hier bleibt `_fuerDich`.
