#!/usr/bin/env python3
"""Erzeugt den PDF-Bericht „Warum die Bahn schwitzt“ für den Vorstand.

Braucht matplotlib und reportlab (pip install matplotlib reportlab).

    python3 Analyse/bericht_vorstand.py

Eingaben:
  history/ht1/ht1-stundenwerte-*.csv               HT1-Stundenwerte (Shelly Cloud)
  Analyse/daten/dwd-konstanz-2712-niederschlag-stunde.csv   Regen, DWD-Station Konstanz
  Analyse/beobachtungen.csv                        beobachtete nasse/trockene Tage
Ausgabe:
  Analyse/Bericht-Bahn-schwitzt.pdf (+ Grafiken in Analyse/bilder/)
"""
from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT_PDF = HERE / "Bericht-Bahn-schwitzt.pdf"
IMG = HERE / "bilder"
STAND = "11.12.2026"

FLOOR_HOURS = 48  # Bodentemperatur = Mittel der Lufttemperatur der letzten 48 h

# Farben (Referenzpalette des dataviz-Skills, Rollen statt Rohwerte)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID, MUTED = "#191919", "#666666", "#e6e6e6", "#c8c8c8"
WET, DRY = BLUE, ORANGE

FONT_DIR = Path("/usr/share/fonts/truetype/liberation")
for f in ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"):
    font_manager.fontManager.addfont(str(FONT_DIR / f))
plt.rcParams.update({
    "font.family": "Liberation Sans", "font.size": 9, "axes.edgecolor": MUTED,
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.dpi": 220,
})
pdfmetrics.registerFont(TTFont("Sans", str(FONT_DIR / "LiberationSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("Sans-Bold", str(FONT_DIR / "LiberationSans-Bold.ttf")))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")


# ---------------------------------------------------------------- Daten

def dewpoint(t: float, rh: float) -> float:
    a, b = 17.62, 243.12
    g = math.log(rh / 100) + a * t / (b + t)
    return b * g / (a - g)


def load_hall() -> list[dict]:
    """HT1-Stunden (Ortszeit) mit Taupunkt und geschätzter Bodentemperatur."""
    seen, hours = set(), []
    for path in sorted((ROOT / "history" / "ht1").glob("ht1-stundenwerte-*.csv")):
        for r in csv.DictReader(path.open(encoding="utf-8")):
            if r["stunde_utc"] in seen:
                continue
            seen.add(r["stunde_utc"])
            t = (float(r["temperatur_min_c"]) + float(r["temperatur_max_c"])) / 2
            rh = float(r["luftfeuchte_pct"])
            hours.append({"ts": datetime.strptime(r["stunde_ortszeit"], "%Y-%m-%d %H:%M"),
                          "t": t, "rh": rh, "td": dewpoint(t, rh)})
    hours.sort(key=lambda h: h["ts"])
    for i, h in enumerate(hours):
        prev = hours[max(0, i - FLOOR_HOURS):i] or hours[:1]
        h["floor"] = sum(p["t"] for p in prev) / len(prev)
        h["excess"] = h["td"] - h["floor"]
    return hours


def load_rain() -> dict[datetime, float]:
    rain = {}
    for r in csv.DictReader((HERE / "daten" / "dwd-konstanz-2712-niederschlag-stunde.csv").open(encoding="utf-8")):
        if r["niederschlag_mm"] != "":
            rain[datetime.strptime(r["mess_datum_ortszeit"], "%Y-%m-%d %H:%M")] = float(r["niederschlag_mm"])
    return rain


def load_observed() -> dict[str, str]:
    return {r["datum"]: r["zustand"] for r in csv.DictReader((HERE / "beobachtungen.csv").open(encoding="utf-8"))}


def day_stats(hours: list[dict], rain: dict) -> dict[str, dict]:
    days: dict[str, dict] = {}
    for h in hours:
        if h["ts"] < hours[0]["ts"] + timedelta(hours=FLOOR_HOURS):
            continue
        d = days.setdefault(h["ts"].strftime("%Y-%m-%d"), {"max": -99.0, "h15": None, "n15": 0})
        if 6 <= h["ts"].hour <= 20:
            d["max"] = max(d["max"], h["excess"])
        if h["ts"].hour <= 20 and h["excess"] >= 1.5:
            d["n15"] += 1
        if h["ts"].hour == 15:
            d["h15"] = h
    for key, d in days.items():
        start = datetime.fromisoformat(key) + timedelta(hours=8)
        d["rain48"] = sum(rain.get(start - timedelta(hours=k), 0.0) for k in range(1, 49))
    return {k: v for k, v in days.items() if v["max"] > -99}


DE_WEEKDAY = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def de_date(key: str, weekday: bool = True) -> str:
    d = datetime.fromisoformat(key)
    return (f"{DE_WEEKDAY[d.weekday()]}, " if weekday else "") + f"{d.day:02d}.{d.month:02d}."


def fmt(x: float, digits: int = 1, sign: bool = False) -> str:
    s = f"{x:+.{digits}f}" if sign else f"{x:.{digits}f}"
    return s.replace("-", "−").replace(".", ",")


# ---------------------------------------------------------------- Grafiken

def chart_event(hours: list[dict], path: Path) -> None:
    """Der 10.12.: Lufttemperatur, Taupunkt, geschätzter Boden, Kondensationszone."""
    a, b = datetime(2026, 12, 9, 6), datetime(2026, 12, 11, 10)
    sel = [h for h in hours if a <= h["ts"] <= b]
    ts = [h["ts"] for h in sel]
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    ax.fill_between(ts, [h["floor"] for h in sel], [h["td"] for h in sel],
                    where=[h["td"] > h["floor"] for h in sel], interpolate=True,
                    color=BLUE, alpha=0.16, linewidth=0, label="Kondensationszone")
    ax.plot(ts, [h["t"] for h in sel], color=ORANGE, lw=2, label="Lufttemperatur Halle")
    ax.plot(ts, [h["td"] for h in sel], color=BLUE, lw=2, label="Taupunkt Halle")
    ax.plot(ts, [h["floor"] for h in sel], color=TEXT2, lw=2, ls=(0, (4, 3)),
            label="Boden (geschätzt)")
    train = datetime(2026, 12, 10, 15)
    ax.axvline(train, color=TEXT, lw=1)
    ax.annotate("15 Uhr: Training –\nBahn nass", xy=(train, 8.6), xytext=(6, 0),
                textcoords="offset points", fontsize=8.5, color=TEXT, va="top", fontweight="bold")
    peak = max((h for h in sel if h["ts"].date() == train.date()), key=lambda h: h["excess"])
    ax.annotate(f"bis {fmt(peak['excess'])} K: Taupunkt\nüber dem Boden",
                xy=(datetime(2026, 12, 10, 8), 2.9), ha="center", va="center", fontsize=8, color=BLUE,
                fontweight="bold")
    ax.set_ylabel("°C")
    ax.set_ylim(-2, 9)
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m.\n%H Uhr"))
    ax.legend(loc="upper left", ncol=2, fontsize=8, handlelength=2.2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_overview(days: dict, observed: dict, path: Path) -> None:
    """Kondensationspotenzial je Tag, beobachtete Tage hervorgehoben."""
    keys = sorted(days)
    x = [datetime.fromisoformat(k) for k in keys]
    y = [max(0.0, days[k]["max"]) for k in keys]
    col = [WET if observed.get(k) == "nass" else DRY if observed.get(k) == "trocken" else MUTED for k in keys]
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    ax.bar(x, y, width=0.8, color=col, linewidth=0)
    unknown = [(xi, yi) for k, xi, yi in zip(keys, x, y) if observed.get(k) == "unbekannt"]
    if unknown:
        ax.bar([u[0] for u in unknown], [u[1] for u in unknown], width=0.8, color="white", edgecolor=TEXT2,
               hatch="////", linewidth=0.8)
    nudge = {"2026-11-16": -5, "2026-11-17": 5}
    for k, xi, yi in zip(keys, x, y):
        if k in observed or yi >= 2:
            label = de_date(k, weekday=False) + ("" if k in observed else " ?")
            ax.annotate(label, (xi, yi), xytext=(nudge.get(k, 0), 3), textcoords="offset points",
                        ha="center", fontsize=7, color=TEXT if k in observed else TEXT2, rotation=90,
                        va="bottom")
    ax.set_ylabel("Taupunkt über Boden (K)")
    ax.set_ylim(0, 5.2)
    ax.grid(axis="x", visible=False)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    months = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: months[mdates.num2date(v).month - 1]))
    ax.xaxis.set_minor_locator(mdates.WeekdayLocator(byweekday=0))
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=WET, label="beobachtet: nass"), Patch(color=DRY, label="beobachtet: trocken"),
                       Patch(facecolor="white", edgecolor=TEXT2, hatch="////", label="unklar"),
                       Patch(color=MUTED, label="übrige Tage (in der Regel trocken)")], loc="upper left", ncol=4, fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_scatter(days: dict, observed: dict, path: Path) -> None:
    """Überschuss gegen Luftfeuchte um 15 Uhr."""
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.axvspan(88.5, 100, color=BLUE, alpha=0.06, lw=0)
    ax.axhspan(-6, 0, color=TEXT2, alpha=0.05, lw=0)
    ax.axhline(0, color=MUTED, lw=1)
    ax.axvline(88.5, color=BLUE, lw=1, ls=(0, (4, 3)))
    other = [d["h15"] for k, d in days.items() if k not in observed and d["h15"]]
    ax.scatter([h["rh"] for h in other], [h["excess"] for h in other], s=14, color=MUTED, lw=0,
               label="übrige Tage (in der Regel trocken)")
    for state, color, label in (("unbekannt", "white", "unklar"), ("trocken", DRY, "beobachtet: trocken"),
                                ("nass", WET, "beobachtet: nass")):
        pts = [(k, days[k]["h15"]) for k, s in observed.items() if s == state and k in days and days[k]["h15"]]
        ax.scatter([h["rh"] for _, h in pts], [h["excess"] for _, h in pts], s=70, color=color,
                   edgecolor=TEXT2 if state == "unbekannt" else "white", lw=1.5, label=label, zorder=3)
        offsets = {"2026-10-14": (-30, 6), "2026-11-16": (-8, -14), "2026-11-17": (6, 6), "2026-11-30": (6, -12)}
        for k, h in pts:
            ax.annotate(de_date(k, weekday=False), (h["rh"], h["excess"]), xytext=offsets.get(k, (6, 4)),
                        textcoords="offset points", fontsize=8, color=TEXT)
    ax.text(88.9, 4.55, "ab ca. 89 % Luftfeuchte:\nhohes Risiko", fontsize=7.5, color=BLUE, va="top")
    ax.text(70.5, -5.5, "unter der Nulllinie: Boden wärmer als Taupunkt, kein Kondenswasser",
            fontsize=7.5, color=TEXT2)
    ax.set_xlim(70, 100)
    ax.set_ylim(-6, 4.8)
    ax.set_xlabel("Luftfeuchte in der Halle um 15 Uhr (%)")
    ax.set_ylabel("Taupunkt über Boden um 15 Uhr (K)")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_schema(path: Path) -> None:
    """Schnitt durch die Halle: was beim Schwitzen passiert."""
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.set_xlim(0, 100)
    ax.set_ylim(-14, 54)
    ax.axis("off")
    # Untergrund und Bach
    ax.add_patch(Rectangle((0, -14), 100, 12, color="#e9e0d2", lw=0))
    ax.text(50, -11.5, "feuchter Untergrund (ehemaliges Sumpfgebiet, Bach daneben)", ha="center",
            fontsize=8, color="#6b5a3e")
    # Betonplatte
    ax.add_patch(Rectangle((18, -2), 70, 4, color="#b9bcc0", lw=0))
    ax.text(53, -0.9, "Betonplatte 20 × 40 m – schwer, kühlt langsam ab und erwärmt sich langsam",
            ha="center", fontsize=7.5, color=TEXT)
    # Halle: Dach 4 m außen, 7,70 m Mitte (gemessen 12.12.2026)
    ax.add_patch(Polygon([(18, 2), (18, 26), (53, 48), (88, 26), (88, 2)], closed=False, fill=False,
                         edgecolor=TEXT2, lw=1.6))
    ax.plot([18, 18], [2, 26], color="white", lw=2.4)  # offene Waldseite
    ax.plot([18, 18], [2, 26], color=TEXT2, lw=1, ls=(0, (2, 3)))
    ax.plot([18, 53, 88], [26, 48, 26], color=TEXT2, lw=2.2)
    ax.text(53, 50, "Dach (außen 4 m, Mitte 7,70 m)", ha="center", fontsize=7.5, color=TEXT2)
    # Wald
    for x0 in (2, 8.5, 13):
        ax.add_patch(Polygon([(x0, 2), (x0 + 3.2, 16), (x0 + 6.4, 2)], color="#7fae8a", lw=0))
    ax.text(8, 18, "Wald", ha="center", fontsize=8, color="#3d6b48")
    # warme feuchte Luft
    for y in (8, 14, 20):
        ax.add_patch(FancyArrowPatch((4, y + 1), (34, y), arrowstyle="-|>", mutation_scale=10,
                                     color=ORANGE, lw=1.6, connectionstyle="arc3,rad=-0.08"))
    ax.text(36, 21, "1  warme, feuchte Luft kommt\n    durch die offene Seite", fontsize=8, color=ORANGE,
            va="center", fontweight="bold")
    # Kondenstropfen
    for x0 in range(24, 86, 5):
        ax.plot(x0, 3.3, marker="o", ms=3.2, color=BLUE, mec="white", mew=0.5)
    ax.text(40, 10, "2  der Boden ist kälter als der Taupunkt der Luft:\n    Wasser schlägt sich nieder", fontsize=8,
            color=BLUE, va="center", fontweight="bold")
    # Feuchte von unten
    for x0 in (30, 50, 70):
        ax.add_patch(FancyArrowPatch((x0, -8), (x0, -2.4), arrowstyle="-|>", mutation_scale=8,
                                     color="#8c7650", lw=1.2))
    ax.text(91, -6, "3  nach Regen\n    zusätzlich Feuchte\n    von unten?", fontsize=7.5, color="#6b5a3e",
            va="center")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------- PDF

def build_pdf(days: dict, observed: dict) -> None:
    base = ParagraphStyle("base", fontName="Sans", fontSize=10, leading=14, textColor=colors.HexColor(TEXT),
                          alignment=TA_LEFT, spaceAfter=5)
    small = ParagraphStyle("small", parent=base, fontSize=8, leading=10.5, textColor=colors.HexColor(TEXT2))
    h1 = ParagraphStyle("h1", parent=base, fontName="Sans-Bold", fontSize=20, leading=24, spaceAfter=3)
    sub = ParagraphStyle("sub", parent=base, fontSize=11, textColor=colors.HexColor(TEXT2), spaceAfter=10)
    h2 = ParagraphStyle("h2", parent=base, fontName="Sans-Bold", fontSize=13.5, leading=17, spaceBefore=8,
                        spaceAfter=5)
    cap = ParagraphStyle("cap", parent=small, spaceBefore=2, spaceAfter=8)
    bullet = ParagraphStyle("bullet", parent=base, leftIndent=12, bulletIndent=2, spaceAfter=3)

    def img(name: str, width_mm: float = 170) -> Image:
        im = Image(str(IMG / name))
        ratio = im.imageHeight / im.imageWidth
        im.drawWidth, im.drawHeight = width_mm * mm, width_mm * mm * ratio
        return im

    def bullets(items: list[str]) -> list[Paragraph]:
        return [Paragraph(t, bullet, bulletText="•") for t in items]

    def box(content: list, bg: str = "#f2f6fc") -> Table:
        t = Table([[content]], colWidths=[170 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                               ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                               ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        return t

    obs = sorted(observed)
    n_wet = sum(1 for s in observed.values() if s == "nass")
    s = []
    # Seite 1
    s += [Paragraph("Warum die Bahn „schwitzt“", h1),
          Paragraph(f"Auswertung der Sensordaten · Rollsportanlage, Salesianerweg 12, Konstanz · Stand {STAND}", sub)]
    s.append(box([Paragraph("<b>Das Wichtigste in Kürze</b>", base)] + bullets([
        "Die nasse Bahn ist sehr wahrscheinlich <b>Kondenswasser</b>: Warme, feuchte Luft kommt durch die offene "
        "Waldseite und trifft auf die noch kalte Betonplatte. Ist der Boden kälter als der <b>Taupunkt</b> der "
        "Luft, schlägt sich Wasser nieder – wie an einer kalten Flasche aus dem Kühlschrank.",
        "Das passiert typischerweise bei einem <b>Wetterumschwung von kalt zu mild und feucht</b>.",
        f"An allen {n_wet} nassen Tagen lag der Taupunkt der Hallenluft deutlich über der geschätzten "
        "Bodentemperatur, bei hoher Luftfeuchte. Von den rund 90 übrigen, trockenen Tagen sah das nur an "
        "drei Tagen ähnlich aus.",
        "Der <b>10.12.2026</b> wurde allein aus den Daten als „wahrscheinlich nass“ eingestuft – und war es auch. "
        "Eine Vorwarnung ist also grundsätzlich möglich.",
    ])))
    s += [Spacer(1, 8), Paragraph("Beispiel 10. Dezember 2026", h2), img("01-ereignis-10-12.png"),
          Paragraph("Messwerte des Sensors in der Halle (am Musikpult), Stundenwerte. Die Bodentemperatur wird nicht "
                    "gemessen, sondern geschätzt (Mittel der Lufttemperatur der letzten 48 Stunden). In der blauen "
                    "Fläche liegt der Taupunkt über dem Boden – dort bildet sich Kondenswasser. Nach einer Woche "
                    "mit 2–5 °C war die Platte kalt; dann stieg die Luft auf 7 °C bei 94–96 % Luftfeuchte.", cap),
          PageBreak()]
    # Seite 2
    s += [Paragraph("Was passiert in der Halle?", h2), img("02-schema.png"), Paragraph(
        "Vereinfachter Schnitt, nicht maßstäblich.", cap)]
    s += bullets([
        "<b>Die Halle ist offen.</b> Durch die offene Waldseite (25–30 m) und die Vorhangseite hat die Hallenluft "
        "praktisch das Außenklima, inklusive der hohen Feuchte von Wald und Bach.",
        "<b>Es beginnt an der Waldseite.</b> Am 25.10. war die Bahn um 10 Uhr nur auf 1–2 m an der Waldseite nass, "
        "gegen 14 Uhr dann komplett. Die Hallenwerte zeigen genau das: Um 10 Uhr lag der Taupunkt in der "
        "Hallenmitte noch knapp unter dem Boden, ab 12 Uhr darüber, um 14 Uhr deutlich. Die feuchte Außenluft "
        "trifft zuerst auf den Rand und verteilt sich dann in der Halle.",
        "<b>Die Betonplatte ist träge.</b> 20 × 40 m Beton brauchen Tage, um sich an eine neue Lufttemperatur "
        "anzupassen. Nach kalten Tagen bleibt sie kalt, auch wenn die Luft schon mild ist.",
        "<b>Taupunkt:</b> Die Temperatur, ab der Luft Wasser abgeben muss. Je feuchter die Luft, desto näher "
        "liegt er an der Lufttemperatur. Ist der Boden kälter als der Taupunkt, wird er nass.",
        "<b>Feuchte von unten:</b> Vor drei der fünf nassen Tage hatte es kräftig geregnet. Der ehemalige "
        "Sumpfboden könnte die Platte dann zusätzlich feucht und kühl halten. Das ist eine Vermutung; am "
        "10.12. war es auch ohne viel Regen nass.",
    ])
    s += [Paragraph("Woher die Daten stammen", h2)]
    s += bullets([
        "<b>Halle:</b> Temperatur- und Feuchtesensor am Musikpult (Shelly BLU H&amp;T), Stundenwerte seit "
        "04.09.2026 aus der Shelly Cloud, seit 23.11.2026 zusätzlich minütlich vom eigenen Tracker.",
        "<b>Außen:</b> Wetterstation am Clubheim (Shelly WS90) seit 23.11.2026; Regen zusätzlich von der "
        "DWD-Station Konstanz (Quelle: Deutscher Wetterdienst).",
        f"<b>Beobachtungen:</b> {n_wet} Tage, an denen die Bahn sicher nass war. An allen übrigen Tagen war "
        "sie in der Regel trocken; an drei auffälligen Tagen konnte nachweislich bis mindestens 20 Uhr "
        "trainiert werden.",
    ])
    s.append(PageBreak())
    # Seite 3
    s += [Paragraph("Was die Daten zeigen", h2), img("03-uebersicht.png"), Paragraph(
        "Höchster Abstand zwischen Taupunkt und geschätzter Bodentemperatur je Tag (6–20 Uhr). Null heißt: Der "
        "Boden war den ganzen Tag wärmer als der Taupunkt, Kondenswasser war nicht möglich. An den meisten Tagen "
        "ist das so. Die nassen Tage gehören alle zu den Spitzen – aber nicht jede Spitze war nass.", cap)]
    s += [img("04-feuchte.png"), Paragraph(
        "Jeder Punkt ist ein Tag, gemessen um 15 Uhr. Nasse Tage liegen oben rechts: Taupunkt über dem Boden "
        "<b>und</b> hohe Luftfeuchte. Die trockenen Tage 14.10. und 16.11. hatten zwar Kondensationspotenzial, aber "
        "nur 86–88 % Luftfeuchte – dann verdunstet das Wasser offenbar schnell genug wieder. Der 30.11. liegt "
        "im Bereich der nassen Tage; ob die Bahn nass war, ist unklar, weil kaum trainiert wurde. Die Grenze ist "
        "ohnehin nicht scharf. Das "
        "Frühwarnsystem gibt deshalb eine Wahrscheinlichkeit an und kein Ja/Nein.", cap)]
    s.append(PageBreak())
    # Seite 4: Tabelle, Grenzen, Empfehlungen
    rows = [["Tag", "Beobachtung", "Taupunkt über Boden\n(max. 6–20 Uhr)", "Luftfeuchte\n15 Uhr",
             "Regen 48 h davor\n(DWD)"]]
    for k in obs:
        d = days.get(k)
        if not d:
            continue
        rows.append([de_date(k) + k[:4], observed[k], f"{fmt(d['max'], sign=True)} K",
                     f"{d['h15']['rh']:.0f} %" if d["h15"] else "–", f"{fmt(d['rain48'])} mm"])
    t = Table(rows, colWidths=[30 * mm, 26 * mm, 42 * mm, 30 * mm, 36 * mm])
    style = [("FONT", (0, 0), (-1, -1), "Sans", 9), ("FONT", (0, 0), (-1, 0), "Sans-Bold", 8.5),
             ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(TEXT2)),
             ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor(MUTED)),
             ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor(GRID)),
             ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    for i, r in enumerate(rows[1:], 1):
        style.append(("TEXTCOLOR", (1, i), (1, i), colors.HexColor(
            WET if r[1] == "nass" else TEXT2 if r[1] == "unbekannt" else "#b4531f")))
        style.append(("FONT", (1, i), (1, i), "Sans-Bold", 9))
    t.setStyle(TableStyle(style))
    s += [Paragraph("Die beobachteten Tage im Überblick", h2), t, Spacer(1, 4), Paragraph(
        "Taupunkt und Bodentemperatur aus den Hallenwerten berechnet; Bodentemperatur geschätzt.", cap)]
    s += [Paragraph("Wie sicher ist das?", h2)]
    s += bullets([
        "Der Zusammenhang mit Kondenswasser ist physikalisch gut begründet und passt zu allen nassen Tagen.",
        f"Die Datenbasis ist aber noch klein: {n_wet} nasse Tage. Zwei trockene Tage (14.10., 16.11.) "
        "sahen in den Messwerten ähnlich aus wie nasse, dazu der unklare 30.11. Eine sichere Ja/Nein-Vorhersage ist deshalb noch nicht "
        "möglich, wohl aber eine Wahrscheinlichkeit, die mit jeder Meldung genauer wird.",
        "Die Temperatur des Betons wird nicht gemessen, sondern geschätzt. Das ist die größte Unsicherheit.",
        "Ob Feuchte von unten (nach starkem Regen) mitspielt, lässt sich mit den vorhandenen Daten nicht sicher "
        "trennen.",
    ])
    s.append(KeepTogether([Paragraph("Empfehlungen", h2)] + bullets([
        "<b>Bodentemperatur messen:</b> ein Temperaturfühler direkt auf oder knapp unter der Betonoberfläche "
        "(geringe Kosten), am besten an der Waldseite, wo die Bahn zuerst nass wird. Damit wird aus der "
        "Schätzung eine Messung – der wichtigste nächste Schritt.",
        "<b>Beobachtungen weiter festhalten:</b> an jedem Trainingstag kurz notieren, ob die Bahn nass oder "
        "trocken war (mit Uhrzeit). Jeder Tag macht die Aussage sicherer.",
        "<b>Vorwarnung nutzen:</b> Ein Frühwarnsystem ist technisch vorbereitet: eine Webseite mit der "
        "Wahrscheinlichkeit für jetzt und für morgen (aus Sensoren und Wettervorhersage). Später auch auf der "
        "Homepage oder als Nachricht an die Trainer möglich. "
        "Die Wetterstation am Clubheim reagierte am 10.12. etwa zwei Stunden früher als der Hallensensor und "
        "eignet sich damit als Frühwarnung.",
        "<b>Gegenmaßnahmen prüfen:</b> Was gegen Kondenswasser hilft (z. B. die offene Seite bei Warnlage "
        "schließen, Luftbewegung über der Fläche, Wärmedämmung oder Beschichtung des Bodens), sollte erst nach "
        "der Bodenmessung und mit fachlicher Beratung bewertet werden.",
    ])))
    s += [Spacer(1, 10), Paragraph(
        "Datenquellen: Shelly BLU H&amp;T (Halle), Shelly WS90 (Clubheim), Deutscher Wetterdienst – Station "
        "Konstanz (2712), stündlicher Niederschlag. Taupunkt nach der Magnus-Formel. "
        "Auswertung und Daten: Ordner „Analyse“ im Repository shelly-tracker.", small)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Sans", 8)
        canvas.setFillColor(colors.HexColor(TEXT2))
        canvas.drawString(20 * mm, 12 * mm, f"Rollsportanlage Konstanz · Bahn-Feuchte · Stand {STAND}")
        canvas.drawRightString(190 * mm, 12 * mm, f"Seite {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm, title="Warum die Bahn schwitzt",
                            subject="Auswertung der Sensordaten zur nassen Rollsportbahn")
    doc.build(s, onFirstPage=footer, onLaterPages=footer)


def main() -> None:
    IMG.mkdir(exist_ok=True)
    hours, rain, observed = load_hall(), load_rain(), load_observed()
    days = day_stats(hours, rain)
    chart_event(hours, IMG / "01-ereignis-10-12.png")
    chart_schema(IMG / "02-schema.png")
    chart_overview(days, observed, IMG / "03-uebersicht.png")
    chart_scatter(days, observed, IMG / "04-feuchte.png")
    build_pdf(days, observed)
    print(f"geschrieben: {OUT_PDF}")


if __name__ == "__main__":
    main()
