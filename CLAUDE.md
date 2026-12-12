# Shelly Tracker – Hinweise für Claude

Mit dem Nutzer immer auf **Deutsch** sprechen. Code, Kommentare und Commit-Nachrichten sind auf
Englisch, Oberfläche und Dokumentation (README, Analyse) auf Deutsch.

## Was das ist

- **App (`app/`, FastAPI):** liest Shelly-Geräte über die Shelly Cloud (Rollsportanlage Konstanz:
  Wetterstation WS90, Hallensensor HT1, Steckdosen, BLU TRVs), speichert sie in SQLite und
  exportiert sie (`/api/export`).
  - Startseite `/` mit optionaler PIN.
  - Frühwarnsystem `/warnsystem` (+ `/api/warnsystem`): Wahrscheinlichkeit, dass die Bahn durch
    Kondenswasser nass ist, jetzt / heute / morgen. Modell in `app/warn.py`, Vorhersage von Open-Meteo.
  - Benachrichtigungen per Web-Push (Knopf auf `/warnsystem`), `app/push.py`, wenn der Status steigt.
  - Vorhersage-Protokoll (`app/predictions.py`): Der Server speichert jeden Abend ab 18 Uhr die
    Vorhersage für morgen und übermorgen. `/api/warnsystem/vorhersagen` liefert sie mit Ergebnis.
    `Analyse/vorhersagen.py` übernimmt sie nach `Analyse/daten/vorhersagen.csv` und prüft sie.
  - Archiv `/warnsystem/archiv` (`app/archive.py`): Stundenwerte vergangener Tage ab 04.09.2026
    (Halle; bis 23.11. aus der Shelly-Cloud-Historie, beim Start von `app/history.py` übernommen),
    WS90 ab 23.11., davor DWD-Regen, dazu die gemeldeten Tage aus `Analyse/beobachtungen.csv`.
    Die Dateien werden ins Image kopiert.
- **Produktiv:** <https://shelly.konstanzer-rec.de/>, Docker-Image `fehrenbacher/shelly-tracker:latest`.
  Server-Installation: `docs/INSTALL-SERVER.md`.
- **Analyse (`Analyse/`):** Untersuchung „die Bahn schwitzt“: Beobachtungen, Auswertungen,
  Kalibrierung des Warnsystems, PDF-Bericht für den Vorstand. Stand und Ergebnisse stehen in
  `Analyse/README.md`.

## Befehle

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest   # einmalig
.venv/bin/python -m pytest                                                  # Tests
.venv/bin/python Analyse/kalibrierung.py                                    # Warnsystem prüfen
.venv/bin/pip install -r Analyse/requirements.txt && .venv/bin/python Analyse/bericht_vorstand.py  # PDF
.venv/bin/python Analyse/bericht_windschutz.py                               # PDF Windschutz Südseite
docker build -t fehrenbacher/shelly-tracker:latest . && docker push fehrenbacher/shelly-tracker:latest
```

## Wenn der Nutzer nasse oder trockene Tage meldet

Der Nutzer meldet beobachtete Tage laufend, damit die Vorhersage besser wird. Ablauf
(ausführlich in `Analyse/README.md`, Abschnitt „Neue Beobachtungen melden“):

1. Den Tag in `Analyse/beobachtungen.csv` eintragen: `datum,zustand,notiz`, Zustand `nass` /
   `trocken` / `unbekannt`, Notiz mit Uhrzeit. Nicht eingetragene Tage gelten als trocken.
2. `Analyse/kalibrierung.py` ausführen. Es holt neuere Hallenwerte vom Server (öffentliche Export-API).
3. `Analyse/vorhersagen.py` ausführen und berichten, ob die gespeicherten Vorhersagen für die
   gemeldeten Tage gestimmt haben (Vorabend und zwei Tage vorher).
4. Prüfen, ob alle nassen Tage hoch und die trockenen niedrig liegen. Wenn nötig, die Parameter in
   `app/warn.py` anpassen. Bei nur wenigen nassen Tagen lieber flache Kurven wählen statt der
   schärfsten Anpassung. `MODEL_STAND` und `Analyse/README.md` nachführen, Tests anpassen.
5. Dem Nutzer berichten, was sich geändert hat. Committen; Image bauen und pushen nur, wenn er es möchte.
   Hinweis: Im Archiv erscheint ein neu gemeldeter Tag erst mit dem nächsten Image.

## Nicht im Repo

- `.env` (Shelly Auth-Key) und `config/devices.yaml` (Geräte-IDs) sind per `.gitignore`
  ausgeschlossen. Vorlagen: `.env.example`, `config/devices.example.yaml`. Die echten Dateien liegen
  auf dem Server bzw. dem bisherigen Rechner.
- `data/` (Datenbank) ist nicht im Repo. Für Auswertungen die Export-API des Servers nutzen.
- Den Auth-Key nie in Dateien, Commits oder Ausgaben schreiben. Skripte, die ihn brauchen
  (`scripts/import_ht1_history.py`), fragen danach.
