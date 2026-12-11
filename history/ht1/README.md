# HT1: Stundenwerte aus der Shelly Cloud (04.09.–23.11.2026)

`ht1-stundenwerte-2026-09-04_2026-11-23.csv` enthält die Stundenhistorie des HT1 (BLU H&T ZB
Musikpult) aus der Shelly Cloud, abgerufen am 11.12.2026. Sie reicht vom Beginn der Cloud-
Historie (04.09.2026) bis zur Stunde vor der ersten eigenen Messung des Trackers (23.11.2026,
08:00 Ortszeit). Das sind 1.892 Stunden ohne Lücken.

| Spalte | Bedeutung |
|---|---|
| `stunde_utc` | Beginn der Stunde in UTC (so liefert es die Cloud) |
| `stunde_ortszeit` | dieselbe Stunde in Ortszeit (Europe/Berlin, mit Sommerzeit) |
| `temperatur_min_c` | niedrigste Temperatur in der Stunde, °C |
| `temperatur_max_c` | höchste Temperatur in der Stunde, °C |
| `luftfeuchte_pct` | Luftfeuchte, % |

Abgerufen mit `scripts/import_ht1_history.py`, siehe [scripts/MANUAL.md](../../scripts/MANUAL.md).
Dasselbe Skript schreibt die Werte auch in die Datenbank.

## Fortsetzung ab 23.11.2026

`ht1-stundenwerte-2026-11-23_2026-12-11.csv` setzt die Reihe lückenlos fort (23.11.2026,
08:00 bis 11.12.2026, 10:00 Ortszeit; gleiche Spalten), ebenfalls aus der Shelly Cloud. Für
diesen Zeitraum gibt es zusätzlich die Minutenwerte des Trackers.
