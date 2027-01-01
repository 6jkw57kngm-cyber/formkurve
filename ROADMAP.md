# Roadmap

## Erledigt (Stufe 1)
- [x] Dashboard Heute / Trends / Daten, konfigurierbar (ein/aus, Reihenfolge)
- [x] Import Apple-Health-Export (ZIP, gestreamt) und Kurzbefehl-Datei
- [x] Trainingsempfehlung aus HRV, Ruhepuls, Schlaf, Belastung
- [x] Routenbibliothek aus GPX (Komoot, Garmin, Apple Watch), Tagesroute, swisstopo-Karte
- [x] Offline-fähig (Service Worker), installierbar
- [x] Tageswetter (Open-Meteo, Modell MeteoSchweiz ICON-CH): Stundenverlauf, bestes Trainingsfenster, Wetterhinweise in der Tagesroute
- [x] Trainingsplan (Ziel Schmerlat-Runde unter 40:00 am 27.3.2027): 16 Wochen, Formtests, Prognose, Tausch bei schlechter Erholung
- [x] Sicherung als Datei erstellen und wiederherstellen
- [x] Prüfung Januar 2027: Schlafzuordnung, doppelte Trainings, Teiltage, veraltete Daten, CSP, Kontraste

## Als Nächstes
- [ ] Erledigte Einheiten automatisch aus importierten Trainings erkennen
- [ ] Plan als Word/PDF exportieren
- [ ] Pilot auf dem iPhone: erster echter Import, zwei Wochen Nutzung, Beobachtungen sammeln
- [ ] Empfehlungsregeln anhand der Beobachtungen justieren
- [ ] Routen: Routentyp (Rundkurs/Strecke) erkennen, Lieblingsrouten markieren
- [ ] Wetter in die Routenwahl einbeziehen (z. B. bei Regen kürzere oder waldige Route)
- [ ] Später: MeteoSchweiz-Lokalprognose direkt, sobald deren Feature-API verfügbar ist

## Stufe 2: Garmin direkt
- [ ] Persönlichen Garmin-API-Schlüssel einrichten (Garmin Connect › Kontoeinstellungen)
- [ ] Kleiner Zwischendienst (Cloudflare Worker, kostenlos), damit der Schlüssel nicht im Browser liegt
- [ ] Body Battery, Trainingszustand, Trainingsbelastung übernehmen
- [ ] Aktivitäten als FIT-Dateien abholen, Routen automatisch in die Bibliothek

## Später prüfen
- [ ] Native iOS-App (braucht Apple-Entwicklerkonto) für automatischen Apple-Health-Zugriff ohne Kurzbefehl
- [ ] Push-Mitteilung morgens mit der Tagesempfehlung (geht als Web-App nur vom Home-Bildschirm)
