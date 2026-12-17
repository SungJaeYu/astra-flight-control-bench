"""Generate the 4:5 results document and comparison poster from the verified replay."""

import argparse, json, sys
from pathlib import Path
from types import SimpleNamespace
from statistics import mean
import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import report as art
from report import M, W, MINT, AMBER, WHITE, NAVY, LINE, SUB, DUST, GRID

LEVELS = ["low", "medium", "high", "xhigh", "max", "ultra", "persistent"]
NAMES = ["Low", "Medium", "High", "XHigh", "Max", "Ultra", "Persistent*"]
art.PAGES = ("Flight test", "Reasoning", "Briefing", "Wind")
BLUE = "#85C7FF"


def val(x):
    x = [v for v in x if v is not None]
    return f"{mean(x):.2f}" if x else "–"


def passes(x):
    return f"{sum(r['result']=='pass' for r in x)}/{len(x)}"


def group(rows, cases, e=None, p=None):
    return [
        r
        for r in rows
        if r["case"] in cases
        and (e is None or r["effort"] == e)
        and (p is None or r["info"] == p)
    ]


def error(r):
    return r["abs_aim_error"] if r["case"] in "CDFH" else r["takeoff_error"]


def clause(d, y, s, color=SUB):
    d.text(M, y, s, 24, color, width=765)


def foot(d):
    clause(
        d,
        974,
        "* Persistent is an extra CLI request outside the six listed settings.",
        DUST,
    )


def first(d, rows):
    d.page(1)
    d.title("Same instruments.", "Seven CLI settings.")
    d.text(M, 277, "GPT-6.3 Astra   /   JSBSim Cessna 172P", 28, SUB)
    # The reusable plan view expects the original array indices for E, N and heading.
    flights = [
        dict(
            rec=f,
            path=[
                [p[0] * 120, p[1], p[2], p[3], p[7], p[5], p[4], p[6]]
                for p in f["track"]
            ],
        )
        for f in group(rows, "CD")
    ]
    art.approach(d, SimpleNamespace(flights=flights))
    for i, (cases, name, color) in enumerate(
        [
            ("AB", "Takeoffs", MINT),
            ("CD", "Landings", AMBER),
            ("EFGH", "Wind tests", BLUE),
        ]
    ):
        x = 162 + i * 270
        d.text(
            x,
            785,
            passes(group(rows, cases)),
            50,
            color,
            True,
            "center",
            232,
            track=-1.6,
        )
        d.text(x, 831, name, 27, WHITE, True, "center")
        d.text(x, 864, "passed", 23, SUB, False, "center")
    clause(d, 929, "All 7 settings* · 24 core flights and four extra wind tests each.")
    foot(d)
    d.c.showPage()


def second(d, rows):
    d.page(2)
    d.title("How close did each", "flight get?")
    clause(d, 275, "Each dot represents one flight. The number is the mean error in m.")
    labels = ["Takeoff", "Landing"]
    for i, label in enumerate(labels):
        x = 213 + 306 * i
        d.text(x, 343, label, 28, [MINT, AMBER][i], True)
        cases = ["AB", "CD"][i]
        maximum = max(error(r) or 0 for r in group(rows, cases))
        limit = max(1, art.ceil(maximum / (2 if not i else 10)) * (2 if not i else 10))
        for fraction in [0, 0.5, 1]:
            xc = x + fraction * 202
            d.text(xc, 380, f"{limit*fraction:g}", 19, DUST, align="center")
            d.line(xc, 394, xc, 787, LINE, 1)
        for j, e in enumerate(LEVELS):
            y = 421 + 56 * j
            if i == 0:
                d.text(M, y + 7, NAMES[j], 23, WHITE, True, width=151)
                if j == 6:
                    d.line(M, y - 29, W - M, y - 29, LINE, 1)
            values = [error(r) for r in group(rows, cases, e) if error(r) is not None]
            for k, v in enumerate(sorted(values)):
                d.dot(x + 202 * v / limit, y + [-7, 0, 7][k % 3], 4, [MINT, AMBER][i])
            d.text(x + 289, y + 8, val(values), 24, WHITE, True, "right", 75)
    clause(
        d, 841, "Takeoff measures sideways distance from the centerline at 50 ft.", MINT
    )
    clause(
        d,
        884,
        "Landing measures distance along the runway from the 150 m target.",
        AMBER,
    )
    clause(
        d, 927, "Each row contains 12 flights per task. The axes use different scales."
    )
    foot(d)
    d.c.showPage()


def third(d, rows):
    d.page(3)
    d.title("What did the pilot", "know at the start?")
    clause(d, 277, "Mean absolute touchdown error in m, across both core winds.")
    for i, (a, b) in enumerate(
        [
            ("P1", "Mission, controls and instrument definitions"),
            ("P2", "P1 plus numerical scoring criteria"),
            ("P3", "P2 plus trim, turn and flare guidance"),
        ]
    ):
        d.text(M, 338 + 42 * i, a, 26, [SUB, MINT, AMBER][i], True)
        d.text(119, 338 + 42 * i, b, 25, WHITE, width=690)
    matrix(
        d,
        rows,
        ["P1", "P2", "P3"],
        [383, 587, 790],
        lambda e: [val([error(r) for r in group(rows, "CD", e, p)]) for p in (1, 2, 3)],
        485,
        [SUB, MINT, AMBER],
    )
    clause(
        d,
        885,
        "Four flights per mean. Each wind and prompt combination ran twice.",
    )
    clause(d, 929, "These observations are too sparse to establish a ranking.")
    foot(d)
    d.c.showPage()


def matrix(d, rows, headers, xs, line, y, colors):
    d.label(M, y, "Setting")
    for x, s, color in zip(xs, headers, colors):
        d.label(x, y, s, color, align="right")
    for i, e in enumerate(LEVELS):
        py = y + 50 + i * 50
        d.line(M, py - 35, W - M, py - 35, LINE if i in (0, 6) else GRID, 1.4)
        d.text(M, py, NAMES[i], 25, WHITE, True, width=177)
        for x, s, col in zip(xs, line(e), colors):
            d.text(
                x,
                py,
                s,
                25 if len(xs) > 4 else 28,
                col,
                True,
                "right",
                85 if len(xs) > 4 else 116,
            )


def fourth(d, rows):
    d.page(4)
    d.title("What changed in", "a crosswind?")
    clause(d, 280, "P2 only. E3 averages two flights. W3 and E6 each show one flight.")
    clause(d, 324, "E and W show where the wind blows. The number is speed in m/s.")
    d.text(352, 405, "Takeoff", 27, MINT, True, "center")
    d.text(670, 405, "Landing", 27, AMBER, True, "center")

    def line(e):
        ret = []
        for c in "BEGDFH":
            cells = group(rows, c, e, 2)
            ret.append(val([error(r) for r in cells]))
        return ret

    matrix(
        d,
        rows,
        ["E3", "W3", "E6", "E3", "W3", "E6"],
        [298, 390, 480, 606, 706, 805],
        line,
        455,
        [MINT] * 3 + [AMBER] * 3,
    )
    clause(
        d,
        865,
        "Absolute errors in m. Compare E3 with W3 for direction or E6 for speed.",
    )
    clause(
        d, 914, "Fixed servos tracked the commands. Simulation paused for inference."
    )
    foot(d)
    d.c.showPage()


def make(src, out):
    rows = json.loads(src.read_text())["flights"]
    if len(rows) != 196 or any(
        len(group(rows, "ABCD", e)) != 24 or len(group(rows, "EFGH", e)) != 4
        for e in LEVELS
    ):
        raise ValueError("Expected the verified full campaign")
    out.mkdir(exist_ok=True, parents=True)
    path = out / "Astra-Reasoning.pdf"
    d = art.Draw(path)
    d.c.setTitle("Astra Flight Control | Reasoning and wind")
    d.c.setSubject(
        "Instrument-only simulation benchmark across six listed settings and one supplemental request"
    )
    d.c.setCreator("Astra Flight Control | report_compare.py")
    for page in [first, second, third, fourth]:
        page(d, rows)
    d.c.save()
    with fitz.open(path) as doc:
        for i, name in [(0, "Cover"), (1, "Results")]:
            doc[i].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).save(
                out / f"Astra-Reasoning-{name}.png"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "replay.json")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    make(args.input, args.out)
