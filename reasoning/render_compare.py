"""Rebuild the synchronized comparison from recorded replay data.

From the repository root, run
    python reasoning/render_compare.py --input reasoning/replay.json --output compare.mp4

Requires Pillow and FFmpeg with libx264. Fonts match tools/render.py.
No model, network connection, or JSBSim installation is used here.
"""

import argparse
from bisect import bisect_right
import json
from math import ceil, cos, radians, sin
from pathlib import Path
from statistics import mean
import subprocess
import sys

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import render as art  # Aircraft mesh, orthographic camera, and type.
from render import GOLD, MINT, MUTED, NAVY, PALE, RULE, WHITE, dot, ease, line, text

W, H, FPS = 1280, 720, 24
LEVELS = ("low", "medium", "high", "xhigh", "max", "ultra")
EXTRA = "pid"
ALL = (EXTRA,) + LEVELS
NOTE = "PID uses fixed guidance and feedback. Only Astra receives prompts."
PANEL = "#0F2631"
GRAY = "#415B68"
SKY = "#8DD4FA"
LILAC = "#D3B8FF"
RED = "#FF927F"
FIELDS = ("t", "E", "N", "H", "pitch", "roll", "hdg", "CAS")
START_B, START_D, PAIRED, SUMMARY, END = 3, 10, 23, 28, 35


def sample(track, t):
    """Interpolate positions and attitudes at one common simulation time."""
    i = bisect_right(track, t, key=lambda p: p[0])
    a, b = track[max(i - 1, 0)], track[min(i, len(track) - 1)]
    if a[0] == b[0]:
        return dict(zip(FIELDS, a)), i
    u = (t - a[0]) / (b[0] - a[0])
    values = [x + (y - x) * u for x, y in zip(a, b)]
    # Heading crosses the -180/180 seam at the start of the turn.
    for j in (5, 6):
        delta = (b[j] - a[j] + 180) % 360 - 180
        values[j] = (a[j] + u * delta + 180) % 360 - 180
    return dict(zip(FIELDS, values)), i


def read_data(path):
    data = json.loads(path.read_text(encoding="utf8"))
    rows = data["flights"]
    # The separate wind challenges have different starting conditions and counts.
    core = [r for r in rows if r["case"] in ("A", "B", "C", "D") and r["effort"] in ALL]
    records = {(r["effort"], r["case"], r["info"], r["repeat"]): r for r in core}
    if len(records) != len(core):
        raise ValueError("Duplicate effort, case, prompt and repeat")
    for case in "ABCD":
        pid = data["pid"][case]
        core.append(pid)
        records[EXTRA, case, 3, 1] = pid
    clips = {}
    for case in ("B", "D"):
        clips[case] = [records[e, case, 3, 1] for e in ALL]
        for r in clips[case]:
            track = r["track"]
            if (
                not track
                or abs(track[0][0]) > 0.01
                or abs(track[-1][0] - r["t_end"]) > 0.01
                or any(len(p) != 8 for p in track)
                or any(a[0] > b[0] for a, b in zip(track, track[1:]))
            ):
                raise ValueError(f"Invalid replay track for {r['effort']} {case}3_1")
    # The overview uses only five summary fields. Do not keep hundreds of
    # unused replay tracks or action sequences alive throughout the encode.
    fields = ("effort", "case", "result", "takeoff_error", "abs_aim_error")
    return clips, [{k: r[k] for k in fields} for r in core]


def level_name(e):
    return {"xhigh": "XHigh", "pid": "PID"}.get(e, e.title())


def shade(e):
    return MINT if e == EXTRA else WHITE


def mast(d, title, sub, clock=None, speed=None):
    art.draw_mark(d, 32, 45, 0.9)
    text(d, 95, 44, title, 38, WHITE, "b", maxw=580 if clock is not None else 810)
    if clock is not None:
        text(d, 980, 45, sub, 18, PALE, "m", "r", maxw=340)
        line(d, (1004, 23), (1004, 67), GRAY)
        text(d, 1058, 33, "SIM", 16, MINT, "m", "m")
        text(d, 1058, 56, f"{speed:.1f}×", 16, PALE, "m", "m")
        text(d, 1245, 44, f"{clock:04.1f} s", 33, WHITE, "m", "r")
    else:
        text(d, 1245, 45, sub, 18, MINT, "m", "r", maxw=332)
    line(d, (0, 89), (W, 89), RULE)


def foot(d, caption):
    line(d, (0, 627), (W, 627), RULE)
    text(d, 32, 656, caption, 25, WHITE, "r", maxw=1208)
    text(d, 33, 694, NOTE, 18, LILAC, maxw=768)
    text(d, 1247, 694, "JSBSim   /   Cessna 172P", 17, MUTED, "m", "r")


def camera_image(row, t, landing, cover=False):
    s, i = sample(row["track"], t)
    path = [k[1:4] for k in row["track"][max(i - 14, 0) : i]]
    path.append((s["E"], s["N"], s["H"]))
    if cover:
        x, y = 974, 332
        az, el = 34 - (t - 8) * 1.5, 59 - 2 * (t - 8)
        scale, w, h = 58 + (t - 8) * 1.4, W, H
    elif landing:
        u = ease((s["t"] - 15) / 10)
        x, y = 244, 164 - 28 * u
        az = (121 - 8.7 * s["t"] + 11 * sin(s["t"] * 0.34)) * (1 - u) - 41 * u
        el, scale = 52 - 31 * u, 29 - 6 * u
        w, h = 500, 338
    else:
        u = ease((s["t"] - 11) / 12)
        x, y = 225, 175 - 44 * u
        az, el, scale = -58 + 20 * u, 24 + 4 * u, 30 - 9 * u
        w, h = 500, 338
    return art.scene(s, path, az, el, scale, x, y, w, h), s


def opening(clips, t):
    ref = clips["D"][0]
    image, _ = camera_image(ref, 8 + t, True, True)
    image.paste(NAVY, (0, 0, W, H), art.mask(W, H, "edge"))
    d = ImageDraw.Draw(image)
    art.draw_mark(d, 54, 65, 1.1)
    text(d, 127, 65, "ASTRA FLIGHT CONTROL", 22, PALE, "m")
    text(d, 51, 208, "Astra vs PID", 77, WHITE, "b", maxw=631)
    text(d, 51, 296, "Who lands", 77, WHITE, "b", maxw=648)
    text(d, 51, 384, "closer?", 77, MINT, "b", maxw=638)
    line(d, (55, 501), (589, 501), GRAY, 2)
    text(
        d,
        55,
        546,
        "14 readings  /  one decision every 2 sim seconds",
        28,
        WHITE,
        "b",
        maxw=636,
    )
    text(d, 55, 598, "GPT-6.3 Astra   /   JSBSim   /   Cessna 172P", 23, PALE, maxw=632)
    text(d, 1225, 663, "PID   /   D3_1   /   SIMULATION", 17, WHITE, "m", "r")
    return image


def ground_track(img, row, t, landing):
    """Uniform overhead view of the same PID flight as the main camera."""
    w, h = 500, 199
    panel = Image.new("RGB", (2 * w, 2 * h), PANEL)
    d = ImageDraw.Draw(panel)
    path = row["track"]
    s, i = sample(path, t)
    west = min(min(p[1] for p in path), -38)
    east = max(max(p[1] for p in path), 38)
    south = min(min(p[2] for p in path), 0)
    north = max(max(p[2] for p in path), 345 if landing else 455)
    k = min((2 * w - 113) / (north - south), (2 * h - 87) / (east - west))

    def xy(e, n):
        return (44 + k * (n - south), h + 6 + k * (e - (west + east) / 2))

    grid = 100 if landing else 50
    for n in range(-1200, 1500, grid):
        line(d, xy(-900, n), xy(900, n), "#183846", 2)
    for e in range(-900, 900, grid):
        line(d, xy(e, -1200), xy(e, 1500), "#183846", 2)
    d.rectangle([xy(-22.5, 0), xy(22.5, 1200)], fill="#4D6471")
    for n in range(0, 1200, 40):
        line(d, xy(0, n), xy(0, n + 20), PALE, 2)
    if landing:
        line(d, xy(-34, 150), xy(34, 150), GOLD, 5)
    trace = [xy(*p[1:3]) for p in path[:i]]
    x, y = xy(s["E"], s["N"])
    d.line(trace + [(x, y)], NAVY, 10, joint="curve")
    d.line(trace + [(x, y)], MINT, 6, joint="curve")
    a = radians(s["hdg"])

    def rot(u, v):
        return (x + u * cos(a) - v * sin(a), y + v * cos(a) + u * sin(a))

    d.polygon(
        [rot(26, 0), rot(-19, -15), rot(-11, 0), rot(-19, 15)], WHITE, NAVY, width=3
    )
    text(d, 2 * (176 if landing else 22), 52, "PID  /  GROUND TRACK", 33, PALE, "m")
    text(d, 847, 52, "N", 34, WHITE, "m")
    line(d, (883, 52), (947, 52), WHITE, 3)
    d.polygon([(956, 52), (937, 44), (937, 60)], WHITE)
    if not landing:
        text(d, 44, 2 * h - 50, "Runway 36", 33, MUTED, "r")
    else:
        text(d, 677, 2 * h - 112, "150 m target", 30, GOLD, "r")
    img.paste(panel.resize((w, h), Image.Resampling.LANCZOS), (0, 428))


def profiles(img, rows, t, landing):
    """True north/altitude positions, with magnified attitude symbols."""
    d = ImageDraw.Draw(img)
    y0, step = 144, 68
    text(d, 523, 117, "PILOT", 16, MUTED, "m")
    text(d, 799, 117, "SIDE VIEW    /    NORTH →", 16, MUTED, "m", "m")
    for x, field in [(1019, "AGL (m)"), (1134, "ERROR (m)"), (1246, "STATUS")]:
        text(d, x, 117, field, 16, MUTED, "m", "r")
    left = min(p[2] for r in rows for p in r["track"])
    right = max(p[2] for r in rows for p in r["track"])
    left = min(left, 0)
    right = max(right, 150)
    scale = 276 / (right - left)

    # Keep absolute distances comparable within a scene. Symbols are enlarged.
    def xy(n, alt):
        return (2 * (26 + scale * (n - left)), 2 * (50 - scale * alt))

    for j, row in enumerate(rows):
        e = row["effort"]
        top = y0 + j * step
        center = top + 32
        s, i = sample(row["track"], t)
        done = t >= row["t_end"]
        event = row["t_event"] is not None and t >= row["t_event"]
        passed = row["result"] == "pass"
        bg = "#172438" if e == EXTRA else ("#0C222D" if j % 2 else NAVY)
        d.rectangle((501, top, W, top + step - 1), bg)
        line(d, (502, top), (W, top), RULE)
        text(d, 523, center, level_name(e), 21, shade(e), "b", maxw=111)
        lane = Image.new("RGB", (660, 2 * (step - 2)), bg)
        pen = ImageDraw.Draw(lane)
        line(pen, xy(left - 100, 0), xy(right + 100, 0), RULE, 3)
        line(pen, xy(0, 0), xy(1200, 0), "#6E8691", 5)
        if landing:
            line(pen, xy(150, 0), xy(150, 33), GOLD, 4)
        else:
            line(pen, xy(0, 15.24), xy(1200, 15.24), GRAY, 2)
        trail = [xy(p[2], p[3]) for p in row["track"][:i]]
        pos = xy(s["N"], s["H"])
        pen.line(trail + [pos], MINT, 4, joint="curve")
        if event:
            dot(pen, *xy(row["event_N"], 0), 7, GOLD)
        rot = art.body_matrix(s["hdg"], s["pitch"], s["roll"])
        art.draw_aircraft(lane, pen, s, rot, art.camera(-90, 0), *pos, 10.3)
        img.paste(
            lane.resize((330, step - 2), Image.Resampling.LANCZOS), (636, top + 1)
        )
        text(d, 1019, center, f"{s['H']:.1f}", 21, PALE, "m", "r")
        err = (
            (row["abs_aim_error"] if event else None)
            if landing
            else (row["takeoff_error"] if done else None)
        )
        text(
            d,
            1134,
            center,
            f"{err:.2f}" if err is not None else "—",
            22,
            GOLD if err is not None else GRAY,
            "m",
            "r",
            maxw=100,
        )
        if done:
            status, col = ("PASS", MINT) if passed else ("FAIL", RED)
        elif landing:
            status, col = ("ROLLOUT", GOLD) if event else ("IN AIR", SKY)
        else:
            status, col = ("IN AIR", SKY) if event else ("ROLL", PALE)
        text(d, 1246, center, status, 18, col, "b", "r", maxw=99)


def compare(rows, tvid, speed, landing):
    span = max(r["t_end"] for r in rows)
    t = min(span, tvid * speed)
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    code = "D3_1" if landing else "B3_1"
    title = "180° turn to land" if landing else "Crosswind takeoff"
    mast(d, title, f"{code}   /   Wind 3 m/s east", t, speed)
    view, s = camera_image(rows[0], t, landing)
    edge = [
        round(203 * ease((78 - min(y, view.height - y)) / 63))
        for y in range(view.height)
    ]
    mask = Image.frombytes("L", (1, view.height), bytes(edge)).resize(view.size)
    view.paste(NAVY, (0, 0, *view.size), mask)
    img.paste(view, (0, 90))
    text(d, 23, 122, "PID   /   CHASE CAMERA", 16, WHITE, "m")
    text(d, 22, 397, f"{round(s['roll'], 1) or 0:+.1f}° bank", 21, WHITE, "b")
    text(d, 476, 397, f"{s['CAS']:.1f} kt", 21, WHITE, "b", "r")
    ground_track(img, rows[0], t, landing)
    profiles(img, rows, t, landing)
    d.rectangle((0, 624, W, 627), RULE)
    d.rectangle((0, 624, round(t / span * W), 627), MINT)
    if not landing and t < 12:
        caption = "Same sensors, commands and 120 Hz servos. Simulation pauses for each decision."
    elif not landing:
        caption = "At 50 ft above ground, how far is each aircraft from the runway centerline?"
    elif t < 20:
        caption = "Both pilots start heading south. Each must turn left and line up with runway 36."
    elif t < 39:
        caption = "At first contact, we measure distance along the runway from the 150 m target."
    else:
        caption = "A passing landing also requires at least five seconds on the runway after contact."
    foot(d, caption)
    return img


def signed_error(row):
    if row["case"] == "B":
        # t_event is liftoff, not the 50 ft scoring gate.
        error = row["takeoff_error"]
        if error is None:
            return None
        return -error if row["track"][-1][1] < 0 else error
    return None if row["event_N"] is None else row["event_N"] - 150


def paired(clips, elapsed):
    """Magnify two distinct error axes without conflating their scales."""
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    mast(d, "How close was each flight?", "CROSSWIND  /  P3  /  RUN 1")
    text(d, 36, 184, "PILOT", 17, MUTED, "m")
    for j, e in enumerate(ALL):
        y = 241 + 56 * j
        if j % 2 or e == EXTRA:
            d.rectangle(
                (25, y - 27, W - 25, y + 27), "#172438" if e == EXTRA else PANEL
            )
        text(d, 37, y, level_name(e), 24, shade(e), "b", maxw=161)
    for case, x, ink, name, axis in [
        ("B", 219, SKY, "Takeoff at 50 ft", ("West", "Centerline", "East")),
        ("D", 770, GOLD, "First touchdown", ("Short", "Target", "Long")),
    ]:
        records = clips[case]
        delta = [signed_error(r) for r in records]
        limit = max((abs(v) for v in delta if v is not None), default=0)
        step = 1 if limit < 10 else 5
        extent = max(step, ceil(limit / step) * step)
        text(d, x, 132, name, 28, WHITE, "b", maxw=371)
        text(d, x + 465, 132, case + "3_1", 19, ink, "m", "r")
        mid = x + 164
        text(d, x, 184, f"{extent} m {axis[0].lower()}", 16, MUTED, "r", maxw=102)
        text(d, mid, 184, axis[1], 17, PALE, "b", "m", maxw=106)
        text(
            d,
            x + 328,
            184,
            f"{extent} m {axis[2].lower()}",
            16,
            MUTED,
            "r",
            "r",
            maxw=102,
        )
        for k in (-2, -1, 0, 1, 2):
            xi = mid + 82 * k
            line(d, (xi, 210), (xi, 604), GRAY if k else PALE, 1 if k else 2)
        for j, v in enumerate(delta):
            y = 241 + 56 * j
            if v is None:
                text(d, x + 465, y, "—", 22, MUTED, "m", "r")
                continue
            color = ink if records[j]["result"] == "pass" else RED
            pos = mid + 164 * v / extent
            # Extend the measured deviation line, without moving the observation.
            reach = ease((elapsed - 0.025 * j) / 0.4)
            line(d, (mid, y), (mid + (pos - mid) * reach, y), color, 4)
            dot(d, pos, y, 9, NAVY)
            dot(d, pos, y, 6, color)
            text(d, x + 465, y, f"{v:+.2f} m", 22, color, "m", "r", maxw=121)
    foot(
        d, "Negative values mean west of the centerline or short of the landing target."
    )
    return img


def summary(core, elapsed):
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)

    def passed(rows):
        return f"{sum(r['result']=='pass' for r in rows)}/{len(rows)}"

    mast(d, "Astra vs PID  /  Mean absolute error", "CORE  /  A–D  /  P1–P3")
    groups = [[r for r in core if r["effort"] == e] for e in ALL]
    text(d, 36, 171, "PILOT", 17, MUTED, "m")
    text(d, 323, 171, "PASSED", 17, MUTED, "m", "r")
    for j, (e, group) in enumerate(zip(ALL, groups)):
        y = 237 + 56 * j
        if j % 2 or e == EXTRA:
            d.rectangle(
                (25, y - 27, W - 25, y + 27), "#172438" if e == EXTRA else PANEL
            )
        text(d, 37, y, level_name(e), 24, shade(e), "b", maxw=164)
        color = MINT if all(r["result"] == "pass" for r in group) else WHITE
        text(d, 323, y, passed(group), 24, color, "m", "r", maxw=110)
    missing = False
    for cases, key, x, label, sub, col in [
        ("AB", "takeoff_error", 402, "Takeoff", "Centerline offset at 50 ft", SKY),
        ("CD", "abs_aim_error", 855, "Landing", "Distance from the aim point", GOLD),
    ]:
        text(d, x, 136, label, 28, col, "b")
        text(d, x, 176, sub, 19, PALE)
        data = []
        for group in groups:
            values = [r[key] for r in group if r["case"] in cases]
            available = [v for v in values if v is not None]
            missing |= len(available) != len(values)
            data.append(mean(available) if available else None)
        extent = max(1, ceil(max((v for v in data if v is not None), default=0)))
        text(d, x + 381, 176, f"0–{extent} m", 16, MUTED, "m", "r", maxw=90)
        for j, v in enumerate(data):
            y = 237 + 56 * j
            d.rectangle((x, y - 7, x + 260, y + 7), "#223E4B")
            if v is not None:
                length = 260 * v / extent * ease((elapsed - 0.03 * j) / 0.45)
                if length > 0:
                    d.rectangle((x, y - 7, x + length, y + 7), col)
            text(
                d,
                x + 381,
                y,
                f"{v:.2f} m" if v is not None else "—",
                23,
                WHITE,
                "m",
                "r",
                maxw=113,
            )
    caption = "PID counts each distinct start once. Astra flew six trials per setting and start."
    if missing:
        caption = "Mean absolute error uses available measurements. Pass counts include every core flight."
    foot(d, caption)
    d.rectangle((24, 673, 955, 716), NAVY)
    text(
        d,
        33,
        694,
        "PID tuned in calm air. Astra ran on six listed settings. Simulation only.",
        18,
        LILAC,
        maxw=895,
    )
    return img


def frame(clips, core, t):
    if t < START_B:
        return opening(clips, t)
    # Use one playback rate for both scenarios and all settings. Hold each
    # aircraft at its own terminal sample while the other runs finish.
    if t < PAIRED:
        speed = max(
            max(r["t_end"] for r in clips[c]) / (duration - 1.55)
            for c, duration in [("B", START_D - START_B), ("D", PAIRED - START_D)]
        )
        if t < START_D:
            return compare(clips["B"], t - START_B, speed, False)
        return compare(clips["D"], t - START_D, speed, True)
    if t < SUMMARY:
        return paired(clips, t - PAIRED)
    return summary(core, t - SUMMARY)


def encode(clips, core, output):
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-filter_threads",
        "1",
        "-threads",
        "1",
        "-thread_queue_size",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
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
        "1",
        "-preset",
        "veryfast",
        "-tune",
        "zerolatency",
        "-crf",
        "18",
        "-maxrate",
        "620k",
        "-bufsize",
        "780k",
        "-g",
        str(FPS * 5),
        "-x264-params",
        "rc-lookahead=0:bframes=0:ref=1:sync-lookahead=0",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=Astra Flight Control | Astra vs PID",
        str(output),
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        last = None
        for i in range(FPS * END):
            t = i / FPS
            if i % (FPS * 5) == 0:
                print(f"Rendering second {int(t)} of {END}", flush=True)
            frozen = (
                START_D - 1.45 < t < START_D
                or PAIRED - 1.45 < t < PAIRED
                or PAIRED + 1 < t < SUMMARY
                or t > SUMMARY + 1
            )
            if last is None or not frozen:
                last = frame(clips, core, t).tobytes()
            proc.stdin.write(last)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg could not finish encoding")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--input", type=Path, default=HERE / "replay.json")
    parser.add_argument("--output", type=Path, required=True, help="Output .mp4 file")
    parser.add_argument(
        "--fonts", type=Path, help="Optional Inter and DejaVu Sans Mono font folder"
    )
    args = parser.parse_args()
    if args.output.suffix.lower() != ".mp4":
        parser.error("--output must have the extension .mp4")
    art.setup_fonts(args.fonts)
    clips, core = read_data(args.input)
    print(f"{len(core)} core records including four unique PID starts", flush=True)
    encode(clips, core, args.output)


if __name__ == "__main__":
    main()
