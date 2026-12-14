#!/usr/bin/env python3
"""Erzeugt den PDF-Bericht „Windschutz an der Südseite“ (Querträger, Polycarbonat, Vorhänge).

Braucht matplotlib und reportlab (pip install -r Analyse/requirements.txt).

    python3 Analyse/bericht_windschutz.py

Eingaben: Maße vom Aufmaß (unten als Konstanten), Skizze aus Analyse/Hallenbilder/.
Ausgabe:  Analyse/Bericht-Windschutz-Suedseite.pdf (+ Zeichnungen in Analyse/bilder/)
Kosten und Begründungen stammen aus Analyse/massnahmenkatalog.md; Änderungen dort hier nachführen.
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

# Fonts, colours and matplotlib defaults shared with the board report.
from bericht_vorstand import BLUE, GRID, MUTED, ORANGE, TEXT, TEXT2  # noqa: F401

HERE = Path(__file__).resolve().parent
OUT_PDF = HERE / "Bericht-Windschutz-Suedseite.pdf"
IMG = HERE / "bilder"
SKETCH = HERE / "Hallenbilder" / "skizze-quertraeger-aufgehaengt.jpg"
STAND = "14.12.2026"

# Aufmaß vom 12.12.2026
WIDTH = 25.58                       # Stütze bis Stütze: 0,66 + 0,15 + 20,00 + 0,15 + 4,62
WIDTH_PARTS = (0.66, 0.15, 20.00, 0.15, 4.62)
EAVE, RIDGE = 4.00, 7.70            # Unterkante Binder: Seite (Querträger) und Mitte
FIELDS = 6
BINDER_DEPTH = 5.0                  # Abstand Giebelrahmen bis 1. Binder
DOORS = (10.7, 22.1)                # Türmitten in m von links (Vorschlag, wie Skizze)
DOOR_W, DOOR_H = 1.1, 2.2
VIEW_LOW, VIEW_HIGH, VIEW_MARGIN = 2.5, 3.5, 0.5   # Sichtstreifen: Höhe über Boden, Abstand zum Rand

FIELD = WIDTH / FIELDS
TRI_H = RIDGE - EAVE
TRI_AREA = WIDTH * TRI_H / 2
CURTAIN_AREA = WIDTH * EAVE
PITCH = math.degrees(math.atan(TRI_H / (WIDTH / 2)))
HANGERS = [round(TRI_H * (1 - abs(FIELD * i - WIDTH / 2) / (WIDTH / 2)), 2) for i in range(1, FIELDS)]

LIGHT_BLUE, CURTAIN, DARK, DOOR = "#d6e6f8", "#f1e3c2", "#3a3a3a", "#b4531f"


def num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def rafter(x: float) -> float:
    """Unterkante des Giebelrahmens bei x (m von links)."""
    return EAVE + TRI_H * (1 - abs(x - WIDTH / 2) / (WIDTH / 2))


# ---------------------------------------------------------------- Zeichnungen

def dim(ax, x0, y0, x1, y1, text, offset=(0, 0), **kw):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="<|-|>", mutation_scale=7, lw=0.8,
                                 color=TEXT2, shrinkA=0, shrinkB=0))
    ax.text((x0 + x1) / 2 + offset[0], (y0 + y1) / 2 + offset[1], text, ha="center", va="center",
            fontsize=7.5, color=TEXT, bbox=dict(fc="white", ec="none", pad=0.6), **kw)


def drawing_elevation(path: Path) -> None:
    """Ansicht der Südseite von außen, maßstäblich."""
    fig, ax = plt.subplots(figsize=(7.4, 4.1))
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-3.2, WIDTH + 3.4)
    ax.set_ylim(-3.0, RIDGE + 1.2)
    ax.plot([-1.5, WIDTH + 1.5], [0, 0], color=TEXT2, lw=1)
    # Vorhänge mit Feldern
    for i in range(FIELDS):
        ax.add_patch(Rectangle((i * FIELD, 0.06), FIELD, EAVE - 0.06, fc=CURTAIN, ec="#c9b78f", lw=0.6))
    for i in range(FIELDS):
        ax.add_patch(Rectangle((i * FIELD + VIEW_MARGIN, VIEW_LOW), FIELD - 2 * VIEW_MARGIN, VIEW_HIGH - VIEW_LOW,
                               fc="#eef5fc", ec="#8a8a8a", lw=0.6))
    ax.text(FIELD * 1.5, (VIEW_LOW + VIEW_HIGH) / 2, "Sichtstreifen", fontsize=6.5, color=TEXT2, ha="center",
            va="center")
    ax.text(FIELD * 0.5, (VIEW_LOW + VIEW_HIGH) / 2, f"{num(FIELD - 2 * VIEW_MARGIN)} × 1,00 m", fontsize=6,
            color=TEXT2, ha="center", va="center")
    for x in DOORS:
        ax.add_patch(Rectangle((x - DOOR_W / 2, 0.06), DOOR_W, DOOR_H, fc="none", ec=DOOR, lw=1.1))
        ax.plot([x, x], [0.06, DOOR_H + 0.06], color=DOOR, lw=0.6)
    ax.annotate(f"Tür\n{num(DOOR_W, 1)} × {num(DOOR_H, 1)} m", xy=(DOORS[0] - DOOR_W / 2, 1.2),
                xytext=(FIELD * 1.5, 1.2), fontsize=6.8, color=DOOR, ha="center", va="center",
                arrowprops=dict(arrowstyle="->", color=DOOR, lw=0.7))
    ax.text(FIELD * 4.5, 1.6, f"Vorhang\n{num(FIELD)} × {num(EAVE)} m", fontsize=7, color=TEXT, ha="center",
            va="center")
    # Giebeldreieck mit Sprossen und Riegel
    ax.add_patch(Polygon([(0, EAVE), (WIDTH / 2, RIDGE), (WIDTH, EAVE)], fc=LIGHT_BLUE, ec="none"))
    n_bars = round(WIDTH / 1.05)
    for k in range(1, n_bars):
        x = k * WIDTH / n_bars
        ax.plot([x, x], [EAVE, rafter(x)], color=BLUE, lw=0.35, alpha=0.6)
    half = TRI_H / 2
    xr = (WIDTH / 2) * half / TRI_H
    ax.plot([xr, WIDTH - xr], [EAVE + half] * 2, color=BLUE, lw=0.9, alpha=0.9)
    # Lüftungsklappen (optional)
    for x0 in (FIELD * 2 + 1.1, FIELD * 3 + 0.9):
        ax.add_patch(Rectangle((x0, 5.95), 2.0, 0.65, fc="none", ec=TEXT2, lw=0.8, ls=(0, (2, 2))))
    # Hänger
    for i, h in enumerate(HANGERS, 1):
        x = FIELD * i
        ax.plot([x, x], [EAVE, EAVE + h], color=DARK, lw=2)
        if i != 3:
            ax.text(x + 0.25, EAVE + h * 0.55, f"{num(h)} m", fontsize=6.5, color=TEXT, va="center",
                    bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.85))
    # Rahmen, Stützen, Querträger
    ax.add_patch(Rectangle((-0.35, 0), 0.35, EAVE, fc="#9a9a9a", ec="none"))
    ax.add_patch(Rectangle((WIDTH, 0), 0.35, EAVE, fc="#9a9a9a", ec="none"))
    ax.plot([-0.35, WIDTH / 2, WIDTH + 0.35], [EAVE, RIDGE, EAVE], color="#7a7a7a", lw=4.5,
            solid_capstyle="butt")
    ax.add_patch(Rectangle((0, EAVE - 0.22), WIDTH, 0.22, fc=DARK, ec="none"))
    for text, xy, y, col in (("Lüftungsklappen (optional)", (FIELD * 2 + 1.1, 6.6), 8.5, TEXT2),
                             (f"Polycarbonat, fest, {num(TRI_AREA, 1)} m²", (3.2, 4.45), 7.7, "#1d4f8f"),
                             ("Hänger", (FIELD + 0.05, EAVE + 0.8), 6.9, TEXT),
                             ("neuer Querträger", (2.0, EAVE - 0.11), 6.1, TEXT)):
        ax.annotate(text, xy, (-3.0, y), fontsize=7, color=col, va="center",
                    arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
    # Bodenanker
    for i in range(FIELDS + 1):
        ax.add_patch(Rectangle((i * FIELD - 0.18, -0.18), 0.36, 0.18, fc=DARK, ec="none"))
    # Maße
    for i in range(FIELDS):
        dim(ax, i * FIELD, -0.75, (i + 1) * FIELD, -0.75, num(FIELD))
    dim(ax, 0, -1.75, WIDTH, -1.75, f"{num(WIDTH)} m (Stütze bis Stütze)")
    ax.text(WIDTH / 2, -2.55, " + ".join(num(p) for p in WIDTH_PARTS) + f" = {num(WIDTH)} m", fontsize=6.8,
            color=TEXT2, ha="center")
    dim(ax, -1.6, 0, -1.6, EAVE, f"{num(EAVE)} m", rotation=90)
    ax.plot([WIDTH / 2, WIDTH + 2.9], [RIDGE, RIDGE], color=TEXT2, lw=0.5, ls=(0, (2, 2)))
    ax.plot([WIDTH + 0.4, WIDTH + 2.9], [EAVE, EAVE], color=TEXT2, lw=0.5, ls=(0, (2, 2)))
    dim(ax, WIDTH + 1.6, EAVE, WIDTH + 1.6, RIDGE, f"{num(TRI_H)} m", rotation=90)
    dim(ax, WIDTH + 2.7, 0, WIDTH + 2.7, RIDGE, f"{num(RIDGE)} m", rotation=90)
    fig.tight_layout(pad=0.2)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def drawing_structure(path: Path) -> None:
    """Schnitt durch die Hallenmitte: von oben gehalten gegen von unten gestützt."""
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.3))
    for ax, title in zip(axes, ("von oben: Hänger und Strebe", "von unten: Pfosten mit Fundament")):
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_xlim(-2.6, 6.6)
        ax.set_ylim(-1.6, 10.2)
        ax.set_title(title, fontsize=9, color=TEXT, loc="left")
        ax.add_patch(Rectangle((-2.4, -1.4), 9.0, 1.4, fc="#ece4d6", ec="none"))
        ax.plot([-2.4, 6.6], [0, 0], color=TEXT2, lw=0.8)
        ax.plot([-0.6, 6.4], [RIDGE + 0.45] * 2, color="#7a7a7a", lw=2)          # Dach
        ax.text(2.5, RIDGE + 0.7, "Dach", fontsize=7, color=TEXT2, ha="center")
        for x, lab in ((0, "Giebelrahmen\n(Süd)"), (BINDER_DEPTH, "1. Binder")):
            ax.add_patch(Rectangle((x - 0.18, RIDGE), 0.36, 0.42, fc="#7a7a7a", ec="none"))
            ax.text(x, RIDGE + 0.95, lab, fontsize=6.5, color=TEXT2, ha="center")
        ax.add_patch(Rectangle((-0.12, EAVE + 0.22), 0.1, RIDGE - EAVE - 0.22, fc=LIGHT_BLUE, ec=BLUE, lw=0.5))
        ax.add_patch(Rectangle((-0.3, 0.06), 0.1, EAVE - 0.06, fc=CURTAIN, ec="#c9b78f", lw=0.5))
        ax.add_patch(Rectangle((-0.2, EAVE), 0.4, 0.25, fc=DARK, ec="none"))
        ax.text(-0.45, EAVE + 1.9, "Polycarbonat", fontsize=6.5, color="#1d4f8f", ha="right", rotation=90,
                va="center")
        ax.text(-0.45, 2.0, "Vorhang", fontsize=6.5, color=TEXT, ha="right", rotation=90, va="center")
        ax.text(0.35, EAVE - 0.15, "Querträger 4,00 m", fontsize=6.5, color=TEXT, va="top")
        ax.add_patch(FancyArrowPatch((-2.3, 2.3), (-0.75, 2.3), arrowstyle="-|>", mutation_scale=9, lw=1.6,
                                     color=ORANGE))
        ax.text(-2.3, 2.6, "Wind\naus Süd", fontsize=6.5, color=ORANGE)
        ax.text(6.4, -1.15, "innen →", fontsize=6.5, color=TEXT2, ha="right")
    a, b = axes
    a.plot([0.02, 0.02], [EAVE + 0.25, RIDGE], color=DARK, lw=2.2)
    a.text(0.25, 6.0, "Hänger", fontsize=6.5, color=TEXT)
    a.plot([0.1, BINDER_DEPTH - 0.1], [EAVE + 0.2, RIDGE - 0.05], color=BLUE, lw=2)
    a.text(2.9, 5.3, "Strebe zum\n1. Binder", fontsize=6.5, color=BLUE, rotation=0)
    a.add_patch(Rectangle((-0.35, -0.5), 0.3, 0.5, fc=DARK, ec="none"))
    a.text(0.1, -0.85, "Bodenanker", fontsize=6.5, color=TEXT2)
    b.add_patch(Rectangle((0.05, 0), 0.22, EAVE, fc=DARK, ec="none"))
    b.add_patch(Rectangle((-0.45, -1.0), 1.1, 1.0, fc="#b9bcc0", ec="none"))
    b.text(0.8, -0.55, "Fundament ca. 1 × 1 × 1 m", fontsize=6.5, color=TEXT2, va="center")
    b.text(0.45, 2.2, "Pfosten\n(steht immer)", fontsize=6.5, color=TEXT)
    fig.tight_layout(pad=0.3)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def drawing_edges(path: Path) -> None:
    """Details der Ränder: Stoß zweier Vorhänge (Draufsicht) und Unterkante (Schnitt)."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 2.9), gridspec_kw=dict(width_ratios=[1.25, 1]))
    for ax in (a, b):
        ax.set_aspect("equal")
        ax.axis("off")
    # Stoß, Draufsicht: außen (Süd) unten, innen oben
    a.set_title("Stoß zweier Vorhänge, von oben gesehen", fontsize=9, color=TEXT, loc="left")
    a.set_xlim(-1.6, 1.6)
    a.set_ylim(-0.95, 0.55)
    t = 0.035
    a.add_patch(Rectangle((-1.5, 0), 1.5, t, fc=CURTAIN, ec="#a8956a", lw=0.6))           # Bahn A
    a.add_patch(Rectangle((0.0, 0), 1.5, t, fc=CURTAIN, ec="#a8956a", lw=0.6))            # Bahn B
    a.add_patch(Rectangle((-0.3, -t - 0.035), 0.32, t, fc=CURTAIN, ec="#a8956a", lw=0.6))  # Lasche
    a.plot([0.0, 0.02], [0.0, -0.035], color="#a8956a", lw=0.8)
    a.add_patch(Rectangle((-0.27, -0.035), 0.2, 0.035, fc=BLUE, ec="none", alpha=0.7))     # Klett
    a.text(-0.75, 0.1, "Bahn A", fontsize=7, color=TEXT, ha="center")
    a.text(0.75, 0.1, "Bahn B", fontsize=7, color=TEXT, ha="center")
    a.annotate("Lasche 20–30 cm\n(an Bahn B, außen)", (-0.15, -0.1), (-1.5, -0.45), fontsize=6.8, color=TEXT,
               arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
    a.annotate("Klett + 3–4 Schnallen", (-0.17, -0.02), (0.35, -0.42), fontsize=6.8, color=BLUE,
               arrowprops=dict(arrowstyle="-", lw=0.6, color=BLUE))
    for x in (-0.9, -0.15, 0.6):
        a.add_patch(FancyArrowPatch((x, -0.88), (x, -0.62), arrowstyle="-|>", mutation_scale=8, lw=1.3,
                                    color=ORANGE))
    a.text(1.0, -0.8, "Wind aus Süd drückt\ndie Lasche an", fontsize=6.5, color=ORANGE, va="center")
    a.text(-1.5, 0.42, "innen", fontsize=6.5, color=TEXT2)
    a.text(-1.5, -0.85, "außen (Süd)", fontsize=6.5, color=TEXT2)
    # Unterkante, Schnitt: außen links, innen rechts (wie Schnitt Tragwerk)
    b.set_title("Unterkante, Schnitt", fontsize=9, color=TEXT, loc="left")
    b.set_xlim(-1.0, 0.75)
    b.set_ylim(-0.25, 1.05)
    b.add_patch(Rectangle((-1.0, -0.2), 1.75, 0.2, fc="#ece4d6", ec="none"))
    b.plot([-1.0, 0.75], [0, 0], color=TEXT2, lw=0.8)
    b.add_patch(Rectangle((0.0, 0.03), 0.035, 0.97, fc=CURTAIN, ec="#a8956a", lw=0.6))     # Vorhang
    b.plot([0.0, -0.05, -0.32], [0.08, 0.012, 0.012], color="#a8956a", lw=2.2, solid_capstyle="butt")
    b.add_patch(plt.Circle((-0.34, 0.035), 0.035, fc=DARK, ec="none"))
    b.annotate("schwere Schürze, liegt\naußen auf dem Boden", (-0.2, 0.02), (-0.98, 0.42), fontsize=6.8,
               color=TEXT, arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
    b.annotate("Beschwerungsrohr", (-0.36, 0.06), (-0.98, 0.2), fontsize=6.8, color=TEXT,
               arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
    b.add_patch(FancyArrowPatch((-0.75, 0.7), (-0.06, 0.7), arrowstyle="-|>", mutation_scale=8, lw=1.3,
                                color=ORANGE))
    b.add_patch(FancyArrowPatch((-0.2, 0.32), (-0.2, 0.06), arrowstyle="-|>", mutation_scale=8, lw=1.3,
                                color=ORANGE))
    b.text(-0.75, 0.78, "Wind", fontsize=6.5, color=ORANGE)
    b.text(0.1, 0.5, "Vorhang", fontsize=6.5, color=TEXT, rotation=90, va="center")
    b.text(0.72, -0.15, "innen →", fontsize=6.5, color=TEXT2, ha="right")
    fig.tight_layout(pad=0.3)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def drawing_thirds(path: Path) -> None:
    """Variante C (Idee 14.12.2026): zwei feste Pfosten in den Dritteln, bis zum Binder verlängert."""
    P = WIDTH / 3
    posts = [P, 2 * P]
    RIEGEL = 5.85
    fig, ax = plt.subplots(figsize=(7.4, 4.1))
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_xlim(-3.2, WIDTH + 3.4); ax.set_ylim(-2.2, RIDGE + 1.2)
    ax.plot([-1.5, WIDTH + 1.5], [0, 0], color=TEXT2, lw=1)
    for i in range(3):
        ax.add_patch(Rectangle((i * P, 0.06), P, EAVE - 0.06, fc=CURTAIN, ec="#c9b78f", lw=0.6))
        ax.text(i * P + P / 2, 1.8, f"Vorhangfeld\n{num(P)} × {num(EAVE)} m", fontsize=7, color=TEXT, ha="center", va="center")
    ax.add_patch(Polygon([(0, EAVE), (WIDTH / 2, RIDGE), (WIDTH, EAVE)], fc=LIGHT_BLUE, ec="none"))
    n_bars = round(WIDTH / 1.05)
    for k in range(1, n_bars):
        x = k * WIDTH / n_bars
        ax.plot([x, x], [EAVE, rafter(x)], color=BLUE, lw=0.35, alpha=0.6)
    # Riegel im Mittelfeld
    ax.plot([P, 2 * P], [RIEGEL, RIEGEL], color=DARK, lw=1.6)
    # Pfosten bis zum Binder
    for x in posts:
        ax.plot([x, x], [-0.0, rafter(x)], color=DARK, lw=3)
        ax.add_patch(Rectangle((x - 0.6, -0.9), 1.2, 0.9, fc="#b9bcc0", ec="none"))
    # Hänger in der Mitte
    ax.plot([WIDTH / 2, WIDTH / 2], [EAVE, RIDGE], color=DARK, lw=1.6)
    ax.add_patch(Rectangle((-0.35, 0), 0.35, EAVE, fc="#9a9a9a", ec="none"))
    ax.add_patch(Rectangle((WIDTH, 0), 0.35, EAVE, fc="#9a9a9a", ec="none"))
    ax.plot([-0.35, WIDTH / 2, WIDTH + 0.35], [EAVE, RIDGE, EAVE], color="#7a7a7a", lw=4.5, solid_capstyle="butt")
    ax.add_patch(Rectangle((0, EAVE - 0.22), WIDTH, 0.22, fc=DARK, ec="none"))
    for text, xy, y, col in ((f"Pfosten bis zum Binder ({num(rafter(P))} m)", (P, 5.0), 8.5, TEXT),
                             ("Riegel auf 5,85 m (Mittelfeld)", (P + 1.0, RIEGEL), 7.6, TEXT),
                             ("Hänger am First (3,70 m)", (WIDTH / 2, 6.9), 6.7, TEXT),
                             ("Querträger 4,00 m", (1.5, EAVE - 0.11), 5.3, TEXT)):
        ax.annotate(text, xy, (-3.0, y), fontsize=7, color=col, va="center", arrowprops=dict(arrowstyle="-", lw=0.6, color=TEXT2))
    ax.text(posts[1] + 0.8, -0.5, "Fundament", fontsize=6.5, color=TEXT2, va="center")
    for i in range(3):
        dim(ax, i * P, -1.4, (i + 1) * P, -1.4, f"{num(P)} m")
    dim(ax, -1.6, 0, -1.6, EAVE, f"{num(EAVE)} m", rotation=90)
    dim(ax, WIDTH + 1.6, EAVE, WIDTH + 1.6, RIDGE, f"{num(TRI_H)} m", rotation=90)
    fig.tight_layout(pad=0.2)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


# ---------------------------------------------------------------- PDF

def build_pdf() -> None:
    base = ParagraphStyle("base", fontName="Sans", fontSize=10, leading=14, textColor=colors.HexColor(TEXT),
                          alignment=TA_LEFT, spaceAfter=5)
    small = ParagraphStyle("small", parent=base, fontSize=8, leading=10.5, textColor=colors.HexColor(TEXT2))
    h1 = ParagraphStyle("h1", parent=base, fontName="Sans-Bold", fontSize=20, leading=24, spaceAfter=3)
    sub = ParagraphStyle("sub", parent=base, fontSize=11, textColor=colors.HexColor(TEXT2), spaceAfter=10)
    h2 = ParagraphStyle("h2", parent=base, fontName="Sans-Bold", fontSize=13.5, leading=17, spaceBefore=8,
                        spaceAfter=5)
    h3 = ParagraphStyle("h3", parent=base, fontName="Sans-Bold", fontSize=10.5, spaceBefore=4, spaceAfter=3)
    cap = ParagraphStyle("cap", parent=small, spaceBefore=2, spaceAfter=8)
    bullet = ParagraphStyle("bullet", parent=base, leftIndent=12, bulletIndent=2, spaceAfter=3)
    cell = ParagraphStyle("cell", parent=base, fontSize=8.5, leading=11, spaceAfter=0)
    cellb = ParagraphStyle("cellb", parent=cell, fontName="Sans-Bold")
    cellr = ParagraphStyle("cellr", parent=cell, alignment=2)
    cellrb = ParagraphStyle("cellrb", parent=cellr, fontName="Sans-Bold")

    def img(path: Path, width_mm: float = 170) -> Image:
        im = Image(str(path))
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

    def table(rows: list[list[str]], widths: list[float], right: tuple[int, ...] = (), bold_rows=(),
              header: bool = True) -> Table:
        data = []
        for r, row in enumerate(rows):
            line = []
            for c, text in enumerate(row):
                bold = (header and r == 0) or r in bold_rows
                st = (cellrb if bold else cellr) if c in right else (cellb if bold else cell)
                line.append(Paragraph(text, st))
            data.append(line)
        t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
        style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor(GRID)),
                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                 ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        if header:
            style += [("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor(MUTED)),
                      ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f4f4f4"))]
        for r in bold_rows:
            style.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f2f6fc")))
        t.setStyle(TableStyle(style))
        return t

    hangers = " / ".join(num(h) for h in HANGERS)
    s: list = []

    # ---- Seite 1: Kurzfassung
    s += [Paragraph("Windschutz an der Südseite", h1),
          Paragraph("Querträger, Polycarbonat im Giebeldreieck und Vorhänge · Vorschlag mit Maßen, Aufbau und "
                    f"Kosten · Rollsportanlage, Salesianerweg 12, Konstanz · Stand {STAND}", sub)]
    s.append(box([Paragraph("<b>Das Wichtigste in Kürze</b>", base)] + bullets([
        "<b>Warum:</b> Die Bahn wird an einigen Tagen im Herbst und Winter nass, weil milde, feuchte Luft auf "
        "den kalten Beton trifft. Diese Luft kommt vor allem durch die offene Südseite, bei Südwind direkt "
        "hinein. Ein Windschutz dort ist der größte Hebel ohne Heizung.",
        f"<b>Vorschlag:</b> In {num(EAVE)} m Höhe ein neuer Querträger aus Stahl über die ganze Öffnung "
        f"({num(WIDTH)} m). Darüber das Giebeldreieck fest mit Polycarbonat ({num(TRI_AREA, 1)} m²), darunter "
        f"{FIELDS} Vorhänge ({num(CURTAIN_AREA, 1)} m²) mit Sichtstreifen und 2 Türen. <b>Im Winter zu, im "
        "Sommer offen.</b>",
        "<b>Tragwerk, fünf Varianten:</b> Am günstigsten wird der Träger von oben gehalten (B: Hänger zum "
        "Giebelrahmen, Streben zum ersten Binder), in der Öffnung steht nichts. Fast gleich teuer und robuster "
        "sind zwei feste Pfosten, die die Öffnung dritteln (C). Zwischen B und C entscheidet der Statiker.",
        "<b>Kosten:</b> grob <b>33.000–59.000 €</b> (B) bzw. 35.000–65.000 € (C), mit 10 % Reserve etwas "
        "mehr. Richtwerte ohne "
        "Angebot. Eine Verglasung kostet das Zwei- bis Dreifache, eine Mauer etwa das Anderthalbfache.",
        "<b>Vor der Entscheidung:</b> Beschluss im Verein, Pachtvertrag prüfen, Förderantrag <b>vor</b> der "
        "Auftragsvergabe, Anfrage beim Baurechtsamt, Statiker. Diesen Winter mit einem Provisorium und einem "
        "Bodenfühler messen, wie viel es bringt.",
    ])))
    s += [Spacer(1, 8), img(SKETCH, 165), Paragraph(
        "Skizze auf einem Foto der Südseite (Oktober 2026), nicht maßstäblich. Die maßstäbliche Ansicht folgt "
        "auf Seite 3.", cap), PageBreak()]

    # ---- Seite 2: Warum schließen?
    s += [Paragraph("Warum die Südseite schließen?", h2), Paragraph(
        "Die Halle ist an der Südseite auf ganzer Breite und bis unter den First offen, zusammen rund "
        f"{num(TRI_AREA + CURTAIN_AREA, 0)} m². Die Öffnung an der Längsseite daneben ist mit Vorhängen schon "
        "zu, offen ist dort nur ein Streifen unter dem Dach. "
        "Fast der ganze Luftaustausch läuft also über die Südseite, und sie zeigt genau in die Richtung, "
        "aus der an den nassen Tagen der Wind kam.", base)]
    s += [Paragraph("Weniger nasse Bahn", h3)] + bullets([
        "Nass wird die Bahn, wenn nach kalten Tagen milde, feuchte Luft kommt und der schwere Beton noch kalt "
        "ist. An allen nassen Tagen mit Winddaten wehte kräftiger Wind aus Südwest; das Tal lenkt ihn auf Süd, "
        "direkt in die offene Seite.",
        "Weniger Wind in der Halle heißt: weniger feuchte Luft, die an den kalten Boden kommt. Die Luft in der "
        "Halle gleicht sich eher an den Boden an.",
        "Die Bahn wird heute zuerst an der Südseite nass. Seit der kleine Vorhang an der Westseite hängt, "
        "wird sie von dort nicht mehr nass. Das ist der beste Hinweis, dass ein Windschutz wirkt.",
        "<b>Ehrlich gesagt:</b> Ganz verhindern kann ein Windschutz die Nässe nicht, und wie viel er bringt, "
        "ist noch nicht gemessen. Deshalb vorher ein Provisorium mit Bodenfühler.",
    ])
    s += [Paragraph("Mehr Nutzen für den Verein", h3)] + bullets([
        "<b>Weniger Ausfälle:</b> Bisher 5 Tage von September bis Mitte Dezember, an denen die Bahn "
        "sicher nass war. Wie oft es im Januar bis März passiert, ist noch offen.",
        "<b>Weniger Zugluft und Kälte:</b> In der offenen Halle geht die Wärme vor allem mit dem Wind verloren. "
        "Bei 2 °C und 5 m/s Wind fühlt es sich wie etwa −2 °C an, ohne Wind wie 2 °C. Das merken vor allem "
        "Wartende, Trainer und Zuschauer. Die Halle selbst wird an kalten, windigen Tagen geschätzt 1–3 Grad "
        "wärmer, die Bahn friert seltener.",
        "<b>Kein Schlagregen, Schnee und Laub</b> mehr von Süden auf Kiesplatz und Bahnrand.",
        "<b>Längere Saison:</b> Training und Veranstaltungen im Spätherbst und Frühjahr werden planbarer.",
        "<b>Kiesplatz und Hütte</b> liegen dann innen: geschützter Platz für Zuschauer, Feste und Lager.",
        "<b>Bessere Wirkung der anderen Maßnahmen:</b> Bodentrockner, Lüften an trockenen Tagen und eine "
        "spätere Heizung (Dunkelstrahler) wirken in einer windgeschützten Halle besser.",
    ])
    s.append(PageBreak())

    # ---- Seite 3: Maße und Ansicht
    s += [Paragraph("Maße (Aufmaß 12.12.2026)", h2)]
    s.append(table([
        ["", "Wert"],
        ["Breite der Öffnung, Stütze bis Stütze", f"{' + '.join(num(p) for p in WIDTH_PARTS)} = <b>{num(WIDTH)} m</b>"],
        ["Höhe an den Seiten (Unterkante Binder, Höhe Querträger)", f"<b>{num(EAVE)} m</b>"],
        ["Höhe in der Mitte (Unterkante, wo die Binder zusammentreffen)", f"<b>{num(RIDGE)} m</b>"],
        ["Giebeldreieck über dem Querträger", f"{num(TRI_H)} m hoch, <b>{num(TRI_AREA, 1)} m²</b>"],
        ["Rechteck darunter (Vorhänge)", f"{FIELDS} × {num(FIELD)} × {num(EAVE)} m = <b>{num(CURTAIN_AREA, 1)} m²</b>"],
        ["Öffnung zusammen", f"<b>{num(TRI_AREA + CURTAIN_AREA, 1)} m²</b>"],
        ["Sichtstreifen (je Vorhang 1 m hoch, 0,5 m vom Rand)",
         f"{FIELDS} × {num(FIELD - 2 * VIEW_MARGIN)} × 1,00 m = {num(FIELDS * (FIELD - 2 * VIEW_MARGIN), 1)} m², "
         f"{num(VIEW_LOW, 1)}–{num(VIEW_HIGH, 1)} m über Boden"],
        ["Dachneigung", f"ca. {PITCH:.0f}°"],
        ["Hänger (alle 4,26 m)", f"{hangers} m"],
        ["Abstand Giebelrahmen bis 1. Binder", f"{num(BINDER_DEPTH, 1)} m"],
    ], [100, 70]))
    s += [Spacer(1, 6), img(IMG / "10-ansicht-suedseite.png"), Paragraph(
        "Ansicht von Süden, maßstäblich. Lage der 2 Türen und der Lüftungsklappen als Vorschlag. 6 Felder zu je "
        f"{num(FIELD)} m, damit der mittlere Hänger genau unter dem First sitzt; möglich wären auch 5 Felder "
        "zu 5,12 m.", cap), PageBreak()]

    # ---- Seite 4: Aufbau
    s += [Paragraph("Aufbau", h2)] + bullets([
        f"<b>Querträger:</b> Stahl, verzinkt, {num(WIDTH, 1)} m lang auf {num(EAVE)} m Höhe zwischen den "
        "Eckstützen. Er trägt die Laufschiene der Vorhänge und den unteren Rand der Platten. Weil er von oben "
        "gehalten wird, reicht ein leichtes Profil (Überschlag: etwa HEA 160–200).",
        f"<b>Hänger:</b> 5 Stück alle {num(FIELD)} m, senkrecht vom Giebelrahmen hinunter zum Querträger, "
        f"{hangers} m lang. Sie sitzen in den Fugen der Platten und wirken wie Sprossen.",
        f"<b>Streben (Windverband):</b> vom Querträger nach innen zum ersten Binder ({num(BINDER_DEPTH, 0)} m). "
        "Sie nehmen den Wind auf. Zur Mitte hin steigen sie an, weil der Binder dort bis 7,70 m hoch liegt. "
        "Wie sie genau geführt werden, legt der Statiker fest.",
        f"<b>Giebeldreieck:</b> Polycarbonat-Stegplatten, 16 mm, opal oder wärmereflektierend (gegen "
        f"Sommerhitze), schwer entflammbar, {num(TRI_AREA, 1)} m². Alu-Sprossen etwa alle 1 m, ein Riegel auf "
        "halber Höhe. Fast bruchfest gegen Bälle, Pucks, Hagel und Äste, und leicht: zusammen etwa 0,15 t.",
        f"<b>Vorhänge:</b> {FIELDS} Bahnen à {num(FIELD)} × {num(EAVE)} m aus PVC-Plane, wie die vorhandenen "
        "Vorhänge. Durchgehende Laufschiene am Querträger, an den Stößen eine Lasche außen über die "
        "Nachbarbahn, unten eine schwere Schürze auf dem Boden (siehe „Dichte Ränder“). Geöffnet liegen sie gebündelt an den Seiten; dafür je Seite gut 1 m Platz einplanen oder "
        "die Schiene um die Ecke führen.",
        f"<b>Sichtstreifen:</b> in jeder Bahn ein Streifen aus glasklarer PVC-Folie (0,5–0,8 mm, "
        f"eingeschweißt), {num(FIELD - 2 * VIEW_MARGIN)} × 1,00 m, {num(VIEW_MARGIN, 1)} m vom Rand, "
        f"{num(VIEW_LOW, 1)}–{num(VIEW_HIGH, 1)} m über Boden; zusammen "
        f"{num(FIELDS * (FIELD - 2 * VIEW_MARGIN), 1)} m². Durch sie sieht man hinaus, und vor allem scheint "
        "die Sonne hinein (siehe unten). Der Rand bleibt Plane, damit Klett, Stöße und Schiene halten.",
        "<b>Türen:</b> 2 Reißverschlusstüren, je 1,1 × 2,2 m, in der 3. und der 6. Bahn: Zugang zum "
        "Kiesplatz und Rettungsweg. Weitere Durchgänge: die Vorhänge lassen sich an den Stößen öffnen.",
        f"<b>Abspannung unten:</b> {FIELDS + 1} Bodenanker alle {num(FIELD)} m, frostfrei ca. 80 cm tief, "
        "dazwischen ein Spannseil; der Saum wird etwa alle 1 m eingehakt, die Schürze liegt außen davor. Gut in Eigenleistung möglich; vorher "
        "Drainage und Leitungen orten.",
        "<b>Lüftungsklappen (optional):</b> 1–2 Klappen oben im Dreieck, nach außen öffnend, mit Dichtung und "
        "Motor. Steuerung mit Shelly: auf bei Wärme unter dem Dach, zu bei Regen, Sturm und Kondenswarnung.",
        "<b>Dach:</b> Faserzement-Wellplatten von 1996. Laborprüfung einer Probe (CRB Analyse Service, "
        "Prüfbericht 26-17097 vom 18.11.2026): <b>kein Asbest</b>, keine künstlichen Mineralfasern. Anschlüsse "
        "am Dachrand sind ohne Asbest-Auflagen möglich. Die Platten nicht betreten.",
    ])
    s += [Paragraph("Winter und Sommer", h2)] + bullets([
        "<b>Winter: zu und möglichst dicht.</b> Zwei Ausnahmen: Der offene Streifen unter dem Dach an der "
        "Längsseite bleibt, er lüftet das Dach. Und an trockenen, kalten Tagen öffnen, damit eine feuchte Bahn "
        "abtrocknet.",
        "<b>Sonne im Winter:</b> Die Südseite bekommt die tiefe Wintersonne. Mittags steht sie im Dezember "
        "nur etwa 19° hoch, im Februar etwa 28°. Durch die Sichtstreifen fällt sie dann rund 5–10 m weit auf "
        "die Bahn und wärmt den Beton dort. Warmer Beton beschlägt nicht. Das hilft vor allem an klaren Tagen "
        "und nach einer nassen Phase beim Abtrocknen; an den typischen nassen Tagen (mild, bedeckt) scheint "
        "kaum Sonne. Wie viel davon die Bäume vor der Südseite abhalten, sollte man an einem sonnigen "
        "Wintermittag einmal ansehen. Wer mehr Sonne will, nimmt im Dreieck klare statt opale Platten; die "
        "werden im Sommer aber wärmer.",
        "<b>Sommer: offen.</b> Die Vorhänge liegen an der Seite, die Halle ist so offen wie heute. Das Dreieck "
        "bleibt zu; gegen Wärmestau helfen opale Platten und die Lüftungsklappen. Unten offen und oben Klappen: "
        "Die warme Luft zieht über gut 5 m Höhe nach oben ab.",
    ])
    s.append(PageBreak())

    # ---- Seite 5: Dichte Ränder
    s += [Paragraph("Dichte Ränder", h2), Paragraph(
        "Ganz dicht werden Vorhänge nie. Das müssen sie auch nicht: Es geht darum, den Wind zu bremsen, "
        "nicht um eine luftdichte Halle. Undicht sind die Ränder, zusammen rund 80 m: Unterkante "
        f"{num(WIDTH, 1)} m, {FIELDS - 1} Stöße und 2 Seiten à {num(EAVE, 0)} m, Oberkante am Träger "
        f"{num(WIDTH, 1)} m. Mit 2 mm bis 5 cm Spalt je nach Rand bleiben etwa <b>0,5–2 m² offen statt "
        f"{num(CURTAIN_AREA, 0)} m²</b>. Durch einen Spalt strömt zwar mehr Luft je m² als durch die offene "
        "Wand, weil der ganze Winddruck an ihm anliegt; der Luftaustausch über die Südseite sinkt trotzdem "
        "grob um 80–95 %. Auch der kleine Vorhang an der Westseite ist nicht dicht und hat trotzdem gewirkt. "
        "Die Zahlen sind Überschläge ohne Messung.", base)]
    s += [Spacer(1, 4), img(IMG / "12-raender.png"), Paragraph(
        "Details, nicht maßstäblich. Beide Male liegt das Dichtende außen: Der Wind von Süden drückt es an, "
        "statt es abzuheben.", cap)]
    s += bullets([
        "<b>Unterkante, der wichtigste Rand:</b> Luft, die unten durchkommt, streicht direkt über den Boden. "
        f"Ein freier Spalt von 5–10 cm wäre allein {num(WIDTH * 0.05, 1)}–{num(WIDTH * 0.10, 1)} m², mehr als "
        "alle anderen Ränder zusammen. Deshalb eine schwere Schürze von 20–30 cm, die <b>außen</b> auf dem "
        "Boden aufliegt, mit einem Beschwerungsrohr im Saum; oder ein schmaler glatter Streifen (Beton, "
        "Pflaster) unter der Vorhanglinie.",
        "<b>Stöße:</b> Jede Bahn bekommt an einer Seite eine angeschweißte Lasche von 20–30 cm über die ganze "
        "Höhe, <b>außen</b> über die Nachbarbahn. Verschluss mit durchgehendem Klett (schnell, auch mit kalten "
        "Händen) und 3–4 Schnallen oder Spanngurten, die die Kraft bei Böen aufnehmen. Ein Reißverschluss "
        "wäre dichter, klemmt aber bei Schmutz und Eis. Die Lasche reicht unten in die Schürze und oben bis "
        "unter die Blende; an diesen Ecken zieht es sonst am meisten.",
        "<b>Seiten:</b> An den Eckstützen eine Kederschiene oder Klettleiste, keine lose Kante.",
        "<b>Oberkante:</b> Eine Blende über der Laufschiene schließt den Spalt zwischen Träger und Plane.",
        "<b>Im Sommer</b> wird der Klett geöffnet, die Bahnen lassen sich wie geplant zur Seite schieben; die "
        "Lasche liegt im Paket mit. Jeder Stoß lässt sich auch als Durchgang öffnen.",
        "<b>Kosten:</b> Laschen und Schürze sind in den Vorhängen schon eingerechnet (10–15 % Aufschlag für "
        "Säume und Überlappungen). Bei der Anfrage ausdrücklich mitbestellen.",
        "<b>Was bleibt:</b> An schlechten Tagen kann ein Streifen nahe am Vorhang noch feucht werden, die "
        "Fläche dahinter deutlich seltener. Prüfen lässt sich das schon mit dem Provisorium: an einem windigen "
        "Tag mit Räucherstäbchen die Ränder abgehen; ein Bodenfühler nahe am Vorhang und einer weiter innen.",
    ])
    s.append(PageBreak())

    # ---- Seite 6: Tragwerk
    s += [Paragraph("Tragwerk: fünf Varianten", h2), Paragraph(
        "Der Querträger braucht Halt für sein Gewicht und vor allem gegen den Wind. Das geht von oben "
        "(Hänger und Streben in das vorhandene Stahltragwerk), von unten (Pfosten im Boden) oder mit einem "
        "schweren Träger, der die ganze Breite frei überspannt. Verglichen ist der Stahlbau; in der letzten "
        "Zeile alles zusammen (Statik, Platten, Vorhänge, Montage, Anker, wie auf der Kostenseite).", base)]
    s.append(table([
        ["", "B: von oben, Hänger und Streben", "C: 2 Pfosten fest, Drittel",
         "D: 5 Pfosten fest", "A: 5 Steckpfosten", "E: frei gespannt, nur Anker"],
        ["Was trägt", "Giebelrahmen und 1. Binder (vorhanden)", "2 Pfosten bis zum Binder, Fundament",
         "5 Pfosten, eingespannt", "im Winter die Pfosten, im Sommer der Träger allein",
         "der Träger allein, Anker unten"],
        ["Querträger", "leicht, 4,26 m Felder", f"mittel, {num(WIDTH / 3)} m Felder", "leicht, 4,26 m Felder",
         f"schwer, {num(WIDTH)} m frei", f"schwer, {num(WIDTH)} m frei"],
        ["Öffnung", "frei", "2 Pfosten stehen immer", "5 Pfosten stehen immer", "im Sommer frei", "frei"],
        ["Erdarbeiten", "nur Anker der Vorhänge", "2 Fundamente ca. 1,2–1,5 m", "5 Fundamente ca. 1 × 1 × 1 m",
         "5 Bodenhülsen", "7 Anker"],
        ["Dicht an den Stößen", "5 freie Stöße", "0–3 freie Stöße, Rest an Pfosten", "an Pfosten",
         "im Winter an Pfosten", "5 freie Stöße"],
        ["Risiko", "Reserven von Giebelrahmen und 1. Binder", "weicher Untergrund, Drainage",
         "weicher Untergrund, Drainage", "jedes Jahr ein- und ausbauen", "großer, teurer Träger"],
        ["Stahlbau", "<b>9.000–19.000 €</b>", "<b>11.000–25.000 €</b>", "13.000–22.000 €", "15.000–33.000 €",
         "13.000–30.000 €"],
        ["Zusammen", "<b>33.000–59.000 €</b>", "<b>35.000–65.000 €</b>", "37.000–62.000 €", "39.000–73.000 €",
         "37.000–70.000 €"],
    ], [20, 30, 30, 30, 30, 30], bold_rows=()))
    s += [Spacer(1, 6), img(IMG / "11-tragwerk.png", 118), Paragraph(
        "Schnitt durch die Hallenmitte, Blick von Westen, vereinfacht. Links von oben gehalten (B), rechts von "
        "unten gestützt (C, D).", cap)]
    s += bullets([
        "<b>B, von oben:</b> am günstigsten, nichts steht in der Öffnung, keine Fundamente. Der Giebelrahmen "
        "trägt nur ein halbes Dachfeld und hat wahrscheinlich Reserven; das muss der Statiker bestätigen.",
        "<b>C, zwei Pfosten in den Dritteln:</b> etwa gleich teuer, hängt aber nicht an den Reserven des alten "
        "Tragwerks, und die Vorhänge schließen an festen Kanten. Dafür stehen 2 Pfosten in der Öffnung "
        "(nächste Seite).",
        "<b>D, fünf Pfosten:</b> Ersatz, falls weder B noch C geht; 5 Fundamente und 5 Pfosten in der Öffnung.",
        "<b>A und E lohnen sich nicht:</b> Bei Steckpfosten muss der Träger im Sommer, wenn sie draußen sind, "
        "trotzdem die ganze Breite frei überspannen, wie bei E. Beide brauchen einen schweren Träger.",
        "<b>Empfehlung:</b> B und C vom Statiker vergleichen lassen. Hat der Giebelrahmen Reserven und sollen "
        "keine Pfosten in der Öffnung stehen: B. Sonst C.",
    ])
    s.append(PageBreak())

    # ---- Seite 7: Variante C
    s += [Paragraph("Variante C: zwei feste Pfosten in den Dritteln", h2), Paragraph(
        f"Idee aus dem Vorstand (14.12.2026). Querträger auf {num(EAVE)} m wie in B. Darunter teilen zwei feste "
        f"Pfosten die Öffnung in drei Felder zu je {num(WIDTH / 3)} m. Die Pfosten gehen weiter bis zum Binder "
        f"({num(rafter(WIDTH / 3))} m hoch) und teilen auch das Giebeldreieck.", base)]
    s += [Spacer(1, 2), img(IMG / "13-variante-drittel.png"), Paragraph(
        "Ansicht von Süden, maßstäblich. Pfosten bei 8,53 m und 17,05 m von der linken Stütze.", cap)]
    s += bullets([
        "<b>Oben so wenig neue Teile wie möglich:</b> die beiden verlängerten Pfosten, ein Hänger am First "
        "(3,70 m) und ein Riegel im Mittelfeld auf etwa 5,85 m, weil die Sprossen dort sonst bis 3,70 m frei "
        "spannen müssten. In den seitlichen Dreiecken (höchstens 2,47 m hoch) reichen voraussichtlich die "
        "Alu-Sprossen des Plattensystems; Herstellerangabe prüfen.",
        f"<b>Querträger:</b> spannt {num(WIDTH / 3)} m von Pfosten zu Pfosten; grob ein mittleres Profil (etwa "
        "HEA 180–200 oder Rechteckrohr 200 × 100).",
        "<b>Pfosten unten eingespannt:</b> Der Wind geht ganz in den Boden, der alte Giebelrahmen wird kaum "
        "belastet, ein Windverband entfällt. Dafür kräftige Pfosten (etwa HEB 200–240) und Fundamente von etwa "
        "1,2–1,5 m Kantenlänge, im weichen Boden eher größer. <b>Oder oben am Binder gehalten</b> (je eine "
        "Strebe zum 1. Binder): kleinere Pfosten und Fundamente, aber der Giebelrahmen trägt mit wie in B.",
        "<b>Stahlbau:</b> ca. 1,6–2,6 t, mit 2 Fundamenten (je 1.500–3.000 €, Eigenleistung möglich) "
        "11.000–25.000 €. Polycarbonat, Vorhänge und Montage wie in B.",
        "<b>Nachteile:</b> Die Pfosten stehen auch im Sommer in der Öffnung (hinter der Bande, nicht auf der "
        "Bahn). Vorher klären, ob sie den Durchgang zum Kiesplatz oder die Hütte stören und wo die Drainage "
        "liegt.",
    ])
    s += [Paragraph("Aufteilung der Vorhänge", h3)]
    s.append(table([
        ["", "Bahnen", "Größe je Bahn", "freie Stöße", "Bemerkung"],
        ["B: 6 Bahnen", "6", f"{num(WIDTH / 6)} × {num(EAVE)} m, 17 m², 15–20 kg", "5",
         "leicht zu ziehen und einzeln zu tauschen"],
        ["B: 2 Hälften", "6, im Winter je 3 verbunden", "wie oben", "1 (in der Mitte)",
         "täglich nur der Mittelstoß; am Mittelstoß sitzen Hänger und Anker"],
        ["C: 1 Bahn je Feld", "3", f"{num(WIDTH / 3)} × {num(EAVE)} m, 34 m², 25–35 kg", "0",
         "alle Ränder an Pfosten oder Stützen, am dichtesten"],
        ["C: 2 Bahnen je Feld", "6", f"{num(WIDTH / 6)} × {num(EAVE)} m, 17 m²", "3",
         "leichter, ein Stoß je Feld"],
    ], [32, 30, 42, 20, 46]))
    s.append(PageBreak())

    # ---- Seite 8: Kosten
    s += [Paragraph("Kosten (Variante B)", h2), Paragraph(
        "Richtwerte ohne Angebot, brutto. Gerechnet mit Einheitspreisen: Stahl 5–8 €/kg (gefertigt, verzinkt, "
        "montiert), Polycarbonat 100–190 €/m² (montiert, mit Unterkonstruktion), Vorhänge 130–180 €/m² "
        "(abgeleitet vom kleinen Vorhang an der Westseite, ca. 2.400 €, plus 10–15 % für 6 Bahnen).", base)]
    s.append(table([
        ["Pos.", "Teil", "Maße / Menge", "Kosten"],
        ["1", "Statik, ggf. Bauantrag und Brandschutz", "–", "2.000–4.000 €"],
        ["2", "<b>Stahlbau:</b> Querträger, Hänger, Streben; Anschlüsse, Verzinkung, Montage mit Hubbühne",
         f"Träger {num(WIDTH, 1)} m, Hänger {num(sum(HANGERS), 1)} m, Verband {num(WIDTH, 1)} × 5 m; "
         "ca. 1,5–2,1 t", "9.000–19.000 €"],
        ["3", "<b>Polycarbonat</b> im Giebeldreieck mit Sprossen, Riegel und Randanschluss",
         f"{num(TRI_AREA, 1)} m²", "5.500–10.500 €"],
        ["4", "<b>Vorhänge:</b> 6 Bahnen mit Laschen an den Stößen, Bodenschürze, Laufschiene",
         f"{FIELDS} × {num(FIELD)} × {num(EAVE)} m = {num(CURTAIN_AREA, 1)} m²", "13.000–18.500 €"],
        ["5", "Sichtstreifen (glasklare Folie) und Reißverschlusstüren",
         f"{num(FIELDS * (FIELD - 2 * VIEW_MARGIN), 1)} m² Folie; 2 Türen, je 1,1 × 2,2 m", "1.000–2.500 €"],
        ["6", "Aufmaß, Anfahrt, Montage der Vorhänge", "mit Hubbühne", "1.500–2.500 €"],
        ["7", "Bodenanker mit Spannseil (Eigenleistung möglich)", f"{FIELDS + 1} Anker, Seil {num(WIDTH, 1)} m",
         "1.000–1.800 €"],
        ["", "<b>Zusammen</b>", "", "<b>33.000–59.000 €</b>"],
        ["", "<b>mit 10 % Reserve für Unvorhergesehenes</b>", "", "<b>ca. 36.000–65.000 €</b>"],
        ["opt.", "2 Lüftungsklappen mit Motor und Shelly-Steuerung", "je 1–2 m², bei 6,5–7,5 m Höhe",
         "4.000–9.000 €"],
    ], [11, 73, 50, 36], right=(3,), bold_rows=(8, 9)))
    s += [Spacer(1, 4), Paragraph(
        "Nach Gewerken: Stahlbau 9.000–19.000 €, Polycarbonat 5.500–10.500 €, Vorhänge mit Sichtstreifen, Türen "
        "und Montage "
        "15.500–23.500 €, Statik und Anker 3.000–5.800 €. Sparen lässt sich mit Eigenleistung (Anker, "
        "Aufmaß) und mit Zuschüssen der Sportförderung. Zum Vergleich: vor dem Aufmaß (kleineres Dreieck, "
        "ohne Türen) lag die Schätzung bei 28.000–50.000 €. Die anderen Varianten unterscheiden sich nur im "
        "Stahlbau (Pos. 2) und bei den Ankern; Summen siehe Seite 6: C 35.000–65.000 €, D 37.000–62.000 €, "
        "A 39.000–73.000 €, E 37.000–70.000 €.", small)]
    s.append(PageBreak())

    # ---- Seite 9: Warum Vorhänge statt Glas oder Mauer?
    s += [Paragraph("Warum Vorhänge und nicht Glas oder eine Mauer?", h2), Paragraph(
        "Verglichen ist die ganze Öffnung (rund 150 m²). Glas und Mauer sind grob gerechnet, ohne Angebot.",
        base)]
    s.append(table([
        ["", "Polycarbonat oben, Vorhänge unten (Vorschlag)", "Glas, fest", "Glas-Faltwand (zu öffnen)",
         "Mauer unten, Polycarbonat oben"],
        ["Kosten", "<b>33.000–65.000 €</b> (B, C)", "80.000–150.000 €", "100.000–205.000 €", "50.000–95.000 €"],
        ["Im Sommer offen", "ja, Vorhänge zur Seite", "nein", "ja", "nein"],
        ["Gegen Wind und Nässe", "gut (Stöße, Unterkante)", "sehr gut", "sehr gut", "sehr gut"],
        ["Licht und Sonne", "gut (Dreieck, Sichtstreifen)", "sehr gut", "sehr gut", "unten dunkel"],
        ["Gewicht und Gründung", "leicht, nur Anker", "schwer, Fundamentstreifen", "schwer, Fundament mit Bodenschiene",
         "sehr schwer (ca. 40 t), Fundament im früheren Sumpfboden"],
        ["Bälle und Pucks", "unempfindlich", "ballwurfsicheres Glas oder Netz nötig", "wie Glas, fest",
         "unempfindlich"],
        ["Genehmigung", "eher einfach (bewegliche Abtrennung)", "Bauantrag", "Bauantrag", "Bauantrag"],
        ["Bei Pachtende", "leicht abzubauen", "aufwendig", "aufwendig", "aufwendig"],
        ["Haltbarkeit", "Vorhänge 10–15 Jahre, Platten 15–20", "Jahrzehnte", "Jahrzehnte, Mechanik pflegen",
         "Jahrzehnte"],
    ], [26, 40, 33, 35, 36]))
    s += [Spacer(1, 6)] + bullets([
        "<b>Kosten:</b> Die Vorhanglösung kostet etwa ein Drittel bis die Hälfte einer Verglasung und deutlich "
        "weniger als eine Mauer. Für ein Problem an etwa 5–10 Tagen im Jahr ist das das bessere Verhältnis aus "
        "Kosten und Nutzen.",
        "<b>Die Halle bleibt eine offene Halle.</b> Glas fest oder eine Mauer machen daraus eine geschlossene "
        "Halle: Im Sommer staut sich die Wärme, Brandschutz, Rettungswege und eine Lüftung werden "
        "wahrscheinlich zur Auflage. Mit Vorhängen ist die Halle im Sommer so offen wie heute.",
        "<b>Gegen die Nässe</b> wirkt eine dichte Wand nur wenig besser als gut abgespannte Vorhänge. Es geht "
        "darum, den Wind zu bremsen, nicht um eine luftdichte Halle.",
        "<b>Eine dichte Halle kann sogar schaden,</b> wenn man sie nicht lüften kann: Nach einer nassen Phase "
        "trocknet die Bahn nur langsam ab. Vorhänge lassen sich an trockenen Tagen einfach öffnen.",
        "<b>Pachtgrundstück:</b> Vorhänge, Träger und Platten sind leicht und lassen sich bei Pachtende "
        "abbauen. Eine Mauer oder Glasfassade mit Fundament wäre ein großer, kaum rückbaubarer Eingriff.",
        "<b>Boden:</b> Der Untergrund am Bach ist weich (früher Sumpf). Leichte Vorhänge brauchen nur kleine "
        "Anker; Glas und Mauer brauchen ein durchgehendes Fundament.",
        "<b>Sport:</b> Polycarbonat und Plane halten Bälle und Pucks aus. Glas müsste ballwurfsicher sein "
        "oder hinter einem Netz sitzen.",
        "Der Verein bevorzugt die Vorhanglösung (11.12.2026), vor allem weil die Halle im Sommer offen "
        "bleibt.",
    ])
    s.append(PageBreak())

    # ---- Seite 10: Ablauf
    s += [Paragraph("Ablauf und Zuständigkeiten", h2)]
    s.append(table([
        ["Schritt", "Wer", "Was"],
        ["0", "Verein", "Diesen Winter: Provisorium (Bauplane oder Netz auf einem Teil der Breite) und Bodenfühler; "
         "messen, ob die Bahn dahinter seltener nass wird und ob nur noch am Rand."],
        ["1", "Vorstand, ggf. Mitgliederversammlung", "Beschluss über Vorhaben und Finanzierung."],
        ["2", "Verpächter", "Zustimmung, falls der Pachtvertrag sie verlangt (Fundamente, feste Einbauten); "
         "Rückbau bei Pachtende klären."],
        ["3", "Sportförderung (Sportbund, Stadt Konstanz)", "Zuschuss beantragen, <b>vor</b> der Auftragsvergabe; "
         "sonst entfällt die Förderung meist."],
        ["4", "Baurechtsamt Konstanz", "Ist der Umbau genehmigungspflichtig? Brandschutz, Rettungswege."],
        ["5", "Tragwerksplaner (Statiker)", "Varianten B (von oben) und C (2 Pfosten in den Dritteln) "
         "vergleichen; Reserven von Giebelrahmen und 1. Binder prüfen; Pfosten, Fundamente, Anker."],
        ["6", "Angebote (je 2–3)", "Stahlbau/Schlosserei; Lichtplatten (Metallbau oder Dachdecker); Planen und "
         "Vorhänge (zuerst die Firma des kleinen Vorhangs; Laschen außen und Bodenschürze mitbestellen); Tiefbau oder Eigenleistung für die Anker."],
        ["7", "Gebäudeversicherung", "Sturm- und Schneelast der neuen Teile, Deckung."],
    ], [16, 50, 104]))
    s += [Paragraph("Noch offen", h2)] + bullets([
        "Profil und Maße von Eckstützen und Giebelrahmen (Foto mit Zollstock), für die Statik.",
        "Gibt es im ersten Feld schon einen Dachverband? Er könnte einen Teil der Streben ersetzen.",
        "Platz für die geöffneten Vorhänge an beiden Seiten; Lage der Hütte und ihres Dachs zur Vorhanglinie.",
        "Lage der Drainage und von Leitungen auf der Vorhanglinie, bevor für die Anker gegraben wird.",
        "Pachtvertrag: Laufzeit, Zustimmung, Rückbau.",
    ])
    s += [Spacer(1, 10), Paragraph(
        "Grundlagen: Aufmaß vom 12.12.2026; Auswertung der Sensordaten (Bericht „Warum die Bahn schwitzt“); "
        "Maßnahmenkatalog im Ordner „Analyse“ des Repositorys shelly-tracker. Alle Kosten sind Richtwerte "
        "ohne Angebot; Profile und Gewichte sind Überschläge, die Bemessung macht der Statiker.", small)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Sans", 8)
        canvas.setFillColor(colors.HexColor(TEXT2))
        canvas.drawString(20 * mm, 12 * mm, f"Rollsportanlage Konstanz · Windschutz Südseite · Stand {STAND}")
        canvas.drawRightString(190 * mm, 12 * mm, f"Seite {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm, title="Windschutz an der Südseite",
                            subject="Querträger, Polycarbonat im Giebeldreieck und Vorhänge")
    doc.build(s, onFirstPage=footer, onLaterPages=footer)


def main() -> None:
    IMG.mkdir(exist_ok=True)
    drawing_elevation(IMG / "10-ansicht-suedseite.png")
    drawing_structure(IMG / "11-tragwerk.png")
    drawing_edges(IMG / "12-raender.png")
    drawing_thirds(IMG / "13-variante-drittel.png")
    build_pdf()
    print(f"geschrieben: {OUT_PDF}")


if __name__ == "__main__":
    main()
