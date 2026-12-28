# Shelly Tracker

Liest die Daten deiner Shelly-Geräte (z.B. **WS90 Wetterstation**, **BLU H&T ZB**) regelmäßig aus der
**Shelly Cloud** und speichert sie in einer Datenbank. Eine REST-Schnittstelle stellt die
aktuellen Werte und historische Daten (gefiltert nach Gerät, Messwert und Zeitraum) als JSON oder CSV bereit.

- Python 3.12, FastAPI, SQLAlchemy
- Standard: **ein Container** (App + SQLite), Daten im Volume `./data`
- Optional: MariaDB/MySQL (oder PostgreSQL) über `DATABASE_URL`
- Shelly Cloud Control API **v2** (bis zu 10 Geräte pro Request, Rate-Limit 1 req/s wird eingehalten),
  v1 als Fallback

## Schnellstart

```bash
cp .env.example .env                              # SHELLY_HOST + SHELLY_AUTH_KEY eintragen
cp config/devices.example.yaml config/devices.yaml  # Geräte-IDs + Kurzcodes eintragen
docker compose up -d --build
```

Danach:

- Startseite mit Status und Export-Links: <http://localhost:9090/>
- API-Doku (Swagger): <http://localhost:9090/docs>
- Letzte Werte: <http://localhost:9090/api/export>

Host und Auth-Key findest du in der Shelly App unter *Benutzereinstellungen → Authorization cloud key*.

**Server-Installation** mit fertigem Image von Docker Hub (`fehrenbacher/shelly-tracker:latest`) hinter
Caddy: siehe [docs/INSTALL-SERVER.md](docs/INSTALL-SERVER.md).

## Geräte konfigurieren (`config/devices.yaml`)

```yaml
devices:
  - id: "XB1234567890"     # Geräte-ID aus der Shelly App
    code: WS90             # Kurzname/Code (eindeutig), wird in der API verwendet
    name: Wetterstation
  - id: "7c2c67aabbcc"
    code: HT1
    name: BLU H&T ZB Wohnzimmer

aliases:                   # Rohpfad im Status -> Name im Export
  "temperature:0.tC": temperature
  "humidity:0.rh": humidity
```

Gespeichert werden alle numerischen Werte aus dem Gerätestatus. Uninteressantes wie WLAN-, Cloud-,
System- und Zeitstempel-Felder wird standardmäßig ausgefiltert. Welche Messwerte ein Gerät liefert,
zeigt nach dem ersten Abruf:

```
GET /api/devices/WS90/metrics   # Pfad, Alias, Wert, wird gespeichert ja/nein
GET /api/devices/WS90/raw       # letztes Roh-JSON aus der Cloud
```

**Aliase** werden erst beim Export angewendet. Du kannst sie also jederzeit ändern, und sie gelten
dann auch für bereits gespeicherte Daten. Nach Änderungen an `devices.yaml` den Container neu
starten: `docker compose restart`.

### Steckdosen (Plug M Gen3, Outdoor Plug S Gen3, …)

Werden wie jedes andere Gerät mit ihrer Geräte-ID eingetragen. Gespeichert werden Leistung,
Spannung, Strom, Frequenz, Schaltzustand, Gerätetemperatur und der Energiezähler
(`switch:0.aenergy.total` in Wh, läuft fortlaufend hoch). Den Verbrauch pro Tag liefert
`interval=1d&agg=min,max&metrics=energy_total` (Max − Min). Die Leistung ist ein Momentanwert
zum Abrufzeitpunkt.

### Shelly Pro 2PM (zwei Kanäle)

Wird ebenfalls nur mit seiner Geräte-ID eingetragen. Kanal 1 (`switch:0`) heißt im Export wie bei
den Steckdosen (`output`, `power`, `energy_total`, …), Kanal 2 (`switch:1`) mit angehängter `_2`
(`output_2`, `power_2`, `energy_total_2`, …). Der Tracker liest nur mit. Geschaltet wird weiter
über den Zeitplan in der Shelly-App.

### Shelly BLU TRV

Ein BLU TRV ist in der Shelly Cloud kein eigenes Gerät, sondern Teil des **BLU Gateway Gen3**
(Komponente `blutrv:200`, `blutrv:201`, …). Eingetragen wird deshalb die ID des Gateways plus
die Nummer der Komponente:

```yaml
  - id: "b08184e7c6b0"   # Geräte-ID des BLU Gateway Gen3
    trv: 200             # Komponente blutrv:200
    code: TRV1
    name: Heizkörper Umkleide
```

Jeder TRV wird so zu einem eigenen Gerät mit Raumtemperatur (`temperature:0.tC`),
Solltemperatur (`trv:0.target_C`), Ventilöffnung in % (`trv:0.pos`), Batterie und Funksignal.
Raum- und Solltemperatur kommen aus den BTHome-Werten, die der TRV etwa jede Minute sendet.
Die übrigen Werte aktualisiert das Gateway seltener. Dafür liest der Tracker einmal pro Stunde
zusätzlich die Gateway-Einstellungen (nur mit `SHELLY_API_VERSION=v2`).

## Export-Schnittstelle

`GET /api/export`

| Parameter  | Beschreibung | Beispiel |
|------------|--------------|----------|
| *(keine)*  | letzte Werte aller Geräte | `/api/export` |
| `devices`  | Gerätecodes oder IDs, kommagetrennt oder mehrfach angegeben (ohne = alle) | `devices=WS90,HT1` oder `devices=WS90&devices=HT1` |
| `from`     | Beginn: ISO-Datum/-Zeit, Unix-Sekunden oder relativ (`30m`, `24h`, `7d`, `2w`) | `from=2026-11-01` |
| `to`       | Ende (ein reines Datum zählt inklusive des ganzen Tages) | `to=2026-11-20` |
| `metrics`  | Messwerte (Alias oder Rohpfad), Wildcards erlaubt | `metrics=temperature,wind*` |
| `format`   | `json` (Standard), `csv` (lang: eine Zeile pro Wert), `csv-wide` (eine Spalte pro Messwert) | `format=csv-wide` |
| `order`    | `asc` / `desc` | `order=desc` |
| `limit`    | max. Messungen bzw. Zeitabschnitte pro Gerät (Standard 10000) | `limit=500` |
| `interval` | Werte zu Zeitabschnitten zusammenfassen: `15m`, `1h`, `6h`, `1d`, `1w`, `1mo` (braucht `from`/`to`) | `interval=1h` |
| `agg`      | mit `interval`: `avg` (Standard), `min`, `max`, kommagetrennt kombinierbar | `agg=avg,min,max` |

Auf der Startseite stellt das Formular „Eigener Export“ solche Abfragen zusammen: Geräte
anhaken, Zeitraum und Format wählen.

Sobald `from` oder `to` angegeben ist, wird der Zeitraum geliefert, sonst nur der letzte Wert.
Zeitangaben ohne Zeitzone werden in `TIMEZONE` (Standard `Europe/Berlin`) interpretiert, und die
Ausgabe erfolgt ebenfalls in dieser Zone.

Beispiele:

```bash
curl 'http://localhost:9090/api/export'
curl 'http://localhost:9090/api/export?devices=WS90&from=24h'
curl 'http://localhost:9090/api/export?devices=HT1&from=2026-11-01&to=2026-11-07&format=csv-wide' -o ht1.csv
# Tageswerte (Mittel, Minimum, Maximum) der Temperatur über ein Jahr
curl 'http://localhost:9090/api/export?devices=WS90&from=2025-11-23&interval=1d&agg=avg,min,max&metrics=temperature'
```

### Zusammenfassen über lange Zeiträume (`interval`)

Ohne `interval` liefert der Export jede einzelne Messung, also etwa eine pro Minute. Für Wochen,
Monate oder Jahre ist das zu viel: 1 Jahr sind 525.600 Messungen pro Gerät, und `limit` schneidet
nach 10.000 ab (etwa 7 Tage). Mit `interval` fasst die Datenbank die Werte je Zeitabschnitt zusammen:

- Stunden, Tage, Wochen (ab Montag) und Monate beginnen in der Zeitzone `TIMEZONE`, auch über
  Sommer- und Winterzeit hinweg. `ts` ist der Beginn des Abschnitts.
- `readings` gibt an, wie viele Messungen in den Abschnitt eingeflossen sind.
- Mit einer Funktion (`agg=avg`) heißen die Werte wie gewohnt (`temperature`). Mit mehreren
  bekommen sie ein Suffix: `temperature_avg`, `temperature_min`, `temperature_max`.
- Hinweise zu einzelnen Messwerten:
  - `wind_direction`: Der Mittelwert ist hier nicht aussagekräftig, weil die Richtung im Kreis
    läuft (350° und 10° ergeben 180°).
  - `rain_total`: Der Wert ist eine laufende Summe. `max` liefert den Stand am Ende des Abschnitts,
    die Differenz zweier Abschnitte die Regenmenge dazwischen.

Antwort (letzte Werte):

```json
{
  "generated_at": "2026-11-23T09:15:02+01:00",
  "mode": "latest",
  "devices": [
    {"code": "WS90", "id": "...", "name": "Wetterstation", "online": true,
     "ts": "2026-11-23T09:14:00+01:00",
     "values": {"temperature": 5.2, "humidity": 80.0, "wind_speed": 3.4}}
  ]
}
```

Weitere Endpunkte: `GET /health`, `GET /api/devices`, `POST /api/poll` (sofort abrufen),
`POST /api/rollup` (Stundenwerte und Aufbewahrung sofort ausführen).

### Absicherung

Ist `API_TOKEN` gesetzt, brauchen alle `/api/*`-Endpunkte den Token als
`Authorization: Bearer <token>`, als `X-API-Key: <token>` oder als `?token=<token>`.

Ist `PAGE_PIN` gesetzt, zeigt die Startseite nur den Status. Geräteliste und Export-Links
erscheinen erst nach Eingabe der PIN. Der Browser bekommt dann für 30 Tage ein Cookie, mit dem
auch die Export-Links ohne `API_TOKEN` funktionieren. „Sperren“ unten auf der Seite löscht es,
eine neue PIN macht alle Cookies ungültig. Nach 5 falschen PINs ist die Eingabe 5 Minuten gesperrt.

Wenn die App aus dem Internet erreichbar ist, gehört sie hinter einen Reverse-Proxy mit HTTPS.

## Konfiguration (`.env`)

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `SHELLY_HOST` | – | Cloud-Server, z.B. `shelly-XX-eu.shelly.cloud` |
| `SHELLY_AUTH_KEY` | – | Cloud Auth-Key |
| `SHELLY_API_VERSION` | `v2` | `v2` oder `v1` |
| `POLL_INTERVAL_SECONDS` | `60` | Abrufintervall |
| `DATABASE_URL` | `sqlite:////data/shelly.db` | SQLAlchemy-URL |
| `TIMEZONE` | `Europe/Berlin` | Zeitzone für Ein-/Ausgabe |
| `API_TOKEN` | leer | Token für die API |
| `PAGE_PIN` | leer | PIN für Geräteliste und Export-Links auf der Startseite; leer = ohne PIN |
| `STORE_RAW` | `false` | Roh-JSON jeder Messung speichern |
| `RAW_RETENTION_MONTHS` | `18` | Minutenwerte so viele Monate aufbewahren, danach nur Stundenwerte; `0` = nie löschen |
| `SKIP_UNCHANGED` | `true` | identische Werte ohne Geräte-Zeitstempel nicht erneut speichern |
| `PUID` / `PGID` | `1000` | Besitzer der Dateien in `./data` |
| `HOST_PORT` | `9090` | Port auf dem Host |
| `WARN_HALL_DEVICE` | `HT1` | Frühwarnsystem: Code des Sensors in der Halle |
| `WARN_OUTDOOR_DEVICE` | `WS90` | Frühwarnsystem: Code der Wetterstation (leer = ohne) |
| `WARN_LAT` / `WARN_LON` | `47.66` / `9.18` | Frühwarnsystem: Ort der Wettervorhersage (Konstanz) |
| `WARN_FORECAST` | `true` | Frühwarnsystem: Wettervorhersage abrufen |
| `WARN_TENDENCY` | `true` | Frühwarnsystem: grobe Tendenz für die drei Tage nach übermorgen anzeigen |
| `WARN_PUSH` | `true` | Frühwarnsystem: Benachrichtigungen (Web-Push) anbieten |
| `OBSERVATIONS_FILE` | `Analyse/beobachtungen.csv` | Archiv: Datei mit den gemeldeten Tagen |
| `HALL_HISTORY_FILE` | `history/ht1/ht1-stundenwerte-…csv` | Archiv: ältere HT1-Stundenwerte, beim Start übernommen; leer = aus |
| `WARN_PUSH_SUBJECT` | leer | Kontakt für die Push-Dienste (`https://…` oder `mailto:…`); leer = Adresse von `/warnsystem` |

## Frühwarnsystem: Ist die Bahn nass? (`/warnsystem`)

**Wettermodell wählen:** Über den Karten steht ein Drop-down „Wettermodell für die Vorhersage“ mit
ICON (Standard), ECMWF, GFS, Météo-France und MeteoSwiss (`?modell=icon|ecmwf|gfs|meteofrance|meteoswiss`,
auch für `/api/warnsystem`, Feld `weather_model`). Die Messwerte („jetzt“) hängen nicht davon ab.
Benachrichtigungen und das Vorhersage-Protokoll rechnen immer mit dem Standard. Die anderen Modelle
holt der Server erst bei Bedarf, alle in einer Anfrage, 30 Minuten zwischengespeichert. Welches Modell
am besten trifft: `Analyse/README.md`, „Wettermodelle im Vergleich“ (bisher ECMWF).

Die Seite `/warnsystem` zeigt, wie wahrscheinlich die Rollsportbahn gerade nass ist, weil sich
Kondenswasser auf dem Beton bildet („die Bahn schwitzt“). Oben steht der aktuelle Stand als
schmaler Streifen: Wahrscheinlichkeit jetzt und die Messwerte, auf denen sie beruht (Luft, Feuchte,
Taupunkt, geschätzter Boden, Waldseite). Darunter stehen heute, morgen und übermorgen als drei Karten
nebeneinander. Für einen Tag zählen nur die Stunden von 6 bis 22 Uhr, in denen die Bahn genutzt wird
(`DAY_HOURS` in `app/warn.py`); die Tabellen zeigen die übrigen Stunden grau. Für heute zählen die
Stunden bis jetzt gemessen und die übrigen aus der Vorhersage. Fehlen bis zu 6 Stunden Messwerte
(z. B. nach einem neuen Cloud-Key), werden sie linear ergänzt (`MAX_GAP_FILL`, Quelle „ergänzt“), damit
Bodenschätzung und Nachwirkung des Wassers nicht abreißen. Erreicht ein Tag 50 %, nennen die Karten
heute und morgen den Zeitraum: „wahrscheinlich nass ab ca. 18 Uhr (bis 22 Uhr)“, erste und letzte
Stunde ab 50 % (`wet_from`, `wet_until` in der API). Sichtbar wird das Wasser meist etwas später,
zuerst an der Südseite (13.12.2026: etwa 1 Stunde). Für übermorgen zeigt die Seite die
Wahrscheinlichkeit getrennt für 6–10, 10–14, 14–18 und 18–22 Uhr, gerundet auf 10 %. Zwei Tage im Voraus liegt die
Vorhersage von Temperatur und Taupunkt oft um 2 K daneben, und das ist etwa der Abstand, der über
nass oder trocken entscheidet. Für die drei Tage danach (heute + 3 bis + 5 Tage) zeigt eine
eigene Karte nur eine **Tendenz** ohne Prozentwert: „eher nass möglich“ (ab 50 %, dazu der
Tagesabschnitt mit dem höchsten Wert) oder darunter „eher trocken möglich“. Gerechnet wird mit demselben Modell, die
Kurve für Taupunkt − Boden ist aber um einen angenommenen Vorhersagefehler von 2,5 K verbreitert
(`TENDENCY_SIGMA` in `app/warn.py`). Die Seite zeigt sie in zwei Karten: links
als Tabelle, rechts als Verlauf je Stunde (0–24 Uhr, gestrichelte Linie beim Tageswechsel) mit der 50‑%‑Linie. In der API steht sie unter
`tendency`, der Verlauf unter `tendency_hours`. Mit `WARN_TENDENCY=false` wird sie ausgeblendet. Ein Klick auf eine Karte
öffnet die Datenbasis in einem Dialog: Stundenwerte von Luft, Feuchte, Taupunkt, geschätztem Boden
und Wahrscheinlichkeit (für morgen und übermorgen zusätzlich die
Anpassung der Vorhersage an die Halle). Dieselben Werte liefert
`GET /api/warnsystem` als JSON (Stundenwerte bis übermorgen). Beides ist öffentlich, auch wenn `API_TOKEN` oder `PAGE_PIN`
gesetzt sind.

- **Modell** (`app/warn.py`):
  - Die Bodentemperatur wird geschätzt als Mittel der Hallenluft der letzten 48 Stunden.
  - Wahrscheinlichkeit = `P_MAX · s(Taupunkt − Boden) · s(Luftfeuchte)` mit logistischen Kurven `s`.
  - Kondenswasser trocknet nicht sofort: Die Werte der letzten zwei Stunden wirken nach.
  - Die Wetterstation (`WARN_OUTDOOR_DEVICE`) dient als Hinweis für die Waldseite, wo die Bahn zuerst nass wird.
- **Vorhersage:**
  - Stundenwerte von [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), alle 30 Minuten abgerufen.
  - Sie werden um die mittlere Abweichung zum Hallensensor der letzten 24 Stunden korrigiert.
  - Ohne Vorhersage zeigt die Seite nur den aktuellen Stand.
- **Kalibrierung:** Die Parameter sind an den beobachteten Tagen in `Analyse/beobachtungen.csv`
  angepasst. Siehe [Analyse/README.md](Analyse/README.md) und `Analyse/kalibrierung.py`.

### Archiv (`/warnsystem/archiv`)

Vergangene Tage ab dem 04.09.2026: Über einen Kalender (oder Vortag/Folgetag) wählt man einen Tag
und sieht pro Stunde die Werte des Hallensensors mit dem Modell (Taupunkt, geschätzter Boden,
Wahrscheinlichkeit) neben der Wetterstation WS90 (Luft, Taupunkt, Waldseite, Regen, Wind). Oben
stehen die Beobachtung des Tages, der höchste Wert des Modells und der Regen am Tag.

- **Kalender:** Nur Tage mit Messwerten der Halle sind auswählbar, die übrigen sind schraffiert und
  durchgestrichen. Gemeldete Tage tragen einen farbigen Punkt. Ein Tag ohne Werte in der Adresse
  springt auf den nächsten Tag mit Werten.
- **Ältere Hallenwerte (04.09.–23.11.):** Sie stammen aus der Shelly Cloud
  (`history/ht1/…`, siehe `scripts/import_ht1_history.py`), kommen mit dem Image und werden beim
  Start einmal in die Datenbank übernommen, nur für die Zeit vor den eigenen Werten
  (`HALL_HISTORY_FILE`, leer = aus). Die Wetterstation misst erst ab dem 23.11.; für die Tage davor
  zeigt das Archiv den Regen der DWD-Station Konstanz (kursiv).
- **Kritischer Taupunkt** ist farbig markiert, hier wie in den Dialogen der Warnseite: Rot heißt, der
  Taupunkt liegt mindestens 1,5 K über dem geschätzten Boden (Kondenswasser wahrscheinlich), gelb,
  dass er über dem Boden liegt (möglich). Der Taupunkt außen wird gegen denselben Boden verglichen.
- Die gemeldeten Tage aus `Analyse/beobachtungen.csv` stehen als Schnellauswahl über der Tabelle.
  Ohne Angabe zeigt die Seite den letzten gemeldeten nassen Tag.
- Die Datei kommt mit dem Docker-Image auf den Server. **Neu gemeldete Tage erscheinen im Archiv
  also erst nach dem nächsten Image.** Mit `OBSERVATIONS_FILE` kann man eine andere Datei angeben.
- Dieselben Werte liefert `GET /api/warnsystem/archiv?tag=2026-12-10` als JSON.

### Vorhersagen speichern und prüfen

Der Server speichert jeden Abend einmal die Vorhersage für morgen und übermorgen. Das geschieht bei
der ersten Prüfung ab 18 Uhr, Tabelle `predictions` (`app/predictions.py`). So lässt sich später prüfen,
ob sie eingetroffen ist.

- Im Archiv steht bei jedem Tag, was am Vorabend und zwei Tage vorher vorhergesagt war, mit
  „getroffen“ oder „daneben“. Unten auf der Seite steht der Rückblick über die letzten Tage.
- Als „nass“ vorhergesagt gilt ab 50 %. Nicht gemeldete Tage gelten nach Ablauf als trocken. Tage
  mit „unbekannt“ werden nicht bewertet.
- `GET /api/warnsystem/vorhersagen` liefert alle gespeicherten Vorhersagen mit Beobachtung,
  Ergebnis und Trefferquote als JSON (öffentlich).
- Gespeichert werden Wahrscheinlichkeit, Tagesspitze bzw. Tageszeiten, ab 14.12.2026 auch der
  Beginn ab 50 % (`wet_from`) und der Stundenverlauf 6–22 Uhr (`hours`), damit sich die Uhrzeit
  später prüfen lässt.
- Ab 19.12.2026 zusätzlich je Tag die Wahrscheinlichkeit von 5 Wettermodellen (ICON, ECMWF, GFS,
  Météo-France, MeteoSwiss; `models`) und ihr Median (`median`), gleich gerechnet wie die Anzeige.
  Dafür holt der Server einmal am Abend alle 5 Modelle in einer Anfrage bei Open-Meteo. Das wird nur
  mitgeloggt, die Seite zeigt weiter die normale Vorhersage. Fällt der Abruf aus, wird die normale
  Vorhersage trotzdem gespeichert (`models_error`).
- `Analyse/vorhersagen.py` übernimmt sie nach `Analyse/daten/vorhersagen.csv` und wertet sie aus.

### Benachrichtigungen

Auf `/warnsystem` kann man mit dem Knopf „Meldungen abonnieren“ Benachrichtigungen abonnieren und dort auch wieder abbestellen (Web-Push, ohne App und
ohne Anmeldung). Man wählt die Stufe: ab „möglicherweise nass“ (20 %), „wahrscheinlich nass“ (50 %)
oder „sehr wahrscheinlich nass“ (80 %).

- **Wann gemeldet wird:** Alle 10 Minuten prüft der Server den Status der Bahn. Das ist der höhere
  Wert von „jetzt“ und „heute bis 22 Uhr“ (Messung und Vorhersage). Erreicht der Status die gewählte
  Stufe, kommt eine Meldung. Steigt er am selben Tag weiter, kommt eine weitere. Jede Stufe wird
  höchstens einmal am Tag gemeldet, so gibt es kein Hin und Her an einer Schwelle. Zwischen 22 und
  7 Uhr wird nichts gesendet; eine Meldung aus der Nacht kommt um 7 Uhr. Kommt die Nässe laut
  Vorhersage erst später am Tag, nennt die Meldung die Uhrzeit („Wahrscheinlich nass ab ca. 18 Uhr“).
- **Browser:**
  - Chrome, Edge, Firefox und Safari (macOS) auf dem Rechner sowie Chrome und Firefox auf Android
    funktionieren direkt.
  - Auf dem iPhone/iPad (ab iOS 16.4) muss die Seite über „Teilen → Zum Home-Bildschirm“
    hinzugefügt und von dort geöffnet werden.
  - Die Seite muss über HTTPS laufen.
- **Technik** (`app/push.py`):
  - Web-Push (VAPID, aes128gcm), umgesetzt mit `cryptography`; es gibt keine weitere Abhängigkeit.
  - Der VAPID-Schlüssel wird beim ersten Start erzeugt und in der Datenbank gespeichert (Tabelle
    `app_settings`). Geht er verloren, müssen alle neu abonnieren.
  - Abonnements liegen in `push_subscriptions`. Abgelaufene Abonnements (Antwort 404/410 oder dreimal
    hintereinander ein Fehler) werden gelöscht.
  - Angenommen werden nur Endpunkte der bekannten Push-Dienste von Google, Mozilla, Microsoft und
    Apple, höchstens 1000 Abonnements.
- **API** (öffentlich, wie die Seite):
  - `GET /api/warnsystem/push` liefert den öffentlichen Schlüssel.
  - `POST …/push/subscribe`, `…/push/unsubscribe` und `…/push/status` verwalten das Abonnement.
  - `POST …/push/test` schickt eine Testmeldung an das eigene Abonnement, höchstens einmal pro Minute.

## Datenmodell

- `devices`: Geräte-ID, Code, Name, Modell, online, letzter Kontakt, letzter Roh-Status
- `readings`: eine Messung pro Gerät und Zeitpunkt. Der Zeitpunkt kommt aus dem Gerät, wenn er im
  Status enthalten ist, sonst ist es die Abrufzeit. Doppelte Messungen werden verworfen.
- `measurements`: Messwerte (`metric`, `value`) einer Messung
- `hourly_stats`: Stundenwerte pro Gerät, Stunde und Messwert (Anzahl, Summe, Minimum, Maximum)

### Stundenwerte und Aufbewahrung

Ein Hintergrund-Job läuft eine Minute nach dem Start und danach stündlich. Er fasst jede
abgeschlossene Stunde in `hourly_stats` zusammen. Exporte mit `interval` ab `1h` lesen aus dieser
kleinen Tabelle und bleiben deshalb auch über Jahre schnell.

Minutenwerte, die älter als `RAW_RETENTION_MONTHS` sind (Standard 18 Monate), löscht der Job, weil
ihre Stundenwerte bereits gespeichert sind. Für diese Zeit gilt:

- Mittel, Minimum und Maximum pro Stunde, Tag, Woche und Monat bleiben exakt erhalten.
- Einzelne Minutenwerte und Zusammenfassungen feiner als 1 h gibt es nicht mehr. `interval=15m`
  liefert dort einen Wert pro Stunde.
- Ein Export ohne `interval` enthält nur noch vorhandene Minutenwerte. In der Antwort steht dann
  `hourly_only_before` mit einem Hinweis (`note`).
- **Das Löschen ist endgültig.** Wer die Minutenwerte behalten will, setzt `RAW_RETENTION_MONTHS=0`.

Den Job kannst du mit `POST /api/rollup` sofort auslösen.

Datenmenge mit WS90 und BLU H&T bei einer Messung pro Minute: etwa 1,2 MB pro Tag. Mit dem Standard
von 18 Monaten bleibt die Datenbank dauerhaft bei etwa 0,7 GB, danach wächst sie nur noch um rund
13 MB pro Jahr. Ältere Datenbanken stellt die App beim Start automatisch auf das kompaktere Format um.

## Backup

Alle Daten liegen in `./data`. Für ein konsistentes Backup im laufenden Betrieb:

```bash
docker compose exec -T -u shelly shelly-tracker python -c \
  "import sqlite3; s=sqlite3.connect('/data/shelly.db'); d=sqlite3.connect('/data/backup.db'); s.backup(d)"
```

Alternativ den Container kurz stoppen (`docker compose stop`) und `./data` kopieren.

## MariaDB statt SQLite

```bash
# in .env: DATABASE_URL=mysql+pymysql://shelly:<passwort>@db:3306/shelly  und  MARIADB_PASSWORD=<passwort>
docker compose -f docker-compose.yml -f docker-compose.mariadb.yml up -d --build
```

## Docker-Image bauen und veröffentlichen

```bash
docker build -t fehrenbacher/shelly-tracker:latest .
docker push fehrenbacher/shelly-tracker:latest
```

## Homepage-Schnipsel (`krec-homepage/`)

Wetter- und Hallendaten für die Vereinsseite: ein kleines PHP-Skript auf dem Webspace
holt die letzten Werte über `/api/export` und hält sie 60 Sekunden im Cache, dazu
HTML-Schnipsel, JavaScript, CSS und Icons. Einbau und lokaler Test stehen in
[krec-homepage/README.md](krec-homepage/README.md).

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest
```

Für die Auswertungen in `Analyse/` (PDF-Bericht, Grafiken) zusätzlich
`.venv/bin/pip install -r Analyse/requirements.txt`.

## Ordner

| Ordner | Inhalt |
|---|---|
| `app/` | die Anwendung (FastAPI): Abruf, Speicherung, Export, Startseite, Frühwarnsystem |
| `tests/` | Tests (`pytest`) |
| `config/` | Geräteliste (`devices.yaml` ist nicht im Repo, Vorlage: `devices.example.yaml`) |
| `deploy/` | `docker-compose.yml` für den Server, Anleitung in `docs/INSTALL-SERVER.md` |
| `krec-homepage/` | Schnipsel für die Vereinshomepage |
| `scripts/` | einmalige Hilfsskripte, z.B. Import der HT1-Historie aus der Shelly Cloud |
| `history/` | gesicherte Messreihen als CSV (HT1-Stundenwerte ab 04.09.2026) |
| `Analyse/` | Untersuchung „Bahn schwitzt“: Beobachtungen, Auswertungen, Kalibrierung, PDF-Bericht |

## Hinweis

Eine frühere PHP-Variante liegt unter:
`ssh://konstanzer-rec.de:/var/www/nextcloud/data/KREC/files/Homepage/Visitenkarte/docs_php/shelly-api/data.php`
