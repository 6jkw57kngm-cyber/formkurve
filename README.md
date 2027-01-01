# Formkurve – Pilot als Web-App

Persönliches Dashboard aus Apple-Health-Daten (inkl. Garmin über Apple Health) mit Trends und Trainingsempfehlung. Läuft vollständig im Browser, die Gesundheitsdaten verlassen das iPhone nicht.

## Dateien

| Datei | Zweck |
| --- | --- |
| `index.html` | Die ganze App |
| `manifest.webmanifest` | Name und Symbol für den Home-Bildschirm |
| `sw.js` | Service Worker, macht die App offline nutzbar |
| `icon-192.png`, `icon-512.png`, `icon-maskable.png`, `apple-touch-icon.png` | App-Symbole aus `icon.svg` (Fitness-Status: Herz mit Pulskurve, farbiger Statusring, dunkler Hintergrund) |

## Kostenlos veröffentlichen mit GitHub Pages

1. Auf github.com ein Konto anlegen, falls noch keines vorhanden ist.
2. Neues Repository anlegen, z. B. `formkurve`. Sichtbarkeit «Public» (GitHub Pages ist im Gratis-Konto nur für öffentliche Repositories verfügbar; die Gesundheitsdaten liegen trotzdem nur auf deinem iPhone).
3. «Add file › Upload files» wählen und alle Dateien aus diesem Ordner hochladen, dann «Commit changes».
4. Settings › Pages: Source «Deploy from a branch», Branch `main`, Ordner `/ (root)`, speichern.
5. Nach rund einer Minute ist die App unter `https://DEINNAME.github.io/formkurve/` erreichbar.
6. Diese Adresse in Safari auf dem iPhone öffnen, dann «Teilen › Zum Home-Bildschirm».

Netlify Drop (app.netlify.com/drop) geht noch schneller: Ordner ins Browserfenster ziehen, fertig.

## Updates

Nach Änderungen in `sw.js` die Zeile `const CACHE` hochzählen und nach Änderungen am Skript `python3 tests/csp.py` ausführen, damit das iPhone die neue Version lädt.

## Grenzen des Piloten

- Apple Health hat keine Web-Schnittstelle. Daten kommen über den Health-Export (einmalig) oder einen Kurzbefehl (täglich) in die App, der Import braucht jeweils einen Tipp.
- Daten liegen im Browser-Speicher des iPhones. Wird die App vom Home-Bildschirm gelöscht, sind auch die Daten weg. Unter «Daten › Sicherung» lässt sich alles als Datei sichern und wiederherstellen (unverschlüsselt, darum privat aufbewahren).
- HRV: Apple misst SDNN, Garmin RMSSD. Die Werte sind nicht direkt vergleichbar; die App vergleicht nur mit deinem eigenen Verlauf.
- Die Trainingsempfehlung ist eine einfache Regel aus HRV, Ruhepuls, Schlaf und Trainingsbelastung, keine medizinische Beratung.

## Routen

- Quellen: GPX-Dateien von Komoot (geplante oder absolvierte Touren) und Garmin Connect, dazu automatisch die Apple-Watch-Routen aus dem Health-Export (Ordner `workout-routes`).
- Gleiche Strecken werden zusammengefasst und gezählt.
- Die Dauer schätzt die App aus deinem eigenen Tempo plus Höhenmetern (Laufen: 100 Hm ≈ 1 km, Velo: 60 Hm ≈ 1 km).
- Tagesroute: «Locker» kurz und flach, «Normal» deine übliche Dauer, «Bereit für mehr» 20–50 % länger oder hügeliger, «Erholen» höchstens ein kurzer Spaziergang.
- Karten: swisstopo (kostenlos, mit Quellenangabe), ausserhalb der Schweiz OpenStreetMap. Kartenkacheln brauchen Internet; offline zeigt die App die Route als Linie.

## Wetter

Quelle: Open-Meteo (kostenlos für private Nutzung, ohne Schlüssel) mit dem Modell ICON-CH von MeteoSchweiz. Den Ort legst du unter «Daten › Wetter» fest (Suche oder aktueller Standort); ohne Angabe nimmt die App den üblichen Startort deiner Routen. An Open-Meteo gehen nur die Koordinaten des Orts.

## Garmin direkt und Mitteilungen

Die Einrichtung steht in der App unter «Daten › Garmin direkt». GitHub Actions holt die Daten mehrmals täglich über die offizielle Garmin Connect Personal API und legt sie verschlüsselt im Branch `garmin` ab. Entschlüsseln kann nur die App. Am Freitag, Samstag und Sonntag kommt eine Mitteilung, wenn seit Freitag noch kein eigenes Training erfasst ist. Der Garmin-Schlüssel läuft nach spätestens einem Jahr ab und muss dann ersetzt werden.

## Weiterentwickeln

Projektbeschreibung für Claude Code: `CLAUDE.md`. Offene Punkte: `ROADMAP.md`. Automatischer Test: `python3 tests/run.py` (Voraussetzungen im Dateikopf).
