"""Render the two recorded example flights, a cohort comparison and a cover.

Run with Python 3.12, jsbsim 1.3.3, Pillow, and FFmpeg with libx264.
The optional Inter fonts are resolved through fontconfig or --fonts.
"""

import argparse
from functools import lru_cache
import json
from math import sin, cos, radians, floor, ceil, pi
from pathlib import Path
from statistics import mean
import subprocess
import sys
import shutil

from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900
SS = 2
FPS = 24
NAVY, WHITE, MUTED, MINT, GOLD, PALE = (
    "#071720",
    "#F4F8F9",
    "#9EB3BE",
    "#65F7CD",
    "#FFBE57",
    "#D9E9EF",
)
RULE = "#2D4350"
STEEL = "#17303D"
FONTS = {}
ROOT = Path(__file__).resolve().parent.parent
DURATION = 38


def setup_fonts(folder):
    for key, name, filename, fallback in [
        ("b", "Inter:style=Bold", "Inter_700Bold.ttf", "DejaVuSans-Bold.ttf"),
        ("r", "Inter:style=Regular", "Inter_400Regular.ttf", "DejaVuSans.ttf"),
        ("m", "DejaVu Sans Mono", "DejaVuSansMono.ttf", "DejaVuSansMono.ttf"),
    ]:
        if folder and (folder / filename).exists():
            FONTS[key] = str(folder / filename)
        elif shutil.which("fc-match"):
            FONTS[key] = subprocess.check_output(["fc-match", "-f", "%{file}", name], text=True)
        else:
            FONTS[key] = fallback


@lru_cache(maxsize=None)
def font(key, size):
    return ImageFont.truetype(FONTS[key], size)


def text(d, x, y, s, z, color=WHITE, f="r", align="l", maxw=None):
    s = str(s)
    while maxw and font(f, z).getlength(s) > maxw:
        z -= 1
    d.text((x, y), s, font=font(f, z), fill=color, anchor=align + "m")


def sat(t):
    return min(1, max(0, t))


def ease(t):
    u = sat(t)
    return u * u * (3 - 2 * u)


def line(d, a, b, color=RULE, w=1):
    d.line([a, b], fill=color, width=w)


def dot(d, x, y, r, fill):
    d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def rgb(hexcode):
    return tuple(bytes.fromhex(hexcode[1:]))


def mat(v, rows):
    x, y, z = v
    return tuple(x * a + y * b + z * c for a, b, c in rows)


def body_matrix(h, p, r):
    h, p, r = [radians(v) for v in [h, p, r]]
    ch, sh, cp, sp, cr, sr = cos(h), sin(h), cos(p), sin(p), cos(r), sin(r)
    return (
        (ch * cr + sh * sp * sr, sh * cp, ch * sr - sh * sp * cr),
        (-sh * cr + ch * sp * sr, ch * cp, -sh * sr - ch * sp * cr),
        (-cp * sr, sp, cp * cr),
    )


def build_mesh():
    # Meter-scale illustrative high-wing geometry in body axes (right, forward, up).
    faces = []
    rods = []

    def face(v, col, cull=0):
        faces.append((v, rgb(col), cull))

    def rod(a, b, c, w):
        rods.append(([a, b], rgb(c), w))

    def shell(rings, colors, sign=-1):
        for j, (r1, r2) in enumerate(zip(rings, rings[1:])):
            for i in range(len(r1)):
                face([r1[i - 1], r1[i], r2[i], r2[i - 1]], colors(j, i), sign)
        face(rings[0], colors(0, 0))
        face(rings[-1], colors(len(rings) - 2, 0))

    ink = "#193848"
    snow = "#F7FAF5"
    cold = "#C4D9DB"
    gold = "#FFB94D"
    teal = "#006F75"
    # Fuselage, glazing, engine cowling and tapered tail.
    profile = [
        (-5.38, 0.05, 0.5, 0.62),
        (-4.73, 0.13, 0.36, 0.64),
        (-3.2, 0.24, 0.14, 0.65),
        (-1.8, 0.4, -0.17, 0.75),
        (-1.04, 0.54, -0.39, 0.89),
        (-0.6, 0.59, -0.45, 0.92),
        (0.16, 0.59, -0.47, 0.91),
        (0.66, 0.56, -0.47, 0.79),
        (1.25, 0.51, -0.43, 0.41),
        (1.83, 0.46, -0.4, 0.36),
        (2.27, 0.41, -0.35, 0.29),
        (2.42, 0.29, -0.25, 0.23),
    ]
    rows = []
    for y, b, lo, hi in profile:
        rows.append(
            [
                (b * k, y, lo + (hi - lo) * z)
                for k, z in [
                    (0, 0),
                    (0.73, 0.025),
                    (0.95, 0.17),
                    (0.99, 0.31),
                    (1, 0.4),
                    (0.99, 0.49),
                    (0.92, 0.87),
                    (0.66, 0.99),
                    (-0.66, 0.99),
                    (-0.92, 0.87),
                    (-0.99, 0.49),
                    (-1, 0.4),
                    (-0.99, 0.31),
                    (-0.95, 0.17),
                    (-0.73, 0.025),
                ]
            ]
        )

    def livery(j, i):
        if j in (3, 4, 5, 6, 7) and (i in (6, 10) or (j == 7 and i in (7, 8, 9))):
            return "#235266" if j != 7 else "#37768B"
        if i in (4, 12):
            return gold
        if i in (3, 13):
            return teal
        return [
            ink,
            cold,
            "#AFCBCD",
            teal,
            gold,
            "#E2EDEE",
            "#D4E2E2",
            snow,
            snow,
            snow,
            "#E4EFEA",
            "#BDD3DD",
            gold,
            teal,
            cold,
        ][i]

    shell(rows, livery)
    for i in (-1, 1):
        for q in (4, 5, 7):
            a = rows[q][5 if i == 1 else 10]
            b = rows[q][6 if i == 1 else 9]
            rod(a, b, snow, 0.055)
        rod((0, 1.26, 0.416), (0, 0.66, 0.80), snow, 0.055)
        # Dihedral, wing taper, tips and control surfaces.
        wings = []
        for off in [0, 0.55, 1.3, 2.1, 2.9, 3.6, 4.22, 4.8, 5.08, 5.32, 5.5]:
            x = i * off
            y = 0.89 - max(0, off - 3.1) * 0.14
            z = 0.91 + 0.032 * off
            back = -0.73 + max(0, off - 4) * 0.09
            wings.append(
                [
                    (x, y, z),
                    (x, y - 0.085, z + 0.087),
                    (x, y - 0.48, z + 0.11),
                    (x, back + 0.24, z + 0.03),
                    (x, back, z),
                    (x, back + 0.4, z - 0.034),
                    (x, y - 0.27, z - 0.079),
                ]
            )

        def wingcolor(j, k):
            if j == 9:
                return gold
            if j == 8:
                return teal
            if j == 7:
                return ink
            return ["#9EB8C3", snow, snow, "#E8F4F3", "#C4DADA", "#B3CBD1", "#92B3BE"][k]

        shell(wings, wingcolor, i)
        for w1, w2 in zip(wings, wings[1:]):
            rod(w1[3], w2[3], "#899EA9", 0.016)
        rod((i * 0.53, 0.32, -0.32), (i * 3.25, 0.21, 0.98), cold, 0.07)
        rod((i * 0.5, -0.30, -0.29), (i * 1.20, -0.43, -1.1), snow, 0.109)
        # Horizontal stabilizers and rudder.
        face(
            [(0, -5.24, 0.64), (i * 1.69, -5.21, 0.69), (i * 1.7, -4.65, 0.69), (0, -4.01, 0.64)],
            cold,
        )
        face(
            [(0, -5.06, 0.66), (i * 1.69, -5.04, 0.70), (i * 1.7, -4.65, 0.70), (0, -4.01, 0.66)],
            snow,
        )
        face(
            [
                (i * 1.5, -5.21, 0.71),
                (i * 1.70, -5.21, 0.71),
                (i * 1.7, -4.65, 0.71),
                (i * 1.5, -4.58, 0.71),
            ],
            gold,
        )
        x = i * 0.046
        face([(x, -5.35, 0.56), (x, -5.72, 1.75), (x, -5.18, 1.75), (x, -4.05, 0.56)], snow)
        face([(x, -5.68, 1.57), (x, -5.72, 1.76), (x, -5.18, 1.76), (x, -5.02, 1.57)], gold)
        face([(x, -5.64, 1.42), (x, -5.68, 1.57), (x, -5.02, 1.57), (x, -4.88, 1.42)], teal)
        rod((x, -5.10, 0.56), (x, -5.54, 1.72), cold, 0.025)
    rod((0, 1.71, -0.28), (0, 1.72, -1.10), cold, 0.10)
    for x, y in [(1.2, -0.43), (-1.2, -0.43), (0, 1.72)]:

        def wheel(x, y, r, xoff):
            return [
                (x + xoff, y + r * sin(i * pi / 9), -1.11 + r * cos(i * pi / 9)) for i in range(18)
            ]

        shell([wheel(x, y, 0.207, -0.09), wheel(x, y, 0.207, 0.09)], lambda j, i: "#142533")
        for sign in [-1, 1]:
            face(wheel(x, y, 0.11, sign * 0.098), "#82969D")
    shell(
        [
            [(cos(i * pi / 6) * b, y, sin(i * pi / 6) * b) for i in range(12)]
            for b, y in [(0.176, 2.41), (0.15, 2.56), (0.03, 2.78)]
        ],
        lambda j, i: gold,
    )
    return faces, rods


MESH = build_mesh()


def camera(az, el):
    a, b = radians(az), radians(el)
    return (
        (cos(a), -sin(a), 0),
        (-sin(a) * sin(b), -cos(a) * sin(b), -cos(b)),
        (sin(a) * cos(b), cos(a) * cos(b), -sin(b)),
    )


def scene(s, history, az, el, scale, cx, cy, sw=1170, sh=812):
    # True orthographic projection. All terrain is illustrative and has no bearing on JSBSim.
    u, v, z = camera(az, el)
    center = (s["E"], s["N"], s["H"])
    cx *= SS
    cy *= SS
    sw *= SS
    sh *= SS
    scale *= SS
    image = Image.new("RGB", (sw, sh), "#15383E")
    d = ImageDraw.Draw(image)
    x0 = cx - scale * sum(a * b for a, b in zip(u, center))
    y0 = cy - scale * sum(a * b for a, b in zip(v, center))

    def world(x, y, h=0):
        return (x0 + scale * (u[0] * x + u[1] * y), y0 + scale * (v[0] * x + v[1] * y + v[2] * h))

    def ground(x, y, x2, y2, col):
        d.polygon([world(x, y), world(x2, y), world(x2, y2), world(x, y2)], col)

    def path(pts, col, k):
        d.line([world(*p) for p in pts], col, k, joint="curve")

    # Ground bounds found by backprojection through the viewport.
    def back(x, y):
        i = (x - x0) / scale
        j = (y - y0) / scale
        det = u[0] * v[1] - u[1] * v[0]
        return (v[1] * i - u[1] * j) / det, (u[0] * j - v[0] * i) / det

    xyz = [back(x, y) for x in (0, sw) for y in (0, sh)]
    left, right, lo, hi = (
        min(x for x, y in xyz) - 1,
        max(x for x, y in xyz) + 1,
        min(y for x, y in xyz) - 1,
        max(y for x, y in xyz) + 1,
    )

    def ticks(a, b, k):
        return range(floor(a / k) * k, ceil(b / k) * k + 1, k)

    field = ["#14353A", "#16383C", "#193C40", "#18373D", "#15343B", "#18393F"]
    for x in ticks(left, right, 40):
        for y in ticks(lo, hi, 60):
            ground(x, y, x + 40, y + 60, field[((x * 7 + y * 29) // 20 + (x * y) // 2400) % 6])
    for x in ticks(left, right, 10):
        path([(x, lo), (x, hi)], "#21434A", 2 if x % 50 else 3)
    for y in ticks(lo, hi, 10):
        path([(left, y), (right, y)], "#21434A", 2 if y % 50 else 3)
    for x in ticks(left, right, 50):
        for y in ticks(lo, hi, 50):
            path([(x - 1, y), (x + 1, y)], "#42666C", 2)
            path([(x, y - 1), (x, y + 1)], "#42666C", 2)
    if hi > 0 and right > -28 and left < 28:
        ground(-25, -1, 25, 1201, "#20363F")
        ground(-22.5, 0, 22.5, 1200, "#364D59")
        for x in [-22, -11, 11, 22]:
            path([(x, 0), (x, 1200)], "#3A5462", 3)
        for sign in (-1, 1):
            ground(sign * 22.3, 0, sign * 22, 1200, "#9BB2BC")
            for x in range(3, 20, 3):
                ground(sign * x, 1, sign * (x + 1.6), 19, "#AAC2CB")
            for n in ticks(max(0, lo), min(1200, hi), 30):
                ax, ay = world(sign * 23, n)
                dot(d, ax, ay, 0.09 * scale, "#FFF6BC")
            ground(10 * sign, 143, 14 * sign, 157, "#D4DFDE")
        for y in range(30, 1200, 40):
            if lo - 27 < y < hi + 27:
                ground(-0.24, y, 0.24, y + 21, "#DFE7E5")
        # Northbound runway identifiers drawn in world space.
        for x0num, digit in [(-2.8, "3"), (2.8, "6")]:
            for j in (0, 4, 8):
                ground(x0num - 1.7, 21 + j, x0num + 1.7, 21 + j + 0.73, "#CBD9DD")
            ground(x0num + 1, 21, x0num + 1.72, 21 + (8.6 if digit == "3" else 4), "#CBD9DD")
            if digit == "6":
                ground(x0num - 1.7, 21, x0num - 1, 29.6, "#CBD9DD")
    # Put a shadow directly beneath the aircraft with a small sun offset.
    rot = body_matrix(s["hdg"], s["pitch"], s["roll"])

    def shade(x, y):
        a, b, c = mat((x, y, 0), rot)
        return world(s["E"] + a - 0.18 * s["H"], s["N"] + b + 0.08 * s["H"])

    shadow = "#112631" if s["H"] < 6 else "#102B34"
    d.polygon(
        [
            shade(x, y)
            for x, y in [
                (-0.26, 2.6),
                (0.52, 1.7),
                (0.55, 0.95),
                (5.5, 0.54),
                (5.5, -0.6),
                (0.56, -0.75),
                (0.16, -4.1),
                (1.74, -4.63),
                (1.74, -5.2),
                (0.13, -5.2),
                (0, -5.52),
                (-0.13, -5.2),
                (-1.74, -5.2),
                (-1.74, -4.63),
                (-0.16, -4.1),
                (-0.56, -0.75),
                (-5.5, -0.60),
                (-5.5, 0.54),
                (-0.55, 0.95),
                (-0.52, 1.7),
            ]
        ],
        shadow,
    )
    if len(history) > 1:
        path(history, "#286F72", 11)
        path(history, MINT, 5)
    draw_aircraft(image, d, s, rot, (u, v, z), cx, cy, scale)
    return image.resize((sw // SS, sh // SS), Image.Resampling.BILINEAR)


def draw_aircraft(image, d, s, rot, cam, cx, cy, scale):
    # Painter's algorithm on the small schematic aircraft mesh.
    @lru_cache(maxsize=None)
    def project(pt):
        x, y, z = mat(mat(pt, rot), cam)
        return (cx + x * scale, cy + y * scale, z)

    layers = []
    for faces, k in zip(MESH, [0, 1]):
        for geom, c, *width in faces:
            pts = [project(p) for p in geom]
            if not k and width[0]:
                (x, y, _), (xx, yy, _), (xxx, yyy, _) = pts[:3]
                if width[0] * ((xx - x) * (yyy - y) - (yy - y) * (xxx - x)) > 0:
                    continue
            depth = sum(p[2] for p in pts) / len(pts)
            layers.append(
                (
                    depth - 0.04 * k,
                    [(x, y) for x, y, z in pts],
                    c,
                    0 if not k else max(1, round(width[0] * scale)),
                )
            )
    # Illustrative propeller blur, independent of the engine speed.
    for i in range(64):
        pts = [
            project((0.933 * cos(a), 2.48, 0.933 * sin(a)))
            for a in (pi * i / 32, pi * (i + 1) / 32)
        ]
        layers.append(
            (pts[0][2], [(x, y) for x, y, z in pts], (88, 123, 132), max(1, round(scale * 0.016)))
        )
    for _, pts, c, w in sorted(layers, key=lambda p: p[0], reverse=True):
        if w:
            d.line(pts, c, w)
        else:
            d.polygon(pts, c)


@lru_cache(maxsize=5)
def mask(w, h, mode):
    if mode == "edge":
        vals = [round(255 * (0.96 - 0.96 * ease((x / w - 0.28) / 0.42))) for x in range(w)]
        return Image.frombytes("L", (w, 1), bytes(vals)).resize((w, h))
    vals = [
        int(255 * max(0.87 * (1 - ease((y - 60) / 165)), 0.42 * ease((y - h + 150) / 150)))
        for y in range(h)
    ]
    return Image.frombytes("L", (1, h), bytes(vals)).resize((w, h))


def draw_mark(d, x, y, s=1):
    for i, col in enumerate((MINT, WHITE, WHITE)):
        k = x + 13 * s * i
        d.polygon(
            [
                (k, y + 12 * s),
                (k + 10 * s, y - 12 * s),
                (k + 19 * s, y - 12 * s),
                (k + 9 * s, y + 12 * s),
            ],
            fill=col,
        )


def bar(d, extra):
    draw_mark(d, 48, 40)
    text(d, 110, 40, "Astra Flight Control", 28, WHITE, "b", maxw=308)
    text(d, 430, 40, "JSBSim   /   Cessna 172P", 23, MUTED, maxw=320)
    text(d, 1550, 40, extra, 23, PALE, "m", "r", maxw=760)
    line(d, (0, 79), (1600, 79))


def extract(root, n):
    sys.path.insert(0, str(root))
    from analysis.compare import inspect

    rows = []
    both = {}
    for c in "ABCD":
        for p in (1, 2, 3):
            for i in range(1, n + 1):
                name = f"{c}{p}_{i}"
                data = json.loads((root / "flights" / (name + ".json")).read_text())
                row, commands, trace = inspect(data, c, p, i)
                rows.append(row)
                if name in ("B3_1", "D3_1"):
                    both[c] = (row, commands, trace)
    return both, rows


def get_state(dataset, t):
    r, a, x = dataset
    tick = min(len(x) - 1, max(0, round(t * 120)))
    s = x[tick]
    hist = [(k["E"], k["N"], k["H"]) for k in x[max(0, tick - 350) : tick + 1 : 5]]
    hist.append((s["E"], s["N"], s["H"]))
    return s, hist, tick


def cover(both, n, at=None):
    t = 9.9 if at is None else 8.6 + at * 0.75
    s, hist, tick = get_state(both["D"], t)
    u = 0.5 if at is None else ease(at / 3.5)
    img = scene(s, hist, 37 - (t - 10) * 3.7, 60, 76 + u * 5, 1175 + u * 36, 400, 1600, 900)
    img.paste(NAVY, (0, 0, W, H), mask(W, H, "edge"))
    d = ImageDraw.Draw(img)
    draw_mark(d, 79, 84, 1.35)
    text(d, 167, 84, "JSBSIM   /   CESSNA 172P", 24, PALE, "m")
    text(d, 76, 231, "Astra Flight", 110, WHITE, "b", maxw=740)
    text(d, 76, 349, "Control", 110, MINT, "b", maxw=740)
    if at is None:
        sub1, sub2 = "Can a language model land", "in a crosswind?"
    else:
        sub1, sub2 = "Can a language model land", "without camera images?"
    text(d, 82, 497, sub1, 44, WHITE, "r", maxw=680)
    text(d, 82, 553, sub2, 44, WHITE, "r", maxw=680)
    line(d, (82, 678), (712, 678), "#40545E", 2)
    text(
        d, 82, 734, f"{n} flights   /   3 prompt levels   /   2 wind cases", 29, GOLD, "b", maxw=735
    )
    text(d, 82, 805, "GPT-6.3 Astra  ·  Low reasoning  ·  Lockstep", 25, PALE, "r", maxw=730)
    text(d, 1518, 805, "SIMULATION  /  D3_1", 21, PALE, "m", "r")
    return img


def map_box(img, trace, landing, tick):
    # The map uses a uniform projection with east down and north right.
    w, h = 414, 208
    m = Image.new("RGB", (w * 2, h * 2), "#0F2631")
    d = ImageDraw.Draw(m)

    def p(x, y):
        if landing:
            return (round((20 + (y + 859) * 0.331) * 2), round((180 + x * 0.331) * 2))
        return (round((18 + y * 0.81) * 2), round((116 + x * 0.81) * 2))

    ext = 100 if landing else 50
    for i in range(-10, 11):
        line(d, p(-1000, i * ext), p(1000, i * ext), "#193644", 2)
        line(d, p(i * ext, -1000), p(i * ext, 1000), "#193644", 2)
    d.rectangle([p(-22.5, 0), p(22.5, 1200)], fill="#506774")
    for y in range(0, 600, 40):
        line(d, p(0, y), p(0, y + 21), "#E9F5FA", 2)
    if landing:
        line(d, p(-31, 150), p(31, 150), GOLD, 4)
    coords = [p(k["E"], k["N"]) for k in trace[0 : tick + 1 : 8]]
    state = trace[tick]
    here = p(state["E"], state["N"])
    d.line(coords + [here], MINT, 6, joint="curve")
    for i in range(0, tick, 240):
        dot(d, *p(trace[i]["E"], trace[i]["N"]), 5, MINT)
    a = radians(state["hdg"])

    def rot(x, y):
        return (here[0] + cos(a) * x - sin(a) * y, here[1] + sin(a) * x + cos(a) * y)

    d.polygon(
        [rot(23, 0), rot(-18, -13), rot(-12, 0), rot(-18, 13)], fill=WHITE, outline=NAVY, width=2
    )
    img.paste(m.resize((w, h), Image.Resampling.LANCZOS), (1150, 112))
    d = ImageDraw.Draw(img)
    if landing:
        text(d, 1416, 145, "NORTH", 16, MUTED, "m")
        line(d, (1480, 145), (1531, 145), MUTED, 2)
        d.polygon([(1534, 145), (1521, 139), (1521, 151)], MUTED)
        text(d, 1531, 188, "EAST", 16, GOLD, "m", "r")
        line(d, (1542, 176), (1542, 214), GOLD, 2)
        d.polygon([(1542, 222), (1536, 210), (1548, 210)], GOLD)
    else:
        text(d, 1170, 145, "GROUND TRACK", 17, MUTED, "m")
        text(d, 1520, 145, "N", 18, MUTED, "m", "r")
        line(d, (1526, 145), (1546, 145), MUTED, 2)
        d.polygon([(1550, 145), (1540, 140), (1540, 150)], MUTED)


def readout(d, x, y, title, value, unit="", color=WHITE, z=38, w=178):
    text(d, x, y, title, 19, MUTED, "r", maxw=w)
    text(d, x, y + 39, str(value) + (" " + unit if unit else ""), z, color, "b", maxw=w)


def controls(img, r, a, x, s, tick, landing):
    d = ImageDraw.Draw(img)
    map_box(img, x, landing, tick)
    t = s["t"]
    text(d, 1150, 356, "AIRCRAFT STATE", 20, MINT, "m")
    text(d, 1564, 356, f"{t:05.2f} s", 22, WHITE, "m", "r")
    readout(d, 1150, 397, "Height AGL", f'{s["H"]:.1f}', "m")
    readout(d, 1374, 397, "Airspeed", f'{s["CAS"]:.1f}', "kt")
    readout(d, 1150, 486, "Bank", f'{s["roll"]:+.1f}°')
    readout(d, 1374, 486, "Pitch", f'{s["pitch"]:+.1f}°')
    line(d, (1150, 566), (1564, 566), RULE, 2)
    cmd = a[min(len(a) - 1, tick // 240)]
    p, b, T, g = cmd["u"]
    text(d, 1150, 603, "ASTRA COMMAND", 20, GOLD, "m")
    text(d, 1564, 603, f"#{tick//240+1:02d}", 22, GOLD, "m", "r")
    d.rectangle((1151, 626, 1564, 629), fill=RULE)
    d.rectangle((1151, 626, 1151 + round(413 * (t % 2) / 2), 629), fill=GOLD)

    def deg(n):
        return f"{n:g}°"

    for y, key, value in [
        (659, "Target pitch / bank", f"{deg(p)}   /   {deg(b)}"),
        (705, "Throttle", f"{T*100:g}%"),
        (751, "Ground heading", deg(g) if s["WOW"] else "Airborne"),
    ]:
        text(d, 1150, y, key, 20, MUTED, maxw=193)
        text(d, 1564, y, value, 24, GOLD, "b", "r", maxw=203)


def replay(both, landing, tvid, clip_len):
    case = "D" if landing else "B"
    r, a, x = both[case]
    t = min(r["t_end"], r["t_end"] * tvid / (clip_len - 0.85))
    s, hist, tick = get_state(both[case], t)
    t = s["t"]
    if landing:
        # A rotating aerial camera tracks the bank, then eases into a fixed final view.
        q = ease((t - 16) / 9)
        az = (128 - 9.0 * t + 13 * sin(t * 0.34)) * (1 - q) - 43 * q
        el = 53 - 31 * q + 8 * sin(pi * ease(t / 18))
        scale = 47 - 11 * q
        cx, cy = 533, 349 - 53 * q
        if t < 20:
            title = "180° left turn"
            caption = "Astra sets pitch, bank and throttle. Fixed servos follow its targets."
        elif t < r["t_event"]:
            title = "Final approach"
            caption = "The aim point is 150 m beyond the runway threshold."
        else:
            title = "Touchdown"
            caption = f'Longitudinal error {r["abs_aim_error"]:.2f} m   /   Sink rate {r["sink"]:.2f} m/s   /   Rollout {r["rollout_s"]:.0f} s'
    else:
        az = -53 + 18 * ease(t / 23)
        el = 24 + 4 * ease(t / 16)
        scale = 46 - 15 * ease((t - 11) / 12)
        cx, cy = 499, 380 - 89 * ease((t - 15) / 8)
        title = "Crosswind takeoff" if t < r["t_event"] else "Climb to 50 ft"
        if t < 9:
            caption = "Every flight starts in a fresh session with one prompt."
        elif t < r["t_event"]:
            caption = "The simulator waits for Astra, then advances two seconds."
        else:
            caption = (
                f'Liftoff at {r["event_CAS"]:.1f} kt   /   Ground roll {r["ground_roll"]:.0f} m'
            )
    img = Image.new("RGB", (W, H), NAVY)
    air = scene(s, hist, az, el, scale, cx, cy, 1114, 705)
    air.paste(NAVY, (0, 0, 1114, 705), mask(1114, 705, "top"))
    img.paste(air, (0, 80))
    controls(img, r, a, x, s, tick, landing)
    d = ImageDraw.Draw(img)
    bar(d, f"REPLAY   /   {case}3_1    ·    P3    ·    3 m/s EASTWARD")
    text(d, 48, 150, title, 52, WHITE, "b", maxw=795)
    text(d, 49, 208, "LEFT-HAND APPROACH" if landing else "RUNWAY 36", 20, MINT, "m")
    badge = (
        "PASS"
        if tick == len(x) - 1 and r["result"] == "pass"
        else "ON WHEELS" if s["WOW"] else "AIRBORNE"
    )
    text(d, 1068, 151, badge, 22, WHITE, "m", "r")
    text(d, 1068, 739, "SIMULATED TIME", 18, PALE, "m", "r")
    text(d, 49, 739, f'{r["t_end"]/(clip_len-.85):.1f}×  REPLAY', 20, WHITE, "m")
    d.rectangle((0, 784, 1600, 787), fill=RULE)
    d.rectangle((0, 784, round(1600 * t / r["t_end"]), 787), fill=MINT)
    text(d, 48, 842, caption, 33, WHITE, "r", maxw=1490)
    return img


def matrix(rows, tsec):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    n = len(rows)
    passed = sum(q["result"] == "pass" for q in rows)
    bar(d, "RESULTS    /    GPT-6.3 ASTRA    ·    LOW")
    text(d, 72, 163, f"{passed} of {n} flights passed", 65, WHITE, "b", maxw=1400)
    text(d, 74, 238, "Mean absolute error in meters. Lower is better.", 32, MUTED)
    cols = (680, 1020, 1360)
    for p, x in enumerate(cols, 1):
        text(d, x, 305, "P" + str(p), 23, MINT, "m", "m")
        text(
            d,
            x,
            350,
            ("Mission", "+ Scoring rules", "+ Flight guidance")[p - 1],
            29,
            WHITE,
            "b",
            "m",
            maxw=310,
        )
    text(d, 74, 346, "SCENARIO", 22, MUTED, "m")
    for i, c in enumerate("ABCD"):
        y = 431 + 93 * i
        line(d, (73, y - 47), (1526, y - 47), RULE, 2)
        if i % 2 == 0:
            d.rectangle((70, y - 43, 1526, y + 43), "#0C222D")
        text(d, 89, y, "Takeoff" if i < 2 else "Landing", 32, WHITE, "b")
        text(d, 305, y, "Calm" if i % 2 == 0 else "3 m/s wind", 26, PALE)
        key = "takeoff_error" if i < 2 else "abs_aim_error"
        for p, x in enumerate(cols, 1):
            selection = [
                r for r in rows if r["case"] == c and r["info"] == p and r[key] is not None
            ]
            value = mean(r[key] for r in selection) if selection else None
            if value is not None:
                Y = 130
                maxval = max(
                    [
                        q[k]
                        for q in rows
                        for k in ["abs_aim_error", "takeoff_error"]
                        if q[k] is not None
                    ]
                )
                width = round(Y * value / max(maxval, 1e-8) * ease((tsec - p * 0.07) / 0.52))
                d.rectangle((x - 122, y - 8, x - 122 + Y, y + 8), fill=STEEL)
                d.rectangle((x - 122, y - 8, x - 122 + width, y + 8), fill=GOLD if i >= 2 else MINT)
            text(
                d,
                x + 142,
                y,
                f"{value:.2f}" if value is not None else "—",
                33,
                WHITE,
                "b",
                "r",
                maxw=104,
            )
    line(d, (73, 757), (1526, 757), RULE, 2)
    text(d, 75, 817, "Takeoff", 25, MINT, "b")
    text(d, 198, 817, "Centerline offset at 50 ft AGL", 26, PALE, maxw=515)
    text(d, 809, 817, "Landing", 25, GOLD, "b")
    text(d, 950, 817, "Longitudinal distance from the aim point", 26, PALE, maxw=590)
    return img


def dispersion(rows, tsec):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    land = [r for r in rows if r["case"] in "CD" and r["event_N"] is not None]
    bar(d, f"TOUCHDOWN    /    {len(land)} RECORDED CONTACTS")
    text(d, 72, 163, "Where did each flight touch down?", 61, WHITE, "b", maxw=1445)
    text(d, 76, 242, "Distance along the runway from the 150 m aim point", 30, PALE, maxw=920)
    for i, (x, col, label) in enumerate([(1070, MINT, "Calm"), (1260, GOLD, "3 m/s wind")]):
        dot(d, x, 242, 9, col)
        text(d, x + 24, 242, label, 27, PALE)
    maxdiff = max(abs(q["event_N"] - 150) for q in land)
    increment = max(5, ceil(maxdiff / 20) * 5)
    center = 827
    units = 492 / (increment * 4)
    for i in range(-4, 5):
        x = center + i * 123
        text(
            d,
            x,
            325,
            "Target" if i == 0 else f"{increment*i:+} m",
            20,
            MINT if i == 0 else MUTED,
            "m",
            "m",
        )
        line(d, (x, 355), (x, 744), ("#44766F" if i == 0 else RULE), 3 if i == 0 else 1)
    text(d, 1523, 325, "MEAN ABS.", 20, MUTED, "m", "r")
    for p in (1, 2, 3):
        y = 416 + (p - 1) * 130
        text(d, 72, y - 17, "P" + str(p), 32, WHITE, "b")
        text(d, 72, y + 21, ["Mission", "+ Rules", "+ Guidance"][p - 1], 23, MUTED)
        selection = [r for r in land if r["info"] == p]
        avg = mean(r["abs_aim_error"] for r in selection)
        text(d, 1526, y, f"{avg:.2f} m", 32, WHITE, "b", "r", maxw=166)
        line(d, (316, y), (1336, y), RULE)
        for i, c in enumerate("CD"):
            chosen = [r for r in selection if r["case"] == c]
            # Trial order runs from top to bottom within each color band.
            for j, r in enumerate(chosen):
                x = center + (r["event_N"] - 150) * units
                v = sat((tsec - 0.084 * (p - 1) - 0.04 * j) / 0.23)
                if v > 0:
                    yy = y + (1 if i else -1) * (
                        10 + (j if i else len(chosen) - 1 - j) * (41 / max(1, len(chosen) - 1))
                    )
                    dot(d, x, yy, round(v * 6), NAVY)
                    dot(d, x, yy, round(v * 4.5), GOLD if i else MINT)
    line(d, (73, 777), (1525, 777), RULE, 2)
    text(d, 75, 831, "Short of target", 24, MUTED, "r")
    text(d, 814, 831, "JSBSim   /   Simulation only", 24, PALE, "m", "m")
    text(d, 1524, 831, "Beyond target", 24, MUTED, "r", "r")
    return img


def frame(both, rows, t):
    if t < 3.5:
        return cover(both, len(rows), t)
    if t < 11:
        return replay(both, False, t - 3.5, 7.5)
    if t < 26:
        return replay(both, True, t - 11, 15)
    if t < 32:
        return matrix(rows, t - 26)
    return dispersion(rows, t - 32)


def encode(both, rows, output):
    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{W}x{H}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709,format=yuv420p",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-maxrate",
        "2500k",
        "-bufsize",
        "4000k",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=Astra Flight Control | JSBSim replay",
        str(output),
    ]
    last = None
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(FPS * DURATION):
            t = i / FPS
            if i % (FPS * 5) == 0:
                print(f"Rendering second {t:.0f}", flush=True)
            static = 10.2 < t < 11 or 25.2 < t < 26 or 27 < t < 32 or 33 < t
            if not static or last is None:
                last = frame(both, rows, t).tobytes()
            proc.stdin.write(last)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=ROOT / "demo/low")
    parser.add_argument("--fonts", type=Path)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    setup_fonts(args.fonts)
    args.out.mkdir(parents=True, exist_ok=True)
    both, rows = extract(args.root, args.repeats)
    print(f"Verified {len(rows)} flights", flush=True)
    cover(both, len(rows)).save(args.out / "Astra-Flight-Control.png", optimize=True)
    if args.preview:
        for t in [1, 7, 10, 14, 17, 22, 25, 30, 36]:
            frame(both, rows, t).save(args.out / f"frame-{t:02}.png")
    else:
        encode(both, rows, args.out / "Astra-Flight-Control.mp4")


if __name__ == "__main__":
    main()
