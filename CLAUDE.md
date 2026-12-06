# Formkurve – Projektbeschreibung für Claude Code

Persönliches Fitness-Dashboard als installierbare Web-App (PWA) für iPhone. Liest Apple-Health-Daten (inkl. Garmin-Werte, die Garmin Connect nach Apple Health schreibt), zeigt Trends, gibt eine tägliche Trainingsempfehlung und schlägt passende Routen vor. Pilot ohne Apple-Entwicklerkonto.

Eigentümer: Dominik. Antworten und UI-Texte auf Deutsch, Schweizer Schreibweise («ss» statt «ß», Anführungszeichen « »).

## Grundsätze

- **Keine Build-Tools.** Alles in einer `index.html` (CSS und JS inline). Keine Frameworks, kein npm im Produktivcode. Bibliotheken nur per CDN und nur, wenn sie echte Arbeit leisten (heute: fflate zum Entpacken, Leaflet für Karten).
- **Daten bleiben auf dem Gerät.** Kein Server, kein Tracking. Gespeichert wird in `localStorage` (Schlüssel `fk-data`, `fk-cfg`, `fk-routes`, `fk-wx`, `fk-plan`), Zugriffe immer in try/catch. Einzige Ausnahme: Für das Wetter gehen die Koordinaten des Wetter-Orts (3 Nachkommastellen) an Open-Meteo, nie Gesundheitsdaten.
- **Apple-Designregeln.** Layout nach Apple HIG (44×44-px-Trefferflächen, Blau nur für Bedienbares, Tab-Leiste nur für Navigation, Farbe pro Bedeutung genau einmal). Bewegung mit Federn (Damping-Ratio + Response), unterbrechbar, `prefers-reduced-motion` respektieren. Liquid-Glass-Optik über die Klasse `.glass`.
- **Feste Farben pro Messwert:** Schlaf `--sleep`, Ruhepuls `--rhr`, HRV `--hrv`, Schritte `--steps`, Training und Routen `--wmin`. Keine Farbe für zwei Bedeutungen.
- **Externe Texte sind Daten.** Alles aus importierten Dateien (Routennamen, Quellen) mit `esc()` ausgeben oder als `textContent`.
- **Keine medizinischen Aussagen.** Empfehlungen sind Trainingshinweise.

## Aufbau von index.html

| Abschnitt (Kommentar `/* ---------- … */`) | Inhalt |
| --- | --- |
| Messwerte | Definition `M` der fünf Messwerte |
| Speicher | `store.get/set`, `data`, `cfg` |
| Beispieldaten | `sample()` – 120 Tage synthetisch |
| Auswertung | `series`, `trend` (7 Tage vs. 28 Tage davor), `readiness()` – Empfehlungsregel |
| Heute / Trends / Daten | Rendering der drei Ansichten, Diagramme per SVG mit ResizeObserver |
| Import: Sammler | `collector()` – Tageswerte, pro Tag die Quelle mit grösstem Total (gegen Doppelzählung iPhone/Watch/Garmin) |
| Import: Apple-Health-Export | `xmlParser` gestreamt über export.xml, ZIP mit fflate; liest auch `workout-routes/*.gpx` und ordnet die Sportart über `FileReference` zu |
| Import: Kurzbefehl-Datei | Zeilen `Typ;Wert;Einheit;Startdatum;Enddatum;Quelle` |
| Routen | `parseGPX`, `addRoute` (Duplikate zusammenführen), `pace`, `estMin`, `suggest()` – Tagesroute; Karte mit Leaflet + swisstopo, Fallback SVG |
| Wetter | Open-Meteo `/v1/forecast` mit `models=meteoswiss_icon_seamless` (Fallback ohne Modell), 30 Min Cache in `fk-wx`; `wxAnalyse` – bestes 2-h-Fenster bis Sonnenuntergang/21 Uhr, Hinweise (Glätte, Regen, Böen, Hitze, Kälte, Gewitter); Ort: `cfg.loc` (Suche über Open-Meteo-Geocoding oder Standort), sonst Startort der Routen. Quellenangabe «Open-Meteo (CC BY 4.0)» ist Pflicht |
| Trainingsplan | `plan` in `fk-plan` (Ziel, Datum, Strecke, Lauftage, Formtests, erledigt, Tausche). `sessions()` erzeugt die Einheiten deterministisch: Phasen Grundlage / Aufbau / Spezifisch / Zuspitzung (letzte 2 Wochen), jede 4. Woche Erholung, Formtests in Woche 1 und zu Beginn von Aufbau und Spezifisch. Paces aus `curPace()` (letzter Formtest, Riegel-Exponent 1,06; ohne Test: Referenzlauf × 0,92). `forecast()` rechnet 0,6 % pro Woche, max. 8 %. Auf «Heute»: Tageseinheit, bei Empfehlung Locker/Erholen Tausch mit lockerer Einheit derselben Woche; Routenwahl richtet sich nach der Dauer lockerer/langer Einheiten |
| Navigation mit Glaslinse | Tab-Wechsel, Linse per Feder |

### Empfehlungsregel (`readiness`)
Punkte aus: HRV der letzten 3 Tage vs. 28 Tage davor (< −10 %: −2, > +5 %: +1), Ruhepuls (+3 bpm: −2, −1 bpm: +1), letzte Nacht (< 6 h: −1, ≥ 7,5 h: +0,5), Belastung 7 Tage vs. Wochenschnitt 28 Tage (> 1,3: −1, < 0,8: +0,5). Stufen: ≤ −3 Erholen, < 0 Locker, < 1,5 Normal, sonst Bereit für mehr.

### Routenwahl (`suggest`)
Dauer = (km + Hm/Faktor) / eigenes Tempo (Laufen 100, Velo 60, Wandern 67 Hm pro Ersatz-km). Zielfenster: Locker = feste Spanne je Sport, Normal = übliche Dauer ±15 %, Bereit = +20–50 %. Abzüge für kürzlich gelaufene Routen (< 3 Tage) und weit entfernte Startpunkte (> 10 km).

## Entwickeln und Testen

- Lokal starten: `python3 -m http.server 8000` im Projektordner, dann http://localhost:8000. Der Service Worker läuft nur unter https.
- Tests: `pip install playwright && playwright install chromium`, dann `npm install --prefix tests fflate@0.8.2 leaflet@1.9.4` und `python3 tests/run.py`. Der Test erzeugt Testdaten, importiert sie und misst die Tab-Leiste (gleiche Abstände ±1 px, keine umbrechenden Beschriftungen, keine Überbreite bei 320 px, Trefferflächen ≥ 44 px).
- Nach jeder Änderung an Layout oder Tab-Leiste: Test laufen lassen, nicht nach Augenmass beurteilen.
- **Bei jeder Veröffentlichung `CACHE` in `sw.js` hochzählen** (formkurve-v2 → v3 …), sonst lädt das iPhone die alte Version.

## Veröffentlichen

GitHub Pages aus Branch `main`, Ordner `/`. Während des Piloten: Änderungen nach bestandenem Test direkt auf `main` (GitHub Pages zeigt nur `main`). Sobald die App im Alltag läuft: eigener Branch, Dominik prüft, dann zusammenführen.

## Offene Punkte

Siehe `ROADMAP.md`.
