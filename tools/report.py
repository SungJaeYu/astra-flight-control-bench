"""Export the English Astra Flight Control document and its 4:5 cover.

Run after analyze.py, for example
    python tools/report.py --data results/low/viewer-data.json --out demo/low

Requires reportlab and PyMuPDF. The two embedded typefaces are part of
ReportLab's Bitstream Vera distribution. No browser or network is used.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from math import ceil, comb, isclose
from pathlib import Path
from statistics import mean

import fitz
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

W, H, M = 864, 1080, 48
NAVY, MINT, AMBER, WHITE = "#071720", "#65F7CD", "#FFBE57", "#F4FAFC"
SUB, DUST, LINE, GRID = "#C4D9DE", "#9CBBC2", "#33515E", "#16303C"
REPO = "github.com/SungJaeYu/astra-flight-control-bench"
PAGES = ("Overview", "Method", "Accuracy", "Repeatability")
REG, BOLD = "Vera", "VeraBd"


@dataclass
class Results:
    """Use full-precision event metrics. The compact paths are for drawing only."""

    flights: list
    groups: dict
    summary: dict
    levels: list
    repeats: int

    @classmethod
    def read(cls, path):
        data = json.loads(path.read_text(encoding="utf-8"))
        flights, summary = data["flights"], data["summary"]
        groups = {(g["case"], g["info"]): g for g in data["groups"]}
        levels = sorted({g["info"] for g in groups.values()})
        counts = Counter((f["rec"]["case"], f["rec"]["info"]) for f in flights)
        if set(counts) != {(c, p) for c in "ABCD" for p in (1, 2, 3)}:
            raise ValueError("Expected all four scenarios at all three prompt levels")
        if len(set(counts.values())) != 1 or set(counts) != set(groups):
            raise ValueError("The report requires a balanced benchmark")
        for key, n in counts.items():
            g = groups[key]
            rows = [f["rec"] for f in flights if (f["rec"]["case"], f["rec"]["info"]) == key]
            errors = [r["error_m"] for r in rows if r["error_m"] is not None]
            if (
                g["n"] != n
                or g["pairs"] != comb(n, 2)
                or g["passed"] != sum(r["result"] == "pass" for r in rows)
                or g["error_m_n"] != len(errors)
                or (errors and not isclose(g["error_m_mean"], mean(errors)))
                or (not errors and g["error_m_mean"] is not None)
            ):
                raise ValueError(f"Flight and group metrics disagree for {key}")
        for key in (
            "n",
            "passed",
            "pairs",
            "same_first",
            "same_binary",
            "same_commands",
            "same_xyz",
        ):
            col = "same_pass_fail" if key == "same_binary" else key
            if summary[key] != sum(g[col] for g in groups.values()):
                raise ValueError(f"Summary and group metrics disagree for {key}")
        if sum(summary["divergence"].values()) != summary["pairs"]:
            raise ValueError("Incomplete distribution of first disagreements")
        return cls(flights, groups, summary, levels, next(iter(counts.values())))

    def passed(self, cases):
        rows = [g for (c, _), g in self.groups.items() if c in cases]
        return sum(g["passed"] for g in rows), sum(g["n"] for g in rows)


class Draw:
    """Small drawing helpers with coordinates measured down from the top left."""

    def __init__(self, path):
        for font in (REG, BOLD):
            pdfmetrics.registerFont(TTFont(font, font + ".ttf"))
        self.c = Canvas(
            str(path), pagesize=(W, H), pageCompression=1, initialFontName=REG, lang="en"
        )
        self.c.setAuthor("SungJaeYu")
        self.c.setCreator("Astra Flight Control | report.py")
        self.c.setTitle("Astra Flight Control | JSBSim Cessna 172P simulation")
        self.c.setSubject("GPT-6.3 Astra Low | Takeoff and landing benchmark")

    def text(self, x, y, s, size, color=WHITE, bold=False, align="left", width=None, track=0):
        # Fit dynamic counts without wrapping, including three-digit denominators.
        font = BOLD if bold else REG
        s = str(s)
        advance = pdfmetrics.stringWidth(s, font, size) + max(0, len(s) - 1) * track
        if width and advance > width:
            size *= width / advance
            track *= width / advance
            advance = width
        x -= {"left": 0, "center": 0.5, "right": 1}[align] * advance
        if x < -0.01 or x + advance > W + 0.01:
            raise ValueError(f"Outside page at {x:g}, {y:g} - {s}")
        line = self.c.beginText(x, H - y)
        line.setFont(font, size)
        line.setFillColor(HexColor(color))
        line.setCharSpace(track)
        line.textOut(s)
        line.setCharSpace(0)
        self.c.drawText(line)

    def label(self, x, y, s, color=DUST, **kwargs):
        self.text(x, y, s.upper(), 19, color, True, track=1.3, **kwargs)

    def rect(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, stroke=0, fill=1)

    def path(self, points, color, width=1, fill=False):
        p = self.c.beginPath()
        p.moveTo(points[0][0], H - points[0][1])
        for x, y in points[1:]:
            p.lineTo(x, H - y)
        if fill:
            p.close()
            self.c.setFillColor(HexColor(color))
            self.c.drawPath(p, stroke=0, fill=1)
        else:
            self.c.setStrokeColor(HexColor(color))
            self.c.setLineWidth(width)
            self.c.setLineJoin(1)
            self.c.drawPath(p, stroke=1, fill=0)

    def line(self, x1, y1, x2, y2, color=LINE, w=1.5):
        self.path([(x1, y1), (x2, y2)], color, w)

    def dot(self, x, y, r, color, stroke=None, w=1):
        self.c.setFillColor(HexColor(color))
        if stroke:
            self.c.setLineWidth(w)
            self.c.setStrokeColor(HexColor(stroke))
        self.c.circle(x, H - y, r, stroke=bool(stroke), fill=1)

    def page(self, i):
        self.c.bookmarkPage(str(i))
        self.c.addOutlineEntry(PAGES[i - 1], str(i))
        self.rect(0, 0, W, H, NAVY)
        for j in range(3):
            x = M + 14 * j
            self.path(
                [(x, 66), (x + 11, 39), (x + 21, 39), (x + 10, 66)],
                MINT if not j else WHITE,
                fill=True,
            )
        self.text(112, 63, "Astra Flight Control", 27, WHITE, True, track=-0.7)
        section = "Benchmark results" if i == 1 else f"{PAGES[i - 1]}    {i:02} / {len(PAGES):02}"
        self.label(W - M, 61, section, align="right")
        self.line(M, 1005, W - M, 1005)
        self.text(M, 1047, REPO, 21, SUB, width=560)
        self.c.linkURL("https://" + REPO, (M, 25, M + 562, 56), relative=0)
        self.label(W - M, 1047, "Simulation", MINT, align="right")

    def title(self, first, second):
        for y, s, color in [(157, first, WHITE), (225, second, MINT)]:
            self.text(M - 3, y, s, 62, color, True, width=W - 2 * M, track=-2.2)


def aircraft(d, x, y, heading):
    """A small plan-view marker, with its nose oriented to the recorded heading."""
    from math import radians, sin, cos

    a = radians(heading)
    c, s = cos(a), sin(a)

    def xy(i, j):
        return x + c * i - s * j, y + s * i + c * j

    def surface(pts, color):
        d.path([xy(i, j) for i, j in pts], color, fill=True)

    surface([(-1, -2), (-1, 2), (-59, 3), (-59, -3)], "#AFC9CC")
    surface([(-35, -2), (-48, -25), (-58, -25), (-55, 0), (-58, 25), (-48, 25), (-35, 2)], WHITE)
    surface(
        [
            (-55, -2),
            (-9, -8),
            (24, -8),
            (33, -5),
            (35, -3),
            (35, 3),
            (33, 5),
            (24, 8),
            (-9, 8),
            (-55, 2),
        ],
        "#D6E8EB",
    )
    surface([(-55, -2), (32, -2), (32, 2), (-55, 2)], AMBER)
    surface([(14, -7), (22, -6), (23, 0), (22, 6), (14, 7)], LINE)
    for side in (-1, 1):
        surface(
            [(-7, 0), (-7, side * 34), (0, side * 68), (14, side * 68), (16, side * 63), (16, 0)],
            WHITE,
        )
        surface([(0, side * 68), (14, side * 68), (16, side * 63), (-1, side * 63)], AMBER)
        surface([(-1, side * 62), (16, side * 62), (16, side * 58), (-2, side * 58)], "#106E70")
        surface([(-7, 0), (-7, side * 34), (-3, side * 53), (-3, 0)], "#BAD2D6")
    surface([(-35, 0), (-58, -2), (-59, 0), (-58, 2)], "#7498A4")
    d.path([xy(37, -16), xy(37, 16)], SUB, 2.5)
    d.dot(*xy(37, 0), 3.4, AMBER)


def approach(d, r):
    # Orthographic east-down, north-right projection of all recorded landings.
    # Include the threshold, the 150 m target and at least 350 m of runway.
    flights = [f for f in r.flights if f["rec"]["case"] in "CD"]
    pts = [p for f in flights for p in f["path"]]
    lo_n = min(p[2] for p in pts)
    hi_n = max(350, max(p[2] for p in pts))
    lo_e = min(-480, min(p[1] for p in pts))
    hi_e = max(0, max(p[1] for p in pts))
    scale = min(745 / (hi_n - lo_n), 276 / (hi_e - lo_e))
    x0, y0 = 70 - lo_n * scale, 363 - lo_e * scale

    def x(n):
        return x0 + n * scale

    def y(e):
        return y0 + e * scale

    top, bottom = 311, 703
    d.rect(0, top, W, bottom - top, "#0A202A")
    for i in range(-10, 12):
        u, v = x(i * 100), y(i * 100)
        if 0 < u < W:
            d.line(u, top, u, bottom, GRID, 1)
        if top < v < bottom:
            d.line(0, v, W, v, GRID, 1)
    # Runway, centerline and threshold.
    d.rect(x0, y(-22.5), W - x0, 45 * scale, "#395561")
    for edge in (-22.5, 22.5):
        d.line(x0, y(edge), W, y(edge), SUB, 1.4)
    for u in range(round(x0) + 15, W, 28):
        d.line(u, y0, min(W, u + 15), y0, WHITE, 2)
    for offset in (-16, -10, 10, 16):
        d.line(x(3), y(offset), x(20), y(offset), WHITE, 2)
    # Draw every actual landing track, using separate passes for each wind case.
    for case, color in (("C", MINT), ("D", AMBER)):
        paths = [f["path"] for f in flights if f["rec"]["case"] == case]
        d.c.saveState()
        d.c.setStrokeAlpha(min(0.8, 2 / len(paths) ** 0.5))
        for path in paths:
            d.path([(x(p[2]), y(p[1])) for p in path], color, 2.8)
        d.c.restoreState()
    p = next(f for f in flights if f["rec"]["case"] == "D")["path"][0]
    aircraft(d, x(p[2]), y(p[1]), p[7])
    d.text(351, 387, "180° banked left turn", 31, WHITE, True, track=-1)
    for gy, color, s in [(439, MINT, "Calm air"), (480, AMBER, "3 m/s eastward crosswind")]:
        d.line(352, gy - 9, 391, gy - 9, color, 5)
        d.text(408, gy, s, 26, SUB)
    d.line(359, 546, 419, 546, DUST, 2.5)
    d.path([(409, 537), (421, 546), (409, 555)], DUST, 2.5)
    d.text(431, 554, "N", 23, DUST, True)
    d.line(359, 546, 359, 588, DUST, 2.5)
    d.path([(350, 577), (359, 589), (368, 577)], DUST, 2.5)
    d.text(376, 593, "E", 23, DUST, True)
    target = x(150)
    d.dot(target, y0, 10, NAVY, WHITE, 3)
    d.dot(target, y0, 4, AMBER)
    d.line(target, y0 - 16, target, y0 - 41, SUB, 1.5)
    d.text(target, y0 - 53, "150 m target", 23, WHITE, True, align="center")


def cover(d, r):
    d.page(1)
    d.title("Can a language model", "land in a crosswind?")
    d.text(M, 279, "JSBSim Cessna 172P  ·  GPT-6.3 Astra Low", 28, SUB)
    approach(d, r)
    s = r.summary
    cards = [
        (r.passed("D"), "crosswind", "landings passed", AMBER),
        (r.passed("ABCD"), "total flights", "passed", MINT),
        ((s["same_xyz"], s["pairs"]), "pairs with", "identical paths", WHITE),
    ]
    for i, ((a, b), one, two, color) in enumerate(cards):
        cx = 161 + i * 271
        d.text(cx, 786, f"{a}/{b}", 54, color, True, "center", 237, -2)
        d.text(cx, 831, one, 26, WHITE, align="center")
        d.text(cx, 865, two, 26, WHITE, align="center")
        if i:
            d.line(cx - 135.5, 739, cx - 135.5, 874)
    d.text(M, 935, "Astra chose pitch, bank, throttle and ground heading", 27, SUB)
    d.text(
        M, 972, "every two simulated seconds. Servos moved the controls.", 27, SUB, width=W - 2 * M
    )
    d.c.showPage()


def method(d, r):
    d.page(2)
    d.title("A new decision every", "two simulated seconds")
    d.text(M, 291, "Each flight starts in a fresh CLI session. Astra reads", 27, SUB)
    d.text(M, 328, "14 values and chooses four targets on its own.", 27, SUB)
    example = next(f for f in r.flights if f["rec"]["case"] == "D")
    d.line(M, 374, W - M, 374)
    d.label(M, 416, "First command", MINT)
    d.text(
        W - M,
        416,
        "FLIGHT " + example["rec"]["id"] + "    /    0 s",
        20,
        DUST,
        True,
        "right",
        track=0.8,
    )
    for i, (name, val) in enumerate(
        zip(("Pitch", "Bank", "Throttle", "Ground heading"), example["u"][0])
    ):
        cx = (110, 290, 478, 711)[i]
        value = f"{val:g}" + ("" if i == 2 else "°")
        d.text(cx, 494, value, 52, WHITE, True, "center", 160, -1.5)
        d.text(cx, 536, name, 24, SUB, align="center", width=210)
    d.line(M, 573, W - M, 573)
    d.text(M, 623, "JSBSim waits between 2-second lockstep updates.", 27, SUB)
    d.text(M, 660, "Servos move the control surfaces at 120 Hz. The", 27, SUB)
    d.text(M, 697, "heading target applies only on the ground.", 27, SUB)
    d.text(M, 778, "What changed in the prompt?", 36, WHITE, True, track=-1.2)
    for i, name in enumerate(
        (
            "Mission and control interface",
            "P1 plus the scoring rules",
            "P2 plus trim data and flying guidance",
        )
    ):
        base = 834 + 49 * i
        d.text(M, base, f"P{r.levels[i]}", 27, MINT, True)
        d.text(M + 75, base, name, 27, WHITE)
    d.c.showPage()


def error_chart(d, r, cases, y, name, metric):
    """Two aligned columns share one zero-based scale per task."""
    d.text(M, y, name, 36, WHITE, True, track=-1.1)
    d.text(M, y + 39, metric, 24, SUB, width=W - M * 2)
    values = [r.groups[c, p]["error_m_mean"] for c in cases for p in r.levels]
    high = max((v or 0 for v in values), default=0)
    step = 5 if high > 10 else 1
    vmax = max(1, ceil(high / step) * step)
    d.text(W - M, y, f"SCALE  0 to {vmax} m", 20, DUST, True, "right", track=0.8)
    for j, (c, color, heading) in enumerate(
        zip(cases, (MINT, AMBER), ("CALM AIR", "3 m/s EASTWARD"))
    ):
        left = 127 + j * 360
        d.text(left, y + 98, heading, 20, color, True, track=0.8)
        available = [r.groups[c, p]["error_m_mean"] for p in r.levels]
        lowest = min((float(f"{v:.2f}") for v in available if v is not None), default=None)
        for i, p in enumerate(r.levels):
            row = y + 145 + 47 * i
            if not j:
                d.text(M, row, f"P{p}", 24, WHITE, True)
            v = r.groups[c, p]["error_m_mean"]
            d.rect(left, row - 16, 175, 14, GRID)
            if v is not None:
                d.rect(left, row - 16, 175 * v / vmax, 14, color)
                if float(f"{v:.2f}") == lowest:
                    d.dot(left + 194, row - 9, 6, WHITE)
            s = f"{v:.2f} m" if v is not None else "n/a"
            d.text(left + 324, row, s, 24, WHITE, True, "right", 116, -0.6)


def accuracy(d, r):
    d.page(3)
    d.title("Which prompt was", "most accurate?")
    d.text(M, 283, "Mean absolute error in meters", 26, SUB)
    d.dot(512, 274, 6, WHITE)
    d.text(531, 283, "Lowest per column", 25, SUB)
    error_chart(d, r, "CD", 359, "Landing", "Distance along the runway from the 150 m target.")
    d.line(M, 636, W - M, 636)
    error_chart(d, r, "AB", 693, "Takeoff", "Distance from the centerline at the 50 ft climb check.")
    valid = sum(g["error_m_n"] for g in r.groups.values())
    note = f"{r.repeats} flights per condition  ·  {valid}/{r.summary['n']} reached a measurement point."
    d.text(M, 978, note, 20, DUST, width=W - 2 * M)
    d.c.showPage()


def repeatability(d, r):
    d.page(4)
    d.title("Did the model repeat", "the same flight?")
    s = r.summary
    d.text(
        M,
        287,
        f"Each of the {len(r.groups)} conditions had {r.repeats} flights with the same",
        27,
        SUB,
    )
    d.text(M, 324, f"prompt and starting values. That gives {s['pairs']} pairs.", 27, SUB)
    d.label(M, 393, "Exact matches")
    d.label(W - M, 393, "Flight pairs", align="right")
    rows = [
        ("Pass or fail", "same_binary"),
        ("First command", "same_first"),
        ("Every command", "same_commands"),
        ("Every 3D position at 120 Hz", "same_xyz"),
    ]
    for i, (label, key) in enumerate(rows):
        y = 452 + 62 * i
        d.line(M, y - 41, W - M, y - 41)
        d.text(M, y, label, 27, WHITE)
        d.text(W - M, y, f"{s[key]}/{s['pairs']}", 32, MINT, True, "right", track=-0.8)
    d.text(M, 718, "When did commands first differ?", 36, WHITE, True, track=-1.1)
    bins = [0] * 6
    for key, freq in s["divergence"].items():
        bins[5 if key == "None" else min(4, int(key) // 2)] += freq
    for i, (count, label) in enumerate(zip(bins, ("0 s", "2 s", "4 s", "6 s", "8+ s", "Never"))):
        x = M + (i + 0.5) * (W - 2 * M) / 6
        h = 96 * count / max(1, max(bins))
        d.rect(x - 36, 917 - h, 72, h, AMBER if i < 5 else MINT)
        d.text(x, 901 - h, count, 27, WHITE, True, "center")
        d.text(x, 957, label, 24, SUB, align="center")
    d.line(M, 918, W - M, 918)
    d.c.showPage()


def export(data, out):
    r = Results.read(data)
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / "Astra-Flight-Control.pdf"
    png = out / "Astra-Flight-Control-Results.png"
    draw = Draw(pdf)
    for page in (cover, method, accuracy, repeatability):
        page(draw, r)
    draw.c.save()
    with fitz.open(pdf) as doc:
        if len(doc) != len(PAGES) or any(REPO not in p.get_text() for p in doc):
            raise ValueError("Failed to verify the PDF text")
        doc[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).save(png)
    print(f"{pdf} ({len(PAGES)} pages)\n{png} ({W*2} x {H*2})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("results/low/viewer-data.json"))
    parser.add_argument("--out", type=Path, default=Path("demo/low"))
    args = parser.parse_args()
    export(args.data, args.out)
