# HT1: ältere Daten aus der Shelly Cloud importieren

Der Tracker zeichnet den HT1 (BLU H&T ZB Musikpult) erst seit dem **23.11.2026** auf. Die
Shelly Cloud hat aber eine eigene Stundenhistorie ab dem **04.09.2026**. Das ist die
Historie, die die Shelly App als Diagramm zeigt. `import_ht1_history.py` holt diese
Stundenwerte und schreibt sie in die lokale Datenbank (`data/shelly.db`, Tabelle
`hourly_stats`). Danach sind sie im Export und auf der Startseite wie eigene Daten verfügbar.

## Aufruf

Im Projektordner:

```bash
python3 scripts/import_ht1_history.py --dry-run   # erst nur abrufen und anzeigen
python3 scripts/import_ht1_history.py             # abrufen und in die Datenbank schreiben
```

Das Skript fragt beim Start nach dem **Shelly Auth Key**. Die Eingabe ist verdeckt, und der
Key wird nirgends gespeichert. Du findest ihn in der Shelly App unter
*Benutzereinstellungen → Authorization cloud key*.

Der Abruf dauert knapp 2 Minuten. Das Skript fragt jeden Tag einzeln ab, mit höchstens
1 Abfrage pro Sekunde (Limit der Cloud). Es braucht nur Python 3, ohne zusätzliche Pakete.
Der Tracker darf währenddessen weiterlaufen.

| Option | Standard | Bedeutung |
|---|---|---|
| `--dry-run` | – | nur abrufen, CSV speichern, nichts in die Datenbank schreiben |
| `--db PFAD` | `data/shelly.db` | SQLite-Datenbank |
| `--host HOST` | `shelly-282-eu.shelly.cloud` | Shelly-Cloud-Server |
| `--from DATUM` | `2026-09-04` | erster Tag (UTC); davor hat die Cloud nichts |
| `--csv PFAD` | `data/ht1-cloud-history.csv` | Rohwerte der Cloud zusätzlich als CSV sichern (`--csv ''` = keine Datei) |

**Vorher die Datenbank sichern** ist sinnvoll, zum Beispiel mit
`sqlite3 data/shelly.db ".backup data/backup-vor-ht1-import.db"`.

## Was importiert wird

- **Zeitraum:** vom 04.09.2026, 05:00 UTC bis zur Stunde vor der ersten eigenen Messung
  (23.11.2026, 07:00 UTC). Das sind 1.892 Stunden.
- **Werte pro Stunde:** Die Cloud liefert die niedrigste und höchste Temperatur sowie die
  Luftfeuchte. Daraus werden `temperature:0.tC` (min, max, Mittel = Mitte zwischen min
  und max), `temperature:0.tF` (umgerechnet) und `humidity:0.rh`.
- **Gewichtung:** Jede importierte Stunde zählt wie 60 Minutenwerte. So wiegt sie in Tages-
  und Monatsmitteln genauso viel wie eine selbst aufgezeichnete Stunde.
- **Zeitzone:** Die Cloud liefert UTC. Das ist an den Tagen geprüft, an denen es auch
  eigene Daten gibt.

## Gut zu wissen

- **Nochmal ausführen ist unschädlich:** Stunden, die schon in der Datenbank sind, werden
  übersprungen und nie überschrieben.
- **Nur Stundenwerte:** Exporte mit `interval=1h` oder länger (z.B. `1d`, `1mo`) enthalten
  den importierten Zeitraum. Ein Export mit Minuten-Intervall zeigt ihn als einen Wert pro
  Stunde.
- **Inoffizielle Schnittstelle:** Der Endpunkt `/statistics/sensor/values` ist nicht
  offiziell dokumentiert, Shelly kann ihn jederzeit ändern. Deshalb wird zusätzlich die CSV
  gespeichert.
- **Nur Tagesabfragen:** Stundenwerte liefert die Cloud nur, wenn man einen einzelnen Tag
  abfragt. Bei längeren Zeiträumen kommen nur Tageswerte zurück.
- **Fehlermeldung `HTTP 401`:** Der Auth Key ist falsch.
