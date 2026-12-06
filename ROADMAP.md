# Roadmap

## Erledigt (Stufe 1)
- [x] Dashboard Heute / Trends / Daten, konfigurierbar (ein/aus, Reihenfolge)
- [x] Import Apple-Health-Export (ZIP, gestreamt) und Kurzbefehl-Datei
- [x] Trainingsempfehlung aus HRV, Ruhepuls, Schlaf, Belastung
- [x] Routenbibliothek aus GPX (Komoot, Garmin, Apple Watch), Tagesroute, swisstopo-Karte
- [x] Offline-fähig (Service Worker), installierbar

## Als Nächstes
- [ ] Pilot auf dem iPhone: erster echter Import, zwei Wochen Nutzung, Beobachtungen sammeln
- [ ] Empfehlungsregeln anhand der Beobachtungen justieren
- [ ] Routen: Routentyp (Rundkurs/Strecke) erkennen, Lieblingsrouten markieren

## Stufe 2: Garmin direkt
- [ ] Persönlichen Garmin-API-Schlüssel einrichten (Garmin Connect › Kontoeinstellungen)
- [ ] Kleiner Zwischendienst (Cloudflare Worker, kostenlos), damit der Schlüssel nicht im Browser liegt
- [ ] Body Battery, Trainingszustand, Trainingsbelastung übernehmen
- [ ] Aktivitäten als FIT-Dateien abholen, Routen automatisch in die Bibliothek

## Später prüfen
- [ ] Native iOS-App (braucht Apple-Entwicklerkonto) für automatischen Apple-Health-Zugriff ohne Kurzbefehl
- [ ] Push-Mitteilung morgens mit der Tagesempfehlung (geht als Web-App nur vom Home-Bildschirm)
