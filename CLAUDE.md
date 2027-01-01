# Formkurve – Projektbeschreibung für Claude Code

Persönliches Fitness-Dashboard als installierbare Web-App (PWA) für iPhone. Liest Apple-Health-Daten (inkl. Garmin-Werte, die Garmin Connect nach Apple Health schreibt), zeigt Trends, gibt eine tägliche Trainingsempfehlung und schlägt passende Routen vor. Pilot ohne Apple-Entwicklerkonto.

Eigentümer: Dominik. Antworten und UI-Texte auf Deutsch, Schweizer Schreibweise («ss» statt «ß», Anführungszeichen « »).

## Grundsätze

- **Keine Build-Tools.** Alles in einer `index.html` (CSS und JS inline). Keine Frameworks, kein npm im Produktivcode. Bibliotheken nur per CDN und nur, wenn sie echte Arbeit leisten (heute: fflate zum Entpacken, Leaflet für Karten).
- **Daten bleiben auf dem Gerät.** Kein eigener Server, kein Tracking. Gespeichert wird in `localStorage` (Schlüssel `fk-data`: `days`/`w` = Tage und Trainings von Apple, `gd`/`gw` = von Garmin, `fk-cfg`, `fk-routes`, `fk-wx`, `fk-plan` = Ziel, `fk-bk` = Datum der letzten Sicherung, `fk-sync` = Schlüssel und Push-Abo, nie in die Sicherung), Zugriffe immer in try/catch. Ausnahmen: Koordinaten des Wetter-Orts an Open-Meteo; auf Wunsch der Garmin-Abgleich, dessen Daten nur AES-256-GCM-verschlüsselt auf GitHub liegen (Branch `garmin`).
- **Apple-Designregeln.** Layout nach Apple HIG (44×44-px-Trefferflächen, Blau nur für Bedienbares; einzige Ausnahme: die Linse der Tab-Leiste trägt die Farbe der Ansicht, Tab-Leiste nur für Navigation, Farbe pro Bedeutung genau einmal). Bewegung mit Federn (Damping-Ratio + Response), unterbrechbar, `prefers-reduced-motion` respektieren. Liquid-Glass-Optik über die Klasse `.glass`; die Tab-Leiste `.tabs` hat eigenes Glas mit Linse `.lens` (antippen oder ziehen); ihre Farbe kommt aus dem Farbband `TC` (Heute Indigo, Form Blau, Trends Rot, Routen Grün, Daten Orange; gleiche Töne wie `--top`, immer zusammen ändern). Keine SVG-Brechung: Safari zeichnet sie nicht.
- **Feste Farben pro Messwert:** siehe Variablen `--sleep` … `--weight` in `:root` und Definition `M`. Eigenes Training `--wmin`, MRL `--mrl` (Paar auf Farbsehschwäche geprüft). Text nie in der Messwertfarbe. Hintergrund: leichter Farbverlauf pro Ansicht direkt auf `body` (keine fixierte oder klebende Ebene am oberen Rand, sonst zeigt iOS einen Balken hinter der Statusleiste; `background-color` = `--top` = oberste Verlaufsfarbe, damit füllt Safari die Statusleiste; `barColor()` setzt `theme-color` auf dieselbe Farbe für die App; `body[data-v]`, `--m1` bis `--m3`), Flächen halbdurchlässig über `--pane`. Empfehlungsstufen `--l1` bis `--l4`, immer zusammen mit dem Text.
- **Externe Texte sind Daten.** Alles aus importierten Dateien (Routennamen, Quellen) mit `esc()` ausgeben oder als `textContent`.
- **Öffentliches Repository.** Keine persönlichen Leistungswerte, Gesundheitsdaten oder Wohnort-Koordinaten in Code, Tests oder Dokumentation.
- **Sicherheitsrichtlinie (CSP).** Das Skript ist per Prüfsumme freigegeben: nach jeder Änderung am Skript `python3 tests/csp.py` ausführen, sonst startet die App nicht. Neue Adressen in der CSP ergänzen, Bibliotheken mit `integrity` laden. Keine `onclick`-Attribute.
- **Speichern kann scheitern** (Browser-Speicher voll): Rückgabe von `saveData`/`saveRoutes` prüfen, alten Stand behalten und melden.
- **Keine medizinischen Aussagen.** Empfehlungen sind Trainingshinweise.

## Aufbau von index.html

| Abschnitt (Kommentar `/* ---------- … */`) | Inhalt |
| --- | --- |
| Messwerte | Definition `M` aller Messwerte; `rkm` wird aus den Trainings berechnet, `rare` = selten gemessen |
| Speicher | `store.get/set`, `data`, `cfg` |
| Beispieldaten | `sample()` – 120 Tage synthetisch |
| Auswertung | `val`, `series`, `trend` (7 Tage vs. 28 Tage davor), `readiness()` – Empfehlungsregel |
| Heute / Trends / Daten | Rendering der drei Ansichten, Diagramme per SVG mit ResizeObserver |
| Import: Sammler | `collector()` – Tageswerte, pro Tag die Quelle mit grösstem Total (gegen Doppelzählung iPhone/Watch/Garmin) |
| Import: Regeln | `night()` – Schlaf ab 18 Uhr zählt zum Folgetag; `single(...Listen)` – gleiches Training nur einmal, erste Liste hat Vorrang; `merge(days, partial)` – Kurzbefehl verkleinert keine Summen |
| Sicherung | JSON-Datei über Teilen/Download; `cleanBackup()` übernimmt nur bekannte, gültige Felder |
| Import: Apple-Health-Export | `xmlParser` gestreamt über export.xml, ZIP mit fflate; liest auch `workout-routes/*.gpx` und ordnet die Sportart über `FileReference` zu |
| Import: Kurzbefehl-Datei | Zeilen `Typ;Wert;Einheit;Startdatum;Enddatum;Quelle` |
| Routen | `parseGPX`, `addRoute` (Duplikate zusammenführen), `pace`, `estMin`, `suggest()` – Tagesroute; `fakeRun()` erkennt Ski- und Velofahrten, die als Lauf geführt sind; Karte mit Leaflet + swisstopo, Fallback SVG |
| Wetter | Open-Meteo `/v1/forecast` mit `models=meteoswiss_icon_seamless` (Fallback ohne Modell), 30 Min Cache in `fk-wx`; `wxAnalyse` – bestes 2-h-Fenster bis Sonnenuntergang/21 Uhr, Hinweise (Glätte, Regen, Böen, Hitze, Kälte, Gewitter); Ort: `cfg.loc` (Suche über Open-Meteo-Geocoding oder Standort), sonst Startort der Routen. Quellenangabe «Open-Meteo (CC BY 4.0)» ist Pflicht |
| Trainings und Bewertung | `workouts()` = importierte Trainings plus Läufe aus GPX (pro Zeichnen in `memo` gehalten); `isMrl()` – Montag, mindestens 30 Min zwischen 20:30 und 22:00; `rate()` – Vergleich mit ähnlichen Trainings der letzten 150 Tage (Median von Dauer, Tempo, Puls, mindestens 3); Skifahren (`type` «Ski») zählt als Training und hat zusätzlich eine eigene Karte (`skiDays()`), ohne Puls für die Form halb gewichtet (Liftfahrten); `renderWeek()` – Woche und Aufforderung Freitag bis Sonntag |
| Form | `formCurve()` – exponentieller Schnitt der Tagesbelastung über 42 (Form) und 7 Tage (Ermüdung), Puls gewichtet quadratisch; `raceTimes()` – Läufe ab 3 km auf die Zielstrecke umgerechnet (Riegel 1,06; 100 Hm ≈ 1 km); Schätzung = Bestwert der letzten 42 Tage |
| Diagramm | `plot(id, o)` zeichnet Linien, Punkte, Balken und Ziellinie, mit Ablesen per Berührung oder Pfeiltasten |
| Garmin direkt und Mitteilungen | `sync/abgleich.mjs` läuft in `.github/workflows/abgleich.yml`: holt über die offizielle Garmin Connect Personal API, verschlüsselt, legt ab und schickt am Wochenende eine Push-Mitteilung (VAPID, ohne Inhalt). Geheimnisse `FORMKURVE_CODE` (aus der App) und `GARMIN_API_KEY`. Protokolle sind öffentlich: nie Werte ausgeben. Garmin erlaubt keine Abrufe direkt aus dem Browser (CORS). **Apple Health hat immer Vorrang** (Dominik trägt meist die Apple Watch), Garmin füllt nur Lücken. Beide Quellen bleiben getrennt gespeichert und werden erst beim Lesen zusammengeführt (`val`, `workouts`), nie dauerhaft vermischen. HRV stammt für den ganzen Verlauf aus einer Quelle (`hrvSrc`). Protokoll: nur Texte der Klasse `Meldung`. Werte, die nur Garmin misst (`GONLY`), sind standardmässig ausgeschaltet |
| Aufbau von «Heute» | Kurz halten: Karte mit Empfehlung, Stufe als vier Striche und den Gründen als Farbbalken, Wetter als Stundenband (nur echte Warnungen sofort sichtbar), Kacheln für Route und letztes Training, Woche, Messwerte. Ausführliche Texte erst nach Antippen: `data-more` mit `opn`, `exp()`, `ex()`; Inhalt ist nur im DOM, wenn aufgeklappt |
| Navigation mit Glaslinse | Tab-Wechsel, Linse per Feder |

### Empfehlungsregel (`readiness`)
Punkte aus: HRV der letzten 3 Tage vs. 28 Tage davor (< −10 %: −2, > +5 %: +1), Ruhepuls (+3 bpm: −2, −1 bpm: +1), letzte Nacht (< 6 h: −1, ≥ 7,5 h: +0,5), Belastung 7 Tage vs. Wochenschnitt 28 Tage (> 1,3: −1, < 0,8: +0,5). Voraussetzungen: letzte Werte höchstens 2 Tage alt, HRV oder Ruhepuls mit mindestens 7 Vergleichswerten; Belastung erst ab 28 Tagen Verlauf. Sonst Stufe 0 ohne Empfehlung. Stufen: ≤ −3 Erholen, < 0 Locker, < 1,5 Normal, sonst Bereit für mehr.

### Routenwahl (`suggest`)
Dauer = (km + Hm/Faktor) / eigenes Tempo (Laufen 100, Velo 60, Wandern 67 Hm pro Ersatz-km). Zielfenster: Locker = feste Spanne je Sport, Normal = übliche Dauer ±15 %, Bereit = +20–50 %. Abzüge für kürzlich gelaufene Routen (< 3 Tage) und weit entfernte Startpunkte (> 10 km).

## Entwickeln und Testen

- Lokal starten: `python3 -m http.server 8000` im Projektordner, dann http://localhost:8000. Der Service Worker läuft nur unter https.
- Test des Abgleichs: `node --test tests/sync.test.mjs`. Tests der App: `pip install playwright && playwright install chromium`, dann `npm install --prefix tests fflate@0.8.2 leaflet@1.9.4` und `python3 tests/run.py`. Der Test erzeugt Testdaten, importiert sie und misst die Tab-Leiste (gleiche Abstände ±1 px, keine umbrechenden Beschriftungen, keine Überbreite bei 320 px, Trefferflächen ≥ 44 px).
- Nach jeder Änderung an Layout oder Tab-Leiste: Test laufen lassen, nicht nach Augenmass beurteilen.
- **Bei jeder Veröffentlichung `CACHE` in `sw.js` hochzählen** (formkurve-v20 → v21 …; nur Caches mit `formkurve-` löschen, andere Apps teilen die Adresse), sonst lädt das iPhone die alte Version.

## Prüfungen auf GitHub

`.github/workflows/pruefung.yml` läuft bei jeder Änderung und wöchentlich: App-Tests, Abgleich-Tests, CodeQL und Semgrep.

## Veröffentlichen

GitHub Pages aus Branch `main`, Ordner `/`. Während des Piloten: Änderungen nach bestandenem Test direkt auf `main` (GitHub Pages zeigt nur `main`). Sobald die App im Alltag läuft: eigener Branch, Dominik prüft, dann zusammenführen.

## Offene Punkte

Siehe `ROADMAP.md`.
