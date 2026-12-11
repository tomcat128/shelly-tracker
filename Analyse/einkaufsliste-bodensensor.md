# Einkaufsliste: Bodensensor für die Bahn

Ziel: die **Temperatur der Betonoberfläche messen**, statt sie aus der Hallenluft zu schätzen.
Der Sensor kommt in den 2 m breiten Streifen neben der Bahn, der aus demselben Beton besteht.
Hintergrund und Einbau stehen in [README.md](README.md), Abschnitt „Nächste Schritte“.

Stand der Preise: 11.12.2026. Es sind Momentaufnahmen aus der Amazon-Suche, Preis und
Verfügbarkeit bitte vor dem Kauf prüfen. Bei „Amazon-Suche“ ist kein bestimmtes Produkt verlinkt,
sondern eine Suche nach passenden Artikeln.

## So hängt alles zusammen

```
Fühler im Beton ──(3 Adern)──► Shelly Plus Add-on ──(aufgesteckt)──► Shelly Plus 1 ──(WLAN)──► Shelly Cloud ──► Tracker
                                                                          ▲
                                                           Strom: 12-V-Netzteil (Variante A)
                                                               oder 230 V (Variante B)
```

## Grundausstattung (immer nötig)

| # | Gerät | Wofür | Menge | ca. Preis | Link |
|---|---|---|---|---|---|
| 1 | **Shelly Plus 1** | Schickt die Messwerte per WLAN in die Cloud. Kann mit 12 V Gleichstrom oder 230 V betrieben werden. | 1 | 15–20 € | [Amazon](https://www.amazon.de/Shelly-elektronischen-kostenloser-Kompatibel-Garagentore/dp/B0B96TLL7G) |
| 2 | **Shelly Plus Add-on** | Wird auf den Shelly Plus 1 gesteckt. Hat die Klemmen VCC, DATA und GND für bis zu 5 Fühler und ist vom Netz getrennt. | 1 | 12–15 € | [Amazon](https://www.amazon.de/-/en/Shelly-Plus-Add-Interface-Temperature/dp/B0BRBMKB53) |
| 3 | **Temperaturfühler DS18B20, Shelly, 3 Stück, 1 m Kabel** | Ein Fühler an der Oberfläche, einer 4–5 cm tief, einer als Ersatz | 1 Pack | ca. 16 € | [Amazon](https://www.amazon.de/SHELLY-Temperatursensor-DS18B20-3-St%C3%BCck/dp/B0CVL1ZJZR) |
| 4 | **Feuchtraum-Abzweigdose IP65** mit Kabelverschraubungen | Gehäuse für Shelly und Add-on an der Wand | 1 | ca. 12 € | [Amazon](https://www.amazon.de/Abzweigdose-Wasserdicht-Aufputz-Verteilerkasten-150x110x70-Kabelverschraubungen/dp/B0F6YGYR7K) |
| 5 | **Wärmeleitpaste** (z. B. Arctic MX-4, 4 g) | Guter Wärmekontakt zwischen Fühler und Beton | 1 | ca. 6 € | [Amazon](https://www.amazon.de/ARCTIC-MX-4-Gramm-Hochleistungs-W%C3%A4rmeleitpaste-W%C3%A4rmeleitf%C3%A4higkeit/dp/B0045JCFLY) |
| 6 | **2K-Epoxid-Reparaturmörtel, 1 kg** | Bohrloch bündig verschließen | 1 | 15–25 € | [Amazon](https://www.amazon.de/SRM-50-Reparaturm%C3%B6rtel-auf-Epoxidharz-Basis/dp/B09W1BCYPJ) |

**Alternative zu Nr. 3, wenn die Dose mehr als 1 m vom Messpunkt entfernt ist:** Fühler mit
**3 m Kabel**. Dann ist kein Verlängern und keine Klemmstelle im feuchten Bereich nötig.
[Amazon: DS18B20 mit 3 m Kabel, 5 Stück](https://www.amazon.de/Temperatursensor-Wasserdicht-Kompatibel-Temperaturf%C3%BChler-Genauigkeit/dp/B0HKR8K1RM).
Das ist nicht das Original von Shelly, laut Verkäufer aber kompatibel.

## Stromversorgung: eine Variante wählen

### Variante A: 12-V-Steckernetzteil (empfohlen, wenn eine Steckdose in der Nähe ist)

Hier gibt es keine 230-V-Arbeiten in der Dose, das kann jeder selbst anschließen. Der Shelly
Plus 1 hat dafür eigene Klemmen (+12V und GND).

| # | Gerät | Wofür | Menge | ca. Preis | Link |
|---|---|---|---|---|---|
| 7A | **Steckernetzteil 12 V, 1 A, stabilisiert**, Hohlstecker 5,5 × 2,1 mm | Versorgung des Shelly | 1 | ca. 10 € | [Amazon](https://www.amazon.de/Schaltnetzteil-stabilisiert-Ausgangsspannung-Eco-Friendly-1000/dp/B00HZVQOK2) |
| 8A | **Hohlbuchse 5,5 × 2,1 mm auf Schraubklemmen** | Netzteilstecker an die Klemmen des Shelly anschließen | 1 | ca. 3–4 € | [Amazon](https://www.amazon.de/Stecker-Hohlbuchse-Terminal-Adapter-Druckklemme-DC-Buchse-Block-2-Pin/dp/B08LZ3FR43) |

Wichtig: Das Netzteil muss **stabilisiert** sein, so verlangt es Shelly.

### Variante B: fester 230-V-Anschluss

Der Shelly Plus 1 wird an L und N angeschlossen. **Das darf nur ein Elektriker machen.** Es
fallen keine weiteren Teile von dieser Liste an, Leitung und Sicherung stellt der Elektriker.

## Bei Bedarf

| # | Gerät | Wofür | Menge | ca. Preis | Link |
|---|---|---|---|---|---|
| 9 | **Installationskabel J-Y(St)Y 2×2×0,6, 10 m** | Fühlerkabel verlängern, falls die 1 m bzw. 3 m nicht reichen | 1 | ca. 10 € | [Amazon](https://www.amazon.de/Lapp-Telefonkabel-Telefonleitung-Fernmeldeleitung-Klingelleitung/dp/B08HM41NVW) |
| 10 | **WAGO 221-413 Hebelklemmen** | Fühlerkabel und Verlängerung verbinden, nur innerhalb einer Dose | 1 Pack | ca. 7–10 € | [Amazon](https://www.amazon.de/Wago-COMPACT-Verbindungsklemme-3-fach-221-413/dp/B01AKF3I58) |
| 11 | **Zweite IP65-Dose** | Für die Klemmstelle, falls verlängert wird | 1 | ca. 4–12 € | [Amazon](https://www.amazon.de/Abzweigdose-Verteilerdose-Feuchtraum-Aufputz-Nassraum/dp/B07K5Y3PK6) |
| 12 | **Bodenkabelkanal** (flach, überfahrbar) | Kabel über den Streifen zur Wand führen | nach Länge | – | [Amazon-Suche](https://www.amazon.de/s?k=bodenkabelkanal+flach) |
| 13 | **Steinbohrer 8 mm** | Loch für den Fühler, 1–2 cm tief | 1 | – | [Amazon-Suche](https://www.amazon.de/s?k=steinbohrer+8mm) |

## Summe

- **Variante A** (12-V-Netzteil, ohne „bei Bedarf“): etwa **90–110 €**.
- **Variante B** (230 V): etwa **75–95 €** plus Elektriker.

## Anschluss der Fühler am Add-on

| Ader (Shelly-Fühler) | Klemme am Add-on |
|---|---|
| rot | VCC |
| gelb (manchmal weiß) | DATA |
| schwarz | GND |

Mehrere Fühler werden parallel angeschlossen: alle roten an VCC, alle gelben an DATA, alle
schwarzen an GND. Bei Fühlern anderer Hersteller gilt die Farbangabe im Datenblatt.

## Vor dem Kauf klären

- Gibt es an der Waldseite eine **Steckdose** (Variante A) oder einen Stromanschluss für den
  Elektriker (Variante B)?
- Wie weit ist es vom Messpunkt bis zur Wand? Davon hängt ab, ob 1 m Kabel reicht, ob es 3 m sein
  müssen oder ob verlängert wird.
- Gibt es dort **WLAN-Empfang**? Das lässt sich mit dem Handy prüfen.

## Quellen

- Shelly Plus 1, Versorgung 110–240 V AC, 24–48 V DC oder 12 V DC:
  <https://www.shelly.com/de/blogs/documentation/shelly-plus-1>
- Shelly Plus Add-on, kompatible Geräte und bis zu 5 DS18B20:
  <https://www.shelly.com/de/blogs/documentation/shelly-plus-add-on>
