# Analyse: Halle der Rollsportanlage

**Bericht für den Vorstand:** [`Bericht-Bahn-schwitzt.pdf`](Bericht-Bahn-schwitzt.pdf)
(4 Seiten). Er wird mit `python3 Analyse/bericht_vorstand.py` neu erzeugt und braucht dafür
matplotlib und reportlab. Die Grafiken liegen auch einzeln in `bilder/`. Die Regenwerte
stammen vom DWD, Station Konstanz (`daten/`, Quelle: Deutscher Wetterdienst).

**Bericht Windschutz Südseite:** [`Bericht-Windschutz-Suedseite.pdf`](Bericht-Windschutz-Suedseite.pdf)
(8 Seiten): Querträger, Polycarbonat im Giebeldreieck und Vorhänge mit Maßen, Tragwerk, Kosten,
Nutzen und Vergleich mit Glas und Mauer. Neu erzeugen mit `python3 Analyse/bericht_windschutz.py`;
Maße und Kosten stehen dort als Konstanten bzw. Text und folgen
[massnahmenkatalog.md](massnahmenkatalog.md).

## Standort

Rollsportanlage, Salesianerweg 12, Konstanz.
Die Halle gehört dem Verein (KREC), das Grundstück ist gepachtet.

## Halle

Bilder: [Panorama von innen](https://www.konstanzer-rec.de/rollsportanlage.html) (Sommer) und
[Hallenbilder/](Hallenbilder/): Innenansicht mit geschlossenen Vorhängen (`hal.jpg`), Luftbild aus
80–100 m Höhe und Drohnenbild der Waldseite (beide 12.10.2026, `dji_fly_…`). Die Bilder haben
keine GPS- oder Richtungsdaten, die Himmelsrichtung ist also weiter offen.

- **Lauffläche:** Betonfläche, 20 × 40 m.
- **Dach:** Satteldach aus Wellplatten, innen Stahlbinder (leicht gebogen) im Abstand von 5 m.
  Die Halle ist überdacht und damit von oben weitgehend vor Nässe geschützt. Bei Starkregen im
  Sommer tropft aber stellenweise Wasser durch das **undichte Dach** auf die Bahn (Meldung
  12.12.2026).
  - **Baujahr 1996:** Das Dach über dem Rollfeld wurde im Mai 1996 eingeweiht, rund 1.350 m²
    (Vereinsseite konstanzer-rec.de: Geschichte und Spendeninformation).
    Ein Bericht von 1998 spricht von einer „teils gläsernen Überdachung“, es gibt also wohl auch
    einige Lichtplatten.
  - **Material: Faserzement ohne Asbest.** Laborprüfung einer Probe vom Dach (CRB Analyse Service,
    Prüfbericht 26-17097 vom 18.11.2026, Rasterelektronenmikroskop nach VDI 3866 Blatt 5): Asbest
    **nicht nachgewiesen**, künstliche Mineralfasern **nicht nachgewiesen**; Material Zement mit
    organischen Fasern (Nachweisgrenze 1 Massenprozent). Das passt zum Baujahr nach dem
    Asbestverbot von 1993. Für Arbeiten am Dach gelten also keine Asbest-Auflagen. Betreten darf
    man die Wellplatten trotzdem nicht, sie können durchbrechen.
- **Höhe** (gemessen 12.12.2026): Die Binder gehen an den Seiten senkrecht bis 4,00 m und steigen
  dann zur Mitte an; dort, wo sie sich treffen, sind es 7,70 m (Dachneigung ca. 16°).
- **Länge:** nach dem Panorama etwa 10 Felder, also rund 50 m (geschätzt). Das passt zur Dachfläche
  von 1.350 m² bei gut 26 m Breite mit Dachüberstand. Die Bahn liegt darin.
- **Waldseite:** die Stirnseite gegenüber dem Vereinsgebäude. Sie ist 25,58 m breit (von Stütze zu
  Stütze: 0,66 + 0,15 + 20,00 + 0,15 + 4,62 m, gemessen 12.12.2026) und bis unter den First offen,
  nur die Bande steht davor; zusammen etwa 150 m² (Rechteck bis 4 m: 102 m², Giebeldreieck: 47 m²). Davor liegen ein
  überdachter Kiesplatz mit Biertischen und einer Hütte, dann eine Wiese.
- **Längsseite mit Anzeigetafel = Hangseite:**
  - Im Bereich neben der Waldseite ist sie offen, auf etwa 1/6 der Länge. Die Öffnung lässt sich
    mit massiven Vorhängen schließen: vier große Bahnen (auf dem Sommer-Panorama zwei zu, zwei
    offen) und ein kleiner Vorhang rechts, um 90 Grad gedreht, der zwischen Stahlträger und Mauer
    bündig abschließt.
  - **Zum Winter hin sind alle Vorhänge geschlossen** (Stand 10.12.2026). Die nassen Tage im
    Dezember gab es also bei geschlossenen Vorhängen.
  - In den beiden Feldern direkt an der Waldseite hängen Planen mit X-Verspannung und, von innen
    gesehen, einem Netz davor. Der kleine, gedrehte Vorhang ist **komplett geschlossen**; sein
    oberer Teil ist eine **transparente Plane** (Sicht- und Lichtfenster). Durch sie sieht man auf
    dem Innenbild Bäume und die Mauerkrone, es ist aber keine Öffnung.
  - Zwischen Wand und Dach ist auf der ganzen Länge ein **offener Streifen**.
  - Dahinter steht eine Mauer, das **Gelände dahinter liegt höher** als die Halle. Der Hang ist
    dicht bewaldet, zwischen Halle und Hang verläuft ein schmaler Weg.
  - An der Ecke zur Waldseite führt ein **Fallrohr** vom Dach in den Boden (Drohnenbild). Wohin es
    entwässert, ist nicht bekannt.
- **Längsseite am Bach:** geschlossen (farbige Wände, Tribüne, Holzverkleidung); an der Ecke zur
  Waldseite ein Gitter.
- **Stirnseite am Vereinsgebäude:** Vereinsgebäude, dahinter Parkplatz und Straße.
- **Oberfläche:** hell, mit Linien für Rollhockey. Ob der Beton beschichtet oder versiegelt ist,
  ist nicht bekannt.
- Die Halle ist also nicht geschlossen: Außenluft, Wind und Luftfeuchte kommen direkt hinein.

## Umgebung

- **Lage zwischen Hang und Bach:** Auf der einen Längsseite steigt der bewaldete Hang an, auf der
  anderen fließt der **Bach in 2–5 m Abstand** an der Halle entlang. Regen- und Hangwasser läuft
  damit vom Hang **unter der Platte hindurch zum Bach**. Das passt dazu, dass nasse Tage oft auf
  kräftigen Regen folgen, und stützt Ursache 2 (Feuchte von unten). Wie hoch die Platte über dem
  Wasserstand des Bachs liegt, ist nicht bekannt.
  - **Beobachtung Sommer (Meldung 12.12.2026):** Bei Starkregen im Sommer wird die Bahn nicht von
    unten oder vom Hang her nass. Wasser auf der Bahn kommt dann nur durch das undichte Dach.
    Selbst bei viel Hangwasser drückt also keine sichtbare Nässe durch die Platte. Das schwächt
    die Theorie vom Hangwasser als direkte Ursache. Offen bleibt, ob ein durchnässter Untergrund
    die Platte im Winter **kälter** hält und sie so schneller beschlägt (indirekte Wirkung).
- **Ausrichtung:** Die offene Waldseite zeigt nach **Süden** (Google Maps). Die Halle liegt also in
  Nord-Süd-Richtung; nach dem Drohnenbild von Süden ist die Vorhang-/Hangseite im **Westen**, die
  Bachseite im **Osten**, das Vereinsgebäude im Norden.
- **Wald:** Die Halle ist auf allen Seiten dicht von Bäumen umgeben, die offene Stirnseite blickt
  auf eine Wiese mit Wald dahinter. Das Dach liegt großteils im Schatten und ist bemoost. Die Halle
  bekommt also wenig Sonne, Luft und Boden bleiben kühl und feucht; im Herbst fällt viel Laub
  (Dachrinnen!).
- **Drainage:** An der Waldseite gibt es bereits eine Drainage, die in den Bach entwässert.
- **Boden:** Das Gelände war früher Sumpfgebiet. Der Boden ist deshalb grundsätzlich etwas feuchter.

## Messdaten

| Gerät | Ort | Daten |
|---|---|---|
| **HT1** (BLU H&T ZB) | in der Halle, am Musikpult (siehe unten) | Temperatur, Luftfeuchte |
| **WS90** (Wetterstation) | am Clubheim | Temperatur, Luftfeuchte, Taupunkt, Luftdruck, Wind (Geschwindigkeit, Böen, Richtung), Niederschlag, Helligkeit, UV |

- **Außenbeleuchtung (Meldung 28.12.2026):** Ein Shelly Pro 2PM in der Shelly Cloud schaltet sie nach
  Zeitplan, derzeit täglich um 17 Uhr ein und um 21 Uhr aus, montags und donnerstags erst um 23 Uhr
  aus. Sie hängt an Kanal 1 (`switch:0`), im Tracker heißt das Gerät `LICHT`.
- **HT1 ab 04.09.2026:** Stundenwerte aus der Shelly Cloud, siehe [`history/ht1/`](../history/ht1/).
- **Beide Geräte ab 23.11.2026:** Minutenwerte des Trackers, abrufbar über die Export-API.
- **Lücken:** Die lokale Aufzeichnung hat bisher Lücken nachts und an Wochenenden.
- **WS90 erst später:** Zu den bisher beobachteten nassen Tagen (Oktober/November) gab es
  die WS90 noch nicht. Die Auswertung beruht deshalb nur auf dem HT1.
- **Standort HT1:** Das Musikpult ist der Holzkasten an der geschlossenen Längsseite am Bach, etwa
  in der Mitte der Halle, vor der unteren blauen Wandfläche, über ihm das Plakat „Schenzinger“ auf
  der rosa Fläche ([Panorama](https://www.konstanzer-rec.de/rollsportanlage.html)). Der Sensor sitzt
  also windgeschützt an der Wand, weit weg von der offenen Waldseite. Er misst die durchmischte
  Hallenluft, nicht die Luft, die an der Waldseite hereinkommt.
- **WS90 gegen HT1** (23.11.–13.12.2026, 486 Stunden): Die WS90 ist im Mittel 0,9 K kälter, die
  Luftfeuchte nachts 3 %-Punkte höher, tagsüber gleich; der Taupunkt liegt 0,6 K tiefer.
  Einzelne Stunden mit 2 %-Punkten weniger Feuchte an der WS90 kommen vor. Das liegt am Standort
  (draußen gegen Halle) und an der Messtoleranz. Wie viel davon die Sensoren selbst ausmachen,
  zeigt nur ein Vergleich nebeneinander.

## Problem: Der Boden „schwitzt“

An manchen Tagen ist die Betonfläche so nass, dass Rollschuhfahren unmöglich und gefährlich
ist. Dabei regnet es nicht herein, denn die Halle ist überdacht. Das Wasser bildet sich auf
der Fläche selbst.

Ziel der Analyse: verstehen, **unter welchen Bedingungen** das passiert. Daraus soll sich
ableiten lassen, wann es **vorherzusehen** ist und was **dagegen hilft**.

## Vermutete Ursachen (noch nicht geprüft)

1. **Kondensation (Tauwasser) von oben.** Wasser schlägt sich nieder, wenn eine Oberfläche
   kälter ist als der Taupunkt der Luft darüber. Der Beton ist eine große, schwere Platte und
   folgt Temperaturänderungen nur langsam. Typischer Fall: Nach kalten Tagen kommt plötzlich
   warme, feuchte Luft (Wetterumschwung, Tauwetter, Föhn-Ende). Durch die offene Waldseite
   strömt sie ungehindert in die Halle, und der noch kalte Boden beschlägt.
   Wahrscheinlich ist das die Hauptursache.
2. **Feuchte von unten.** Der Untergrund ist ehemaliges Sumpfgebiet und liegt am Bach. Ohne
   wirksame Sperrschicht kann Feuchte durch den Beton nach oben ziehen. Das hielte den Boden
   dauerhaft eher feucht und kalt (Verdunstungskälte) und verstärkt Ursache 1.
3. **Wenig Luftaustausch über der Fläche.** Feuchte Luft vom Wald und Bach steht bei
   Windstille über dem Boden, und die Fläche trocknet schlecht ab.

Die Daten können Ursache 1 prüfen. Liegt der Taupunkt der Hallenluft an den „Schwitztagen“
über der Bodentemperatur, ist es Kondensation.

## Was für die Analyse fehlt

- **Bodentemperatur:** Der HT1 misst die Luft am Musikpult, nicht den Beton. Bis ein Fühler
  direkt auf oder knapp unter der Betonoberfläche liegt, lässt sich die Bodentemperatur nur
  schätzen, zum Beispiel über das Mittel der Lufttemperatur der vorangegangenen 1–3 Tage.
- **Bekannte Schwitztage:** Daten (und wenn möglich Uhrzeiten), an denen der Boden nass war.
  Auch Tage, an denen er sicher trocken war, helfen. Nur damit lässt sich prüfen, ob eine
  Regel die Ereignisse wirklich vorhersagt.

## Erste Auswertung (Stand 11.12.2026)

Grundlage sind die HT1-Stundenwerte vom 04.09. bis 23.11.2026 (79 Tage) und die
beobachteten nassen Tage in [`beobachtungen.csv`](beobachtungen.csv). Die Auswertung macht
[`taupunkt_analyse.py`](taupunkt_analyse.py) (`python3 Analyse/taupunkt_analyse.py`).

**Vorgehen:** Für jede Stunde wird der Taupunkt der Hallenluft berechnet (aus Temperatur
und Luftfeuchte, Magnus-Formel). Als Ersatz für die Bodentemperatur dient das Mittel der
Lufttemperatur der letzten 48 Stunden. Kennzahl pro Tag ist der größte
**Taupunkt-Überschuss**, also Taupunkt minus geschätzte Bodentemperatur.

**Ergebnis:** Alle vier nassen Tage gehören zu den sechs Tagen mit dem höchsten
Taupunkt-Überschuss, von 79 Tagen.

| Rang | Tag | Beobachtung | Überschuss | Stunden mit Überschuss > 0 | Am stärksten |
|---|---|---|---|---|---|
| 1 | Di, 17.11. | **nass** | +3,2 K | 23 | 14 Uhr: Luft 11,9 °C, Taupunkt 10,9 °C, Boden ≈ 7,7 °C |
| 2 | Mo, 16.11. | ? | +3,2 K | 24 | 13 Uhr: Luft 9,1 °C, Taupunkt 8,0 °C, Boden ≈ 4,8 °C |
| 3 | Mi, 14.10. | ? | +3,0 K | 19 | 14 Uhr: Luft 16,9 °C, Taupunkt 14,7 °C, Boden ≈ 11,7 °C |
| 4 | Di, 10.11. | **nass** | +2,7 K | 17 | 15 Uhr: Luft 10,9 °C, Taupunkt 10,1 °C, Boden ≈ 7,4 °C |
| 5 | So, 25.10. | **nass** | +2,1 K | 5 | 15 Uhr: Luft 11,8 °C, Taupunkt 10,7 °C, Boden ≈ 8,6 °C |
| 6 | Mi, 11.11. | **nass** | +1,7 K | 24 | 3 Uhr: Luft 10,2 °C, Taupunkt 9,9 °C, Boden ≈ 8,2 °C |
| 7 | So, 15.11. | ? | +1,0 K | 2 | |

Nach Rang 6 fällt die Kennzahl deutlich ab. Die Regel **„Taupunkt-Überschuss ≥ 1,5 K“**
erkennt alle vier nassen Tage und markiert zusätzlich nur den 16.11. und den 14.10. Mit
72 statt 48 Stunden für die Bodenschätzung bleibt das Bild gleich.

Das Muster ist an allen nassen Tagen gleich: Nach kühleren Tagen steigen Temperatur und
Luftfeuchte (über 90 %), und der Taupunkt der Luft liegt über der Temperatur, die der Beton
noch hat. Das spricht klar für **Kondensation** (Ursache 1).

**Vorsicht bei der Deutung:**
- Es sind erst 4 nasse Tage, und es gibt noch keine bestätigt trockenen Tage.
- Die Bodentemperatur ist geschätzt, nicht gemessen. Wie viel Feuchte von unten dazukommt
  (Ursache 2), lässt sich so nicht trennen.
- Die Schwelle von 1,5 K ist aus genau diesen Tagen abgeleitet und muss sich an neuen Tagen
  erst bewähren.

## Zweite Auswertung: trockene Tage, Regen und Zeit ab 23.11. (Stand 11.12.2026)

**Neue Beobachtungen:** Am 14.10., 15.11. und 16.11. war die Bahn trocken, trainiert werden
konnte mindestens bis 20 Uhr. Damit ist die Regel „Überschuss ≥ 1,5 K“ allein **zu
grob**: Der 14.10. (+3,0 K) und der 16.11. (+3,2 K) hatten genauso viel
Kondensationspotenzial wie die nassen Tage. Andere Modelle für die Bodentemperatur
(gleitende Mittel und exponentielle Glättung über 12 h bis 20 Tage) trennen die Tage
ebenfalls nicht. Mit den HT1-Werten allein sind der 16.11. (trocken) und der 17.11. (nass)
nicht zu unterscheiden.

**Regen als zweiter Faktor:** Mit den Stundenwerten der DWD-Station Konstanz (Station 2712,
öffentliche Daten) ergibt sich:

| Tag | Beobachtung | max. Überschuss (6–20 Uhr) | Regen 48 h vor 8 Uhr |
|---|---|---|---|
| 14.10. | trocken | +3,0 K | 0,3 mm |
| 25.10. | **nass** | +1,6 K | 6,4 mm |
| 10.11. | **nass** | +2,7 K | 41,4 mm |
| 11.11. | **nass** | +1,7 K | 46,7 mm |
| 15.11. | trocken | < 0 | 0,0 mm |
| 16.11. | trocken | +3,1 K | 7,8 mm |
| 17.11. | **nass** | +3,2 K | 18,8 mm |

- Drei der vier nassen Tage folgten auf **kräftigen Regen** (19–47 mm in 48 h). Bei keinem
  trockenen Tag war das so. Das passt zu Ursache 2: Der ehemalige Sumpfboden am Bach ist
  dann durchnässt, und die Platte wird von unten feucht und kalt.
- Der 25.10. (nass, wenig Regen) und der 16.11. (trocken, etwas mehr Regen und mehr
  Überschuss) widersprechen sich. Hier fehlt noch ein Faktor. Am 25.10. war es sehr windig
  (DWD 5–8 m/s aus WSW). Ob Wind feuchte Luft durch die offene Seite drückt, hängt davon
  ab, wohin diese Seite zeigt. Für den 16.11. fehlen beim DWD die Windwerte am Vormittag.

**Arbeitsregel** (aus 7 Tagen abgeleitet, also vorläufig):
- **hohes Risiko:** Überschuss ≥ 1,5 K **und** ≥ 10 mm Regen in den 48 h davor
- **erhöhtes Risiko:** Überschuss ≥ 1,5 K ohne viel Regen davor
- **gering:** Taupunkt bleibt unter der geschätzten Bodentemperatur

**Nachtrag 19.12.2026: Regen am Tag selbst.** Hinweis des Nutzers: An allen nassen Tagen hat es
auch geregnet. Nach DWD (6–22 Uhr) stimmt das für alle 6 nassen Tage bis 13.12. (0,7–18,5 mm am
Tag), aber auch an 21 von 98 trockenen Tagen (≥ 0,5 mm, darunter 14.10. 3,3 mm, 16.11. 16,4 mm,
11.12. 7,7 mm). Regen ist damit bisher fast eine Voraussetzung, aber kein Auslöser: Er kommt mit
der milden, feuchten Luft, die den Taupunkt über den kalten Boden hebt. Die trockenen Nebeltage
16.12. und 18.12. hatten beim DWD keinen Regen; die WS90 meldet an Nebel- und Nieseltagen
trotzdem rund 2 mm (16.12. 2,1, 18.12. 1,9, 19.12. 2,3 mm) und taugt dafür nicht. Für den
19.12. fehlen die DWD-Werte noch. Wenn sich das hält, könnte „kein Regen vorhergesagt“ die
Wahrscheinlichkeit senken (mit `kalibrierung.py` prüfen).

**Zeit ab 23.11.:** HT1 lückenlos aus der Shelly Cloud, WS90 und HT1 vom Server-Tracker,
Regen vom DWD (bis 10.12.) und von der WS90.

| Tag | max. Überschuss | Stunden ≥ 1,5 K (6–20 Uhr) | rH max | Regen 48 h (DWD / WS90) | Einschätzung |
|---|---|---|---|---|---|
| Mo, 30.11. | +2,3 K | 9 | 93 % | 3,6 / 2,9 mm | **möglich**: ähnlich wie 25.10. (nass) und 14.10. (trocken). Später: **unklar**, wohl kaum Training (siehe unten) |
| Do, 10.12. | **+3,5 K** | **15** | 96 % | 7,3 / 3,1 mm, dazu 5 mm am Tag | **wahrscheinlich nass** |
| alle anderen Tage | ≤ +0,9 K | 0 | | | gering |

Der **10.12.** ist das deutlichste Ereignis seit dem 17.11. und ein Lehrbuchfall: Nach
einer Woche mit 2–5 °C war die Platte geschätzt nur 1–3 °C kalt. Dann stieg die Hallenluft
von 2 °C (9.12. abends) auf 7 °C bei 94–96 % Luftfeuchte. Von Mitternacht bis 22 Uhr lag der
Taupunkt durchgehend 1,5–3,5 K über dem Boden, so lange wie an keinem anderen Tag in den
Daten. Nach der Arbeitsregel ist es nur „erhöht“, weil der Regen davor fehlt. Dauer und Stärke
des Überschusses übertreffen aber alle beobachteten Tage, auch den trockenen 16.11.
(12 Stunden). Am 11.12. vormittags fällt der Überschuss unter 0, der Boden dürfte abtrocknen.

**Hinweise zu den Daten:**
- Die WS90 meldet am 4. und 5.12. Regen, der DWD nicht. Vermutlich hat der Regensensor auf
  Tau oder Nebel reagiert. Für Regenmengen ist der DWD deshalb verlässlicher.
- Die WS90 misst am Clubheim fast keinen Wind (meist unter 1 m/s), der Standort ist
  geschützt. Für Wind ist der DWD aussagekräftiger.

## Bestätigung: 10.12. war nass (Stand 11.12.2026)

Am 10.12. war die Bahn nass, gesichert ab 15 Uhr (Trainingsbeginn). Die Auswertung hatte
den Tag vorher aus den Daten als „wahrscheinlich nass“ eingestuft. Das ist der erste Test
an einem Tag, der nicht zur Herleitung benutzt wurde.

Der Regen davor war mit 7,3 mm unter der 10-mm-Schwelle der Arbeitsregel. Das
Regenkriterium ist also **nicht notwendig**. Was jetzt alle 5 nassen von den 3 trockenen
Tagen trennt, ist die **Luftfeuchte in der Halle am Nachmittag** bei gleichzeitigem
Taupunkt-Überschuss:

| Tag | Beobachtung | Überschuss 15 Uhr | rH 15 Uhr | Stunden ≥ 1,5 K (0–20 Uhr) |
|---|---|---|---|---|
| 14.10. | trocken | +2,8 K | 86 % | 7 |
| 15.11. | trocken | −0,5 K | 88 % | 0 |
| 16.11. | trocken | +2,5 K | 88 % | 16 |
| 25.10. | nass | +2,1 K | 92 % | 2 |
| 10.11. | nass | +2,7 K | 94 % | 9 |
| 11.11. | nass | +1,6 K | 96 % | 8 |
| 17.11. | nass | +2,7 K | 89 % | 6 |
| 10.12. | nass | +3,4 K | 94 % | 20 |

Die Grenze liegt zwischen 88 und 89 %. Das ist knapp und kann Zufall sein. Physikalisch
passt es aber: Bei 86–88 % verdunstet Wasser auf dem Boden schneller wieder, als es sich
niederschlägt. Bei über 90 % bleibt es liegen.

## Verlauf über den Tag: Es beginnt an der Waldseite

Am 25.10. war die Bahn um 10 Uhr nur auf 1–2 m an der Waldseite nass, der Rest noch in
Ordnung. Gegen 14 Uhr war die ganze Bahn nass. Die Hallenwerte zeigen denselben Ablauf:

| Uhrzeit | Taupunkt über Boden (HT1, Halle) | Beobachtung |
|---|---|---|
| 10 Uhr | −0,8 K | nur Streifen an der Waldseite nass |
| 12 Uhr | +0,5 K | |
| 14 Uhr | +1,6 K | ganze Bahn nass |

Der HT1 am Musikpult misst die durchmischte Hallenluft. Die feuchte Außenluft trifft aber
zuerst auf den Rand an der Waldseite. Dort kann der Boden auch kälter sein (Schatten,
Waldnähe).

Passend dazu am 9./10.12.: Der Taupunkt außen (WS90) lag 0,3–0,5 K über dem in der Halle und
stieg etwa **2 Stunden früher** über die geschätzte Bodentemperatur (9.12. um 18 statt
20 Uhr). Die WS90 eignet sich damit als **Frühindikator**. Das beruht bisher auf einem
Ereignis.

Folgerung für den Bodenfühler: Er gehört an die **Waldseite**, wo die Bahn zuerst nass wird.

**Vergleich mit dem Vorjahr (Meldung 11.12.2026):** Bevor der kleine, gedrehte Vorhang an der
Westseite (Hangseite) eingebaut war, wurde die Bahn **auch von Westen her** nass. Seit er da ist,
wird sie **gleichmäßig von Süden her** feucht.

- Die Nässe beginnt also dort, wo Außenluft hereinkommt. Schließt man eine Öffnung, verschwindet
  dieser Ausgangspunkt. Das spricht klar für **Kondenswasser aus der einströmenden Luft**
  (Ursache 1).
- Käme die Feuchte an der Westseite von unten aus dem Hang (Ursache 2), hätte ein Vorhang daran
  nichts geändert. Für die Westseite spricht die Beobachtung also gegen Feuchte von unten als
  Hauptursache; ganz ausschließen lässt sie sich damit nicht (Folientest).
- Dazu passt: Auch bei Starkregen im Sommer kommt kein Wasser von unten oder vom Hang durch die
  Platte, nur durch das undichte Dach (Meldung 12.12.2026).
- Für die Maßnahmen ist das der bisher beste Hinweis: **Ein Vorhang an der Südseite sollte dort
  genauso wirken** wie der kleine Vorhang an der Westseite. Es beruht auf einem Vergleich über
  zwei Jahre, nicht auf Messungen.

## Dritte Auswertung: alle übrigen Tage trocken, Frühwarnsystem (Stand 11.12.2026)

**Neue Information:** An allen Tagen, die nicht ausdrücklich als nass gemeldet sind, war die Bahn
in der Regel trocken. Damit sind alle 95 Tage vom 05.09. bis 10.12.2026 beschriftet: 5 nass,
90 trocken. Auch der **30.11.** galt damit zunächst als trocken, obwohl die Auswertung ihn als
„möglich“ eingestuft hatte. Nachtrag: Der 30.11. ist **unklar**, siehe „Laufende Prüfung“.

**Kalibrierung** mit [`kalibrierung.py`](kalibrierung.py) an allen Tagen:
- Wahrscheinlichkeit je Stunde = `0,9 · s(4 · (Überschuss − 1,5 K)) · s(0,8 · (Luftfeuchte − 91 %))`
  mit der logistischen Kurve `s`.
- Wahrscheinlichkeit eines Tages = höchster Stundenwert zwischen 6 und 22 Uhr (`warn.DAY_HOURS`, die
  Zeit, in der die Bahn genutzt wird; bis 13.12. 8–20 Uhr, mit gleichem Ergebnis: dieselben Tage über und
  unter 50 %, 14.10. 53 %).

| | nasse Tage | auffällige trockene Tage | übrige trockene Tage |
|---|---|---|---|
| Wahrscheinlichkeit | 51–88 % (25.10.: 62 %, 11.11.: 51 %) | 14.10.: 53 %, 16.11.: 34 % (30.11.: 35 %, jetzt unklar) | höchstens 1 % |

- **Obergrenze 90 %:** Der 16.11. sieht in allen Messwerten aus wie ein nasser Tag. Das Modell
  gibt deshalb nie mehr als 90 % aus.
- **Bewusst flach gewählt:** Eine schärfere Kurve passt rechnerisch etwas besser, ist bei nur 5 nassen
  Tagen aber wahrscheinlich überangepasst.
- **Umgesetzt in** `app/warn.py`, als Seite `/warnsystem` des Trackers: Wahrscheinlichkeit jetzt,
  heute und morgen. Für morgen wird eine Wettervorhersage verwendet, die an die Hallenwerte
  angepasst ist.

## Vierte Auswertung: Wind (Stand 11.12.2026)

Die offene Waldseite zeigt nach Süden. Wind aus Süd bis West kann also direkt in die Halle wehen.

**DWD Konstanz (Station 2712)**, stündlicher Wind, Mittel 8–20 Uhr:

| Tag | Beobachtung | Richtung | Wind (Mittel / max.) |
|---|---|---|---|
| 14.10. | trocken | Ost (114°) | 1,6 / 2,9 m/s |
| 25.10. | **nass** | WSW (254°) | 5,9 / 8,4 m/s |
| 16.11. | trocken | West (266°) | 4,0 / 5,9 m/s |
| 17.11. | **nass** | WSW (254°) | 4,5 / 10,9 m/s |
| 30.11. | unklar | ONO (71°) | 1,1 / 2,1 m/s |
| 10.12. | **nass** | WSW (258°) | 4,8 / 8,7 m/s |

Für 10.11., 11.11., 15.11. und 11.12. fehlen beim DWD die Windwerte. Im Mittel der Saison
(05.09.–10.12.) wehte der Wind tagsüber mit 2,4 m/s.

- **Alle vier nassen Tage mit Winddaten hatten kräftigen Wind aus WSW** (4,5–5,9 m/s im Mittel).
  So kommt milde, feuchte Atlantikluft an. Der Wind drückt sie in die offene Südseite und bringt
  sie schneller an den kalten Boden.
- Zwei der drei „Doppelgänger“, die in Taupunkt und Luftfeuchte wie nasse Tage aussahen, hatten
  nur **schwachen Ostwind** (14.10., 30.11.). Das kann erklären, warum sie trocken blieben bzw.
  unklar sind.
- Der 16.11. passt nicht ganz: West mit 4,0 m/s, trotzdem trocken. Er hatte aber nur 86–88 %
  Luftfeuchte.
- **WS90 vor Ort** (23.11.–11.12.): Die Station zeigt fast immer Süd bis Südsüdwest, auch bei
  Windstille; im Tal wird der Wind offenbar umgelenkt. Am 9./10.12. kam er beständig aus
  180–215°, also direkt in die offene Südseite, und war mit 1,3–1,6 m/s (Böen bis 8,4 m/s)
  deutlich stärker als an den Tagen davor (0,2–0,8 m/s). Ob die Station genau nach Norden
  ausgerichtet ist, ist nicht geprüft.
- **Vorläufig:** Wind ist ein vielversprechender dritter Faktor neben Taupunkt und Regen, beruht
  aber auf 6 Tagen. Für das Modell noch nicht genutzt.

## Laufende Prüfung des Frühwarnsystems

Gemeldete Tage seit dem Start von `/warnsystem` (11.12.2026). Die Prozentwerte sind das, was die
Seite zum Zeitpunkt der Meldung angezeigt hat.

| Tag | Meldung | Warnsystem | Hallenwerte zur Meldung | passt? |
|---|---|---|---|---|
| Fr, 11.12. | 12 Uhr trocken, befahrbar | 10 %, „voraussichtlich trocken“ | 5,5 °C, 89 %, Taupunkt 1,2 K unter Boden (geschätzt) | ja |
| So, 13.12. | 15:30 trocken; 18 Uhr gefahren, an der Südseite vermutlich schon leicht feucht; **19:15 Uhr zu 75 % feucht**, nur noch Nordseite, dann Training abgebrochen | 15 Uhr 3 %; aus Messwerten 17 Uhr 51 %, 18 Uhr 66 %, 19 Uhr 72 % | 18 Uhr: 5,3 °C, 93 %, Taupunkt 2,0 K über Boden | ja, nass (Südseite etwa 1 h nach dem Anstieg feucht) |
| Mi, 16.12. | trocken bis 22:30, trotz dichtem Nebel von morgens bis abends | ganzer Tag 0 % (Vorabend 1 %, zwei Tage vorher 0 %) | 6–22 Uhr: 2,6–4,1 °C, 93–95 %, Taupunkt 1,6–3,4 K **unter** Boden | ja |
| Fr, 18.12. | 16:30 und 20:30 trocken, befahrbar | gespeichert 0 % (Vorabend und 2 Tage); aus Messwerten höchstens 27 % (14 Uhr) | 14 Uhr: 5,2 °C, 93 %, Taupunkt 1,4 K über Boden | ja |
| Sa, 19.12. | 13 Uhr kleine Ecke im Südwesten leicht feucht; **ca. 15:30 südliche Hälfte nass**, blieb so; Nordhälfte in Ordnung | gespeichert Vorabend 23 %, zwei Tage vorher 0 % (ICON); aus Messwerten 13 Uhr 37 %, 14 Uhr 68 %, 15 Uhr 72 %, Waldseite 81 % | 15 Uhr: 5,2 °C, 97 %, Taupunkt 1,9 K über Boden | Messwerte ja; **Vorhersage nein** |
| So, 20.12. | 9 Uhr noch trocken; **ab ca. 11 Uhr von der Waldseite her 25 % nass, ab 12:30 etwa 75 %** | gespeichert Vorabend 28 % (Median 7 %, Météo-France 86 %), zwei Tage vorher 50 %; um 22 Uhr am Vorabend Median 65 %; aus Messwerten 10 Uhr 64 %, 11 Uhr 81 %, 12–15 Uhr 85–87 % | 12 Uhr: 5,9 °C, 99 %, Taupunkt 2,3 K über Boden | Messwerte ja; Vorabend nein (Lauf von 22 Uhr ja) |

- **11.12.:** Taupunkt unter der geschätzten Bodentemperatur, also kein Kondenswasser. Die
  Luftfeuchte von 89 % allein reicht nicht. Der Tag nach dem nassen 10.12. war damit trocken.
- **13.12.: kein Fehlalarm.** Um 18 Uhr ließ sich noch fahren, an der Südseite (Waldseite) war
  die Bahn aber vermutlich schon leicht feucht. Um 19:15 Uhr war sie zu etwa 75 % feucht; trainieren ging nur noch an der Nordseite, danach wurde
  das Training abgebrochen. Der Taupunkt in der Halle
  (4,3 °C) lag ab etwa 17 Uhr rund 2 K über dem geschätzten Boden (2,3 °C), bei 93 % Luftfeuchte,
  der Anstieg begann gegen 16 Uhr. Das Modell lag um 17 Uhr bei 51 %, um 19 Uhr bei 72 %.
  - **Verzögerung:** Zwischen „Taupunkt über Boden“ (ab etwa 17 Uhr) und leicht feuchter Südseite
    lag hier etwa 1 Stunde, bis zur großteils feuchten Bahn gut 2 Stunden. Die Stundenwerte des Modells zeigen also, wann die Bedingungen da sind, nicht wann
    die Bahn schon nass ist. Für die Tageswahrscheinlichkeit spielt das keine Rolle, für die Angabe
    „jetzt“ schon: Eine hohe Zahl heißt „wird bald nass“, nicht „ist schon nass“.
  - **Zuerst nass wird die Südseite (Waldseite), zuletzt die Nordseite:** Am 13.12. war die
    Südseite um 18 Uhr vermutlich als Erstes feucht, die Nordseite blieb am längsten befahrbar.
    Am 25.10. war morgens ebenfalls zuerst die Waldseite nass. Das passt dazu, dass feuchte Außenluft über die offene
    Waldseite hereinkommt und sich dort zuerst niederschlägt.
  - Die gespeicherten Vorhersagen (Vorabend 88 %, zwei Tage vorher 90 %, abends am höchsten) haben
    damit getroffen.
- **16.12.: Nebel allein macht die Bahn nicht nass.** Den ganzen Tag lag dichter Nebel über der
  Stadt, die Halle hatte 93–95 % Luftfeuchte. Trotzdem blieb die Bahn trocken, wie vorhergesagt (0 %).
  Der Beton war nach den milden Tagen davor wärmer als die Luft: geschätzt 4,3–5,2 °C gegen einen
  Taupunkt von 1,6–3,2 °C, also 1,6–3,4 K darunter. Nebel heißt nur, dass die Luft selbst gesättigt
  ist; Wasser schlägt sich erst auf Flächen nieder, die kälter als der Taupunkt sind. Gefährlich ist
  die umgekehrte Lage: milde, feuchte Luft nach kalten Tagen (10.12., 13.12.). Zusammen mit dem
  11.12. (89 %, trocken) bestätigt das, dass das Modell zu Recht auf „Taupunkt über Boden“ setzt
  und nicht auf die Luftfeuchte allein.
  - **Zeitlicher Verlauf der Vorabend-Vorhersage** (12.12., 18:05 Uhr), nachgerechnet mit dem
    Open-Meteo-Lauf vom Vortag und der vom Server gespeicherten Korrektur (T −0,5 K, Taupunkt +0,8 K);
    die Spitze von 88 % um 21/22 Uhr stimmt mit dem gespeicherten Wert überein:

    | Uhr | 15 | 16 | 17 | 18 | 19 | 20–22 |
    |---|---|---|---|---|---|---|
    | Vorhersage Vorabend | 12 % | 20 % | 35 % | 76 % | 87 % | 87–88 % |
    | aus Messwerten | 3 % | 22 % | 51 % | 66 % | 72 % | 61–67 % |
    | Bahn | trocken (15:30) | | | Südseite leicht feucht | 19:15 zu 75 % feucht | Abbruch |

    Die Vorhersage sah die Nässe also ab etwa 18 Uhr, nicht schon ab 15 Uhr, und lag damit zeitlich
    richtig. Nur die Höhe war zu hoch: Der vorhergesagte Taupunkt lag abends rund 1 K über dem
    gemessenen (5,4 statt 4,4 °C). Die Angabe „nachmittags 80 %“ zwei Tage vorher ist der höchste
    Wert zwischen 14 und 18 Uhr, gerundet, und bedeutet nicht „den ganzen Nachmittag“; welche Stunde
    es war, ist nicht gespeichert und mit den Vorlauf-Daten von Open-Meteo nicht nachzurechnen.
  - **Folge (14.12.):** Die Karten heute und morgen nennen jetzt den Zeitraum ab 50 %
    („wahrscheinlich nass ab ca. 18 Uhr“) mit dem Hinweis, dass das Wasser meist etwas später und
    zuerst an der Südseite sichtbar wird. Die Push-Meldung nennt die Uhrzeit ebenfalls. Der Server
    speichert den Stundenverlauf jeder Vorhersage.
- `kalibrierung.py` wertet nur abgeschlossene Tage aus. Der 11.12. geht also ab dem 12.12. in die
  Prüfung ein. Die Meldung gilt für den Vormittag. Wird die Bahn später doch nass, den Eintrag in
  `beobachtungen.csv` ändern.
- **30.11. jetzt „unbekannt“:** An dem Tag waren wenige Läufer da und es gab viele Abmeldungen,
  wahrscheinlich wurde kaum oder gar nicht trainiert. Dass niemand eine nasse Bahn gemeldet hat,
  heißt deshalb wenig, die Bahn kann auch nass gewesen sein. Das Modell lag bei 35 %, im Archiv
  (Serverdaten) bei 40 %. Der Tag zählt in der Kalibrierung nicht mehr mit. Die Parameter bleiben:
  Ohne den 30.11. wäre eine schärfere Kurve nur wenig besser (Log-Loss 2,63 statt 2,79).
- Kalibrierung mit dem Stand vom 11.12. unverändert: alle 5 nassen Tage ≥ 50 %, einziger
  Fehlalarm ≥ 50 % bleibt der 14.10. Die Parameter in `app/warn.py` bleiben, wie sie sind.
- **Kalibrierung Stand 14.12.** (98 Tage, 6 nass): alle 6 nassen Tage ≥ 50 % (13.12.: 72 %),
  einziger Fehlalarm ≥ 50 % bleibt der 14.10. (53 %), 11.12. 4 %. Das beste Raster ist schärfer
  (Log-Loss 2,88 statt 3,17), trennt aber dieselben Tage. Die Parameter bleiben.

## Tendenz für drei bis fünf Tage (ab 15.12.2026)

Auf Wunsch zeigt `/warnsystem` für die drei Tage nach übermorgen eine grobe **Tendenz** ohne
Prozentwert: „eher nass möglich“ oder „eher trocken möglich“. Drei bis fünf Tage im Voraus liegt die
Vorhersage von Temperatur und Taupunkt oft 2–3 K daneben, mehr als der Abstand, der über nass oder
trocken entscheidet. Deshalb rechnet die Tendenz mit derselben Kurve, verbreitert um einen
angenommenen Fehler von 2,5 K (`TENDENCY_SIGMA`), und ordnet den Tag nur in eine von zwei Klassen ein
(Grenze 50 %, festgelegt vom Nutzer am 15.12.; zuerst gab es drei Klassen mit Grenzen 20 % und 50 %). Beispiel 15.12. für So 20.12. (ICON): Taupunkt − Boden höchstens +0,8 K bei
100 % Feuchte. Ohne Verbreiterung wären das 5 %, mit Verbreiterung 35 % („eher trocken möglich“);
Fr 18.12. 18 %, Sa 19.12. 22 %. Die Tendenz ist nicht
kalibriert und wird nicht im Vorhersage-Protokoll gespeichert. Abschalten mit `WARN_TENDENCY=false`.

Probe an den 98 Tagen mit Messwerten statt Vorhersage (also bei perfekter Vorhersage): 3 der 6 nassen
Tage „eher nass möglich“ (10.11. 58 %, 17.11. 59 %, 10.12. 65 %), die übrigen 3 knapp darunter
(25.10. 41 %, 11.11. 45 %, 13.12. 47 %). Alle 92 trockenen Tage „eher trocken möglich“ (höchster
Wert 14.10. mit 38 %). Die Tendenz schlägt also nur bei deutlichen Lagen an und übersieht knappe nasse
Tage; die genauere Einschätzung ab übermorgen bleibt maßgeblich.

## Wettermodelle im Vergleich: ICON allein oder gemeinsam? (18.12.2026)

Anlass: Am 18.12. hatte der Server am Vorabend 0 % gespeichert, gemessen wurden um 14 Uhr 28 %. Für
den 19./20.12. lagen die Modelle weit auseinander (ICON 7 % / 4 %, ECMWF 68 % / 40 %, GFS 2 % / 28 %,
Météo-France 65 % / 34 %).

`Analyse/modellvergleich.py` stellt für jeden Tag ab dem 07.09. die Vorhersage nach, die der Server am
Vorabend und zwei Tage vorher um 18 Uhr gemacht hätte. Dafür nimmt es die damals gerechneten Läufe
der Modelle (Open-Meteo „Previous Runs“), mit derselben Korrektur an die Halle wie `app/warn.py`.
101 Tage, 6 nass, 95 trocken (30.11. unklar, ausgelassen). MeteoSwiss = ICON-CH2 (2 km, Alpenraum
und Bodensee).

| Methode | Log-Loss Vorabend | nass ≥ 50 % | trocken ≥ 50 % | Log-Loss 2 Tage vorher | nass ≥ 50 % | trocken ≥ 50 % |
|---|---|---|---|---|---|---|
| ICON (heute im Server) | 7,99 | 2/6 | 1 | 21,95 | 2/6 | 3 |
| ECMWF | 7,24 | 4/6 | 1 | 9,53 | 4/6 | 3 |
| GFS | 15,37 | 3/6 | 3 | 10,38 | 5/6 | 4 |
| Météo-France | 10,25 | 5/6 | 3 | 22,50 | 4/6 | 7 |
| MeteoSwiss | 8,42 | 4/6 | 1 | 14,53 | 2/6 | 2 |
| Median ICON/ECMWF/GFS/MF | 6,65 | 4/6 | 1 | 9,88 | 3/6 | 2 |
| Median ohne GFS (ICON/ECMWF/MF) | 6,98 | 3/6 | 2 | 13,94 | 3/6 | 3 |
| Median ICON/ECMWF/MeteoSwiss | **6,50** | 4/6 | 1 | 13,48 | 2/6 | 2 |
| Median ICON/ECMWF/MF/MeteoSwiss | 6,95 | 3/6 | 1 | 12,13 | 2/6 | 3 |
| **Median aller 5** | 6,68 | 3/6 | 1 | **9,76** | 3/6 | 3 |
| Mittel aller 5 | 7,38 | 4/6 | 1 | 10,48 | 3/6 | 3 |
| Maximum aller 5 | 14,75 | 6/6 | 5 | 25,96 | 6/6 | 12 |
| Messwerte (perfekte Vorhersage) | 4,86 | 6/6 | 1 | 4,86 | 6/6 | 1 |

- ICON allein ist am Vorabend mittelmäßig und zwei Tage vorher das schwächste Modell: Dort erreichen
  nur 2 der 6 nassen Tage überhaupt 20 % (25.10. 9 %, 11.11. 4 %, 17.11. 0 %, 10.12. 3 %).
- Am Vorabend liegen alle Mediane gleichauf (6,5–7,0) und vor jedem Einzelmodell. MeteoSwiss ist
  am Vorabend gut (8,4), zwei Tage vorher aber schwach (14,5): Das feine Modell verliert schnell an
  Güte.
- GFS ist am Vorabend das schlechteste Modell, zwei Tage vorher aber das zweitbeste: Es hatte den
  25.10., 17.11. und 10.12. erkannt, die die europäischen Modelle verfehlt haben. Bei 6 nassen Tagen
  kann das Zufall sein. Ohne GFS werden die Mediane zwei Tage vorher deutlich schlechter (12–14 statt 10).
- Der Median aller 5 Modelle ist in beiden Fällen unter den besten. Bei 5 Modellen zählt der mittlere
  Wert; ein einzelnes Modell (auch GFS) kann ihn nicht allein bestimmen.
- **Ab wann ist ICON verlässlich?** (Stand 19.12., 102 Tage) Am **Vorabend** erreichen alle 6 nassen
  Tage mindestens 20 % („möglicherweise nass“), aber nur 2 davon 50 % (Vorabend: 25.10. 32 %,
  10.11. 35 %, 11.11. 35 %, 10.12. 23 %; 17.11. 88 %, 13.12. 87 %), bei 2 von 96 trockenen Tagen ≥ 20 %.
  **Zwei Tage vorher** sah ICON 4 der 6 nassen Tage unter 10 % (25.10. 9 %, 11.11. 4 %, 17.11. 0 %,
  10.12. 3 %). ICON taugt also erst ab dem Vorabend, und dort ist schon „möglicherweise nass“ ein
  ernstes Zeichen. Am Tag selbst gelten die Messwerte (alle 6 nassen Tage ≥ 50 %).
- Das Maximum erkennt alle nassen Tage, schlägt aber viel zu oft falsch an.
- Der 18.12. hätte auch keine Kombination erkannt: Alle Modelle lagen am Vorabend bei 0–4 %.
- Wenig Daten (6 nasse Tage): Ein Unterschied im Log-Loss von etwa 1–2 entspricht einem einzigen Tag.
  Deutlich ist nur der Abstand zwei Tage vorher (ICON 22 gegenüber etwa 10).

**Fallbeispiel 18.–20.12.2026** (Stand 18.12. nachmittags):

- 18.12.: Gespeichert waren zwei Tage vorher 0 % und am Vorabend 0,2 %. Gemessen: 14 Uhr 5,2 °C,
  93 %, Taupunkt 4,1 °C, Boden geschätzt 2,8 °C, Taupunkt − Boden +1,4 K, also 28 %
  („möglicherweise nass“). Die milde, feuchte Luft kam früher und feuchter als vorhergesagt.
  **Beobachtung:** 16:30 und 20:30 Uhr trocken und befahrbar. Höchstwert aus Messwerten 27 %
  (14 Uhr), Taupunkt höchstens 1,4 K über Boden. Die Vorhersagen (alle Modelle 0–4 %) lagen damit
  richtig; der Tag unterscheidet ICON und Median nicht.
- 19./20.12. mit den 5 Modellen (Tageshöchstwert 6–22 Uhr): ICON 7 % / 4 %, MeteoSwiss 24 % / 3 %,
  GFS 2 % / 28 %, Météo-France 70 % / 28 %, ECMWF 68 % / 40 %. Median: **Sa 24 %, So 28 %**, also
  beide „möglicherweise nass“, Sonntag am ehesten 14–15 Uhr. Der Server (nur ICON) zeigt 0 %.
  Bei den Modellen mit Risiko liegt der Taupunkt am Sonntag 1,3–1,4 K über dem Boden (94–100 %);
  1 K mehr Taupunkt hebt GFS und Météo-France auf 84 %. Mit den gemeldeten Tagen nachprüfen.

- **Umschwung am Abend des 18.12.:** Um 22 Uhr zeigte der Server für Sonntag plötzlich „sehr
  wahrscheinlich nass“ (Vormittag 80 %); um 18 Uhr gespeichert waren 50 % (altes Image, noch ohne
  Median). Nachgerechnet wie das Protokoll um 18 Uhr (Hallenwerte bis 18 Uhr, Modellläufe von 22 Uhr,
  ganzer Tag 6–22 Uhr, jedes Modell mit eigener Bodenschätzung):

  | Tag | ICON | ECMWF | GFS | Météo-France | MeteoSwiss | Median |
  |---|---|---|---|---|---|---|
  | Sa 19.12. | 11 % | 69 % (13–18 Uhr) | 2 % | 82 % (14–20 Uhr) | 41 % | **41 %** |
  | So 20.12. | 71 % (6–9 Uhr) | 7 % | 73 % (15–18 Uhr) | 58 % (11–14 Uhr) | 5 % | **58 %** |

  Die Modelle sind sich nicht nur über das Ob, sondern auch über die Uhrzeit uneins. Eine erste
  Schätzung („die anderen 4 Modelle etwa 0 %“) war falsch: Sie sah nur drei Uhrzeiten an und nahm für
  alle Modelle den Boden aus ICON. Sa und So sind gute Prüftage für Anzeige gegen Median.

- **Ergebnis Sa 19.12.: nass** (13 Uhr kleine Ecke im Südwesten, ab etwa 15:30 die südliche Hälfte).
  Aus Messwerten lag das Warnsystem richtig: 13 Uhr 37 %, ab 14 Uhr 68–72 %, Taupunkt bis 1,9 K über
  dem Boden bei 97 %. Danebengelegen hat die **Vorhersage**: ICON gespeichert Vorabend 23 %, zwei Tage
  vorher 0 %; am Morgen 38 %, um 10 Uhr 2–27 %. Der Median lag ebenfalls unter 50 % (Vorabend 41 %,
  10 Uhr 27 %). Nur **Météo-France** sagte durchgehend nass (70–82 %, 14–20 Uhr), also auch zur
  richtigen Uhrzeit. ECMWF stand am Abend des 18.12. bei 69 %, am Morgen des 19.12. bei 2–5 %. Die
  Hallenluft erwärmte sich schneller als vorhergesagt (15 Uhr gemessen 5,2 °C statt 3,7 °C im
  ICON-Lauf vom Morgen). Die Nacht davor war dagegen 3–4 K kälter als von ICON einen Tag vorher
  erwartet. Das Modell der Halle bleibt unverändert, der Fehler liegt in der Wettervorhersage.
- **Ergebnis So 20.12.: nass**, früher und verbreiteter als am Samstag (11 Uhr Waldseite 25 %,
  12:30 Uhr 75 %). Aus Messwerten 10 Uhr 64 %, 11 Uhr 81 %, 12–15 Uhr 85–87 % (Halle 98–99 %,
  Taupunkt bis 2,4 K über Boden). Gespeichert um 18 Uhr: ICON 28 %, Median 7 %, nur Météo-France
  86 %. Um 22 Uhr lagen ICON, ECMWF, GFS und Météo-France bei 62–77 % (Median 65 %), MeteoSwiss
  bei 1 %. ICON sah für Mittag nur 92 % Luftfeuchte und +2,0 K, gemessen wurden 99 % und +2,4 K.
  Zweimal hintereinander war die Halle feuchter als vorhergesagt, und Météo-France lag beide Male
  richtig. Ob die Luftfeuchte der Vorhersage bei Nebel und Niesel systematisch zu niedrig ist,
  an weiteren Tagen prüfen (zwei Tage reichen nicht).
- **Erste Beobachtung zum Abtrocknen (19./20.12.):** Die Südhälfte war am 19.12. bis mindestens
  17:30 nass, am 20.12. um 9 Uhr war die Bahn trocken. Dazwischen lag der Taupunkt in der Halle
  von etwa 21 bis 3 Uhr unter dem geschätzten Boden (bis −1,5 K um 1 Uhr, 93 %), danach bis 8 Uhr
  0,2–0,6 K darüber (97 %). Die Bahn ist also in höchstens 15 Stunden abgetrocknet, vermutlich
  in den rund 6 Stunden mit Taupunkt unter dem Boden. Das passt zur Nachwirkung im Modell
  (`WATER_STAYS`, Wahrscheinlichkeit halbiert sich in etwa 4 Stunden). Außerdem zeigt der Morgen:
  +0,6 K bei 97 % machen die Bahn noch nicht nass; nass wurde es erst ab etwa +1,7 K (10–11 Uhr).

**Aufwand für 5 Modelle im Server** (gemessen am 18.12.): Open-Meteo liefert alle 5 Modelle in
einer Anfrage (16 KB statt 6 KB, etwa 130 ms statt 80 ms, alle 30 Minuten). Open-Meteo zählt
15 Variablen als 1,5 Abrufe: etwa 72 statt 48 am Tag bei 10.000 frei. Die Modellrechnung dauert
11 ms je Modell, also etwa 55 ms je Seitenaufruf statt 11 ms. Kosten entstehen keine; der
Aufwand liegt in der Umsetzung (Abruf, Korrektur je Modell, Median je Stunde, Anzeige der
Spanne, Werte je Modell im Vorhersage-Protokoll, Tests).

**Umgesetzt ab 19.12.2026: nur mitloggen.** Der Server speichert jeden Abend zusätzlich die
Tageswahrscheinlichkeit (6–22 Uhr) jedes der 5 Modelle und ihren Median im Vorhersage-Protokoll
(Entscheidung des Nutzers am 18.12.). Gerechnet wie die Anzeige, mit derselben Korrektur an die Halle,
ohne Rundung (auch für übermorgen). Abgerufen wird einmal am Abend, nicht alle 30 Minuten. Angezeigt
wird weiter die normale Vorhersage. `vorhersagen.py` bewertet Anzeige und Median nebeneinander;
nach einigen nassen Tagen entscheiden, ob der Median die Anzeige ersetzt.

## Vorhersagen festhalten und prüfen (ab 11.12.2026)

Ob das Warnsystem taugt, zeigt sich an Vorhersagen, die vorher gemacht wurden. Die Prüfung im
Nachhinein an Messwerten reicht dafür nicht. Der Server speichert deshalb jeden Abend ab 18 Uhr die
Vorhersage für morgen und übermorgen. Für übermorgen ist das die Tagesspitze der groben Werte je
Tageszeit. Seit dem 14.12.2026 speichert der Server zusätzlich den Stundenverlauf 6–22 Uhr und die
erste Stunde ab 50 % („ab … Uhr“ in der Spalte `details`), damit sich auch die Uhrzeit prüfen lässt
(Anlass: 13.12., siehe oben).

```bash
.venv/bin/python Analyse/vorhersagen.py            # vom Server übernehmen und auswerten
.venv/bin/python Analyse/vorhersagen.py --jetzt    # aktuelle Vorhersage sofort festhalten
```

- Die Vorhersagen liegen in [`daten/vorhersagen.csv`](daten/vorhersagen.csv). Spalte `quelle`:
  `server` (vom Abend gespeichert) oder `manuell` (mit `--jetzt` festgehalten). Ab 19.12.2026 zusätzlich
  `median` (Median der 5 Wettermodelle) und `modelle` (Wert je Modell in %); die Auswertung zeigt
  den Median neben der Anzeige und vermerkt Tage, an denen nur einer von beiden getroffen hat.
- Bewertung: ab 50 % gilt die Vorhersage als „nass“. Nicht gemeldete Tage gelten nach Ablauf als
  trocken, „unbekannt“ wird nicht bewertet. Dazu kommt der Brier-Score (mittlere quadratische
  Abweichung, 0 = perfekt).
- Erste Vorhersagen (11.12., 23:59 Uhr, von Hand festgehalten):

| Für | Vorlauf | Vorhersage |
|---|---|---|
| Sa, 12.12. | 1 Tag | 0 %, „voraussichtlich trocken“ |
| So, 13.12. | 2 Tage | 90 %, „sehr wahrscheinlich nass“: vormittags und mittags 0 %, nachmittags 80 %, abends 90 % |

- Ergebnis (Stand 14.12.): 12.12. trocken (keine Meldung) bei 0 % getroffen, 13.12. nass ab etwa
  19 Uhr bei 88 % (Vorabend) und 90 % (zwei Tage vorher) getroffen. Vorabend 2 von 2, zwei Tage
  vorher 1 von 1; das ist noch zu wenig für eine Aussage über die Treffsicherheit.

## Neue Beobachtungen melden und das Modell nachführen

1. Den Tag in [`beobachtungen.csv`](beobachtungen.csv) eintragen.
   - Spalte `zustand`: `nass`, `trocken` oder `unbekannt`.
   - Spalte `notiz`: möglichst mit Uhrzeit und wo die Bahn nass war.
   - Nicht eingetragene Tage gelten als trocken.
2. `.venv/bin/python Analyse/kalibrierung.py` ausführen.
   - Die Hallenwerte nach dem 11.12.2026 holt das Skript vom Server-Tracker.
   - Es zeigt die Wahrscheinlichkeit jedes auffälligen Tags mit den aktuellen Parametern und
     mit den besten aus einer Rastersuche.
3. Wenn nötig, die Parameter in `app/warn.py` anpassen (`EXCESS_MID`, `EXCESS_SLOPE`, `RH_MID`,
   `RH_SLOPE`, `P_MAX`) und `MODEL_STAND` aktualisieren.
4. Tests laufen lassen, committen, das Image neu bauen und ausrollen.
5. `.venv/bin/python Analyse/vorhersagen.py` zeigt, ob die gespeicherten Vorhersagen für die
   gemeldeten Tage gestimmt haben.

## Winter 2025: Tage aus dem Vereinschat (Stand 13.12.2026)

Für 2025 gibt es keinen Hallensensor. [`winter2025.py`](winter2025.py) schätzt die Hallenluft aus
den Stundenwerten der DWD-Station Konstanz (2712) und rechnet damit das Modell (6–22 Uhr).

- **Schätzung:** Die Hallenluft folgt der Außenluft mit etwa 1 Stunde Verzögerung, gut 0,5 K
  wärmer, der Taupunkt knapp 1 K höher (gelernt an Sep–Dez 2026, Fehler je etwa 1,2 K).
- **Prüfung an 2026:** Mit der Schätzung statt der Halle liegen alle 5 nassen Tage ab 20 %, 4 davon
  ab 50 % (17.11. nur 41 %). Von 91 trockenen Tagen liegen 3 ab 50 % (14.10. mit 87 %, 16.11.,
  09.12.). Die Schätzung findet nasse Tage also, ist aber unschärfer als die Halle.
- **Nov/Dez 2025, Kandidaten:** um 90 % am 01.11., 09.11. und 24.11.; 50–70 % am 02.11., 30.11.,
  07.12., 11.12., 17.12., 19.12. und 20.12. Übrige Tage meist unter 20 %.

Aus dem Vereinschat gemeldet (in `beobachtungen.csv`; zählen nicht in der Kalibrierung, weil
Hallenwerte fehlen):

| Tag | Meldung | Schätzung aus DWD | passt? |
|---|---|---|---|
| So, 07.12.2025 | feucht, abends schlimmer als morgens | 68 %; nachts bis 81 %, morgens 25–34 %, mittags unter 10 %, 17–21 Uhr 60–68 % | ja, auch der Verlauf |
| Mo, 08.12.2025 | feucht, ohne Uhrzeit | 24 % (6 Uhr), danach kaum | eher nein |

- **07.12.2025:** Nach kalten Tagen kam milde, feuchte Luft (7–10 °C, 81–96 %). Der Taupunkt lag
  von 6 bis 22 Uhr 1,2–2,0 K über dem geschätzten Boden (5–6,5 °C). Ab 16 Uhr regnete es (DWD 5,5 mm
  bis 22 Uhr), die Luftfeuchte stieg wieder über 90 %, die Wahrscheinlichkeit auch.
- **08.12.2025:** Es wurde noch wärmer (11–13 °C). Der Taupunkt lag morgens 1,2–2,1 K über dem
  Boden, aber bei nur 84–88 % Luftfeuchte. Dort setzt das Modell die Wahrscheinlichkeit niedrig an,
  so wie am trockenen 14.10.2026 (2,8 K über dem Boden, 86 %). Mögliche Gründe: Wasser vom Vorabend,
  das über Nacht nicht abtrocknete (das Modell lässt Wasser nur 2 Stunden nachwirken), oder die Luft
  in der Halle war feuchter als geschätzt (Fehler des Taupunkts etwa 1 K). Die Parameter bleiben,
  ein geschätzter Tag reicht für eine Änderung nicht. Wenn sich solche Folgetage häufen, die
  Nachwirkung (`WATER_STAYS`) verlängern.
- **Gesichert sind für 2025 nur der 07.12. und der 08.12.** Alles Weitere ist Erinnerung.
- **Randnotiz (Erinnerung, ohne Daten, nicht in `beobachtungen.csv`):** Im Winter 2025/26 war der
  07.12. wohl das erste Mal, dass die Bahn nass war, danach wieder irgendwann Anfang Januar. Die
  Schätzung zeigt im Januar 2026 Kandidaten am 08.01. (85 %), 09.01. (77 %) und 12.–15.01. (44–80 %),
  das passt zu „Anfang Januar“. Stimmt die Erinnerung, dann waren der 01.11., 09.11. und 24.11.2025
  (je um 90 %) trocken oder es fiel niemandem auf. Die Schätzung aus DWD-Daten läge dann an
  solchen Tagen zu hoch, wie 2026 am 14.10. (87 % geschätzt, 53 % mit der Halle, trocken).

## Nächste Schritte

Gegenmaßnahmen von kostenlos bis teuer: [massnahmenkatalog.md](massnahmenkatalog.md).

- **Weiter melden:** nasse Tage mit Uhrzeit und Stelle (Waldseite oder ganze Bahn). Auch
  trockene Tage helfen, an denen `/warnsystem` „möglicherweise nass“ oder mehr angezeigt hat.
  Und wann die Bahn nach einem nassen Tag wieder befahrbar war.
- **Wind ins Modell?** Die Auswertung „Wind“ (oben) legt nahe, dass kräftiger West-/Südwestwind
  das Risiko erhöht. Mit mehr Tagen prüfen; WS90-Windgeschwindigkeit ist ab 23.11. vorhanden.
  Dazu klären, wie die WS90 montiert und nach Norden ausgerichtet ist.
- **Bodentemperatur messen:** einen Fühler direkt auf oder knapp unter der Betonoberfläche,
  dann ist keine Schätzung mehr nötig. Das ist der wichtigste fehlende Messwert. Geräte, Links
  und Anschluss: [einkaufsliste-bodensensor.md](einkaufsliste-bodensensor.md).
