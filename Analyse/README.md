# Analyse: Halle der Rollsportanlage

## Standort

Rollsportanlage, Salesianerweg 12, Konstanz.

## Halle

- **Lauffläche:** Betonfläche, 20 × 40 m.
- **Dach:** Die Halle ist überdacht und damit von oben vor Nässe geschützt.
- **Höhe:** außen 4 m, zur Mitte des Dachs ansteigend auf 6 m.
- **Seitenwände:**
  - Eine Seite ist zu etwa einem Drittel offen. Die Öffnung ist mit massiven Vorhängen geschützt.
  - Eine andere Seite ist auf ca. 25–30 m Breite komplett offen. Das ist die Waldseite.
  - Die Halle ist also nicht geschlossen: Außenluft, Wind und Luftfeuchte kommen direkt hinein.

## Umgebung

- **Wald:** an der offenen Seite der Halle.
- **Bach:** führt seitlich an der Halle entlang.
- **Boden:** Das Gelände war früher Sumpfgebiet. Der Boden ist deshalb grundsätzlich etwas feuchter.

## Messdaten

| Gerät | Ort | Daten |
|---|---|---|
| **HT1** (BLU H&T ZB) | in der Halle, am Musikpult | Temperatur, Luftfeuchte |
| **WS90** (Wetterstation) | am Clubheim | Temperatur, Luftfeuchte, Taupunkt, Luftdruck, Wind (Geschwindigkeit, Böen, Richtung), Niederschlag, Helligkeit, UV |

- **HT1 ab 04.09.2026:** Stundenwerte aus der Shelly Cloud, siehe [`history/ht1/`](../history/ht1/).
- **Beide Geräte ab 23.11.2026:** Minutenwerte des Trackers, abrufbar über die Export-API.
- **Lücken:** Die lokale Aufzeichnung hat bisher Lücken nachts und an Wochenenden.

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
