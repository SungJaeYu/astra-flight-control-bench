"""Fly one fresh outer-loop PID against every archived Astra trial, offline."""

import argparse, csv, hashlib, json
from pathlib import Path
from statistics import mean
from collections import Counter

from analysis import compare, replay
from analysis.verify import require
from experiments import run
from src import ROOT, fly, sim, winds
from src.controller import Pilot

REFERENCE = ROOT / "results/pid"


def digest(o):
    return hashlib.sha256(
        json.dumps(o, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def trial(case, info, repeat, raw):
    v = sim.Plane(case)
    pilot = Pilot(v.land)
    msg = fly.prompt(case, info, v.panel(), fly.TOOL)
    require(
        msg == raw["prompt"] and fly.sha(msg) == raw["prompt_sha256"],
        "initial panel / prompt mismatch",
    )
    actions = []
    while not v.result:
        panel = v.panel()
        require(v.tick == len(actions) * 2 * sim.RATE, "cadence")
        cmd = fly.parse(pilot.command(tuple(panel)))
        actions.append(dict(t=v.tick // sim.RATE, sensor=panel, u=cmd))
        fly.advance(v, cmd)
    metrics, _, trace = compare.flight_metrics(
        {"thread": None}, case, info, repeat, msg, v, actions
    )
    ticks = set(range(0, len(trace), sim.RATE // 4)) | {v.tick}
    if metrics["t_event"] is not None:
        ticks.add(round(metrics["t_event"] * sim.RATE))
    track = [
        [i / sim.RATE] + [round(trace[i][k], 4) for k in replay.FIELDS]
        for i in sorted(ticks)
    ]
    display = {
        k: metrics[k]
        for k in "case result takeoff_error abs_aim_error event_N event_E sink t_event t_end".split()
    }
    display.update(
        effort="pid",
        track=track,
        actions=[[a["t"], *a["u"]] for a in actions],
        observations=[a["sensor"] for a in actions],
        ticks=v.tick,
        path_sha256=digest([[s[k] for k in replay.FIELDS] for s in trace]),
    )
    return display


def error(r):
    return r["abs_aim_error" if sim.CASES[r["case"]][0] else "takeoff_error"]


def export(out):
    run.check_source()
    winds.enable()
    winds.check_starts(sim.CASES)
    records = replay.load(ROOT / "data/astra", True)
    with (ROOT / "results/astra/flights.csv").open(encoding="utf-8-sig") as f:
        original = list(csv.DictReader(f))
    expected = {
        (r["effort"], r["case"], int(r["info"]), int(r["repeat"])): r for r in original
    }
    require(
        len(expected) == len(original) == 196 and records.keys() == expected.keys(),
        "unbalanced matrix",
    )
    cases = {}
    rows = []
    for i, (slot, row) in enumerate(expected.items(), 1):
        e, c, p, r = slot
        data = records[slot]["flight"]
        land, w = sim.CASES[c]
        require(
            row["id"] == fly.key(c, p, r)
            and row["prompt_sha256"] == data["prompt_sha256"]
            and float(row["wind_e"]) == w,
            "mapping",
        )
        f = trial(c, p, r, data)
        require(cases.setdefault(c, f) == f, "PID repetitions differ")
        a = float(row["error_m"]) if row["error_m"] else None
        b = error(f)
        diff = a - b if a is not None and b is not None else None
        rows.append(
            dict(
                astra_effort=e,
                astra_id=row["id"],
                case=c,
                task=row["task"],
                wind_e=w,
                astra_pass=row["result"],
                pid_pass=f["result"],
                astra_error_m=a,
                pid_error_m=b,
                astra_minus_pid_m=diff,
                pid_commands=len(f["actions"]),
                pid_ticks=f["ticks"],
                pid_path_sha256=f["path_sha256"],
            )
        )
        if i % 28 == 0:
            print("PID matched", i, flush=True)
    require(
        Counter(r["case"] for r in rows)
        == Counter({c: 42 if c in "ABCD" else 7 for c in "ABCDEFGH"}),
        "case counts",
    )
    out.mkdir(exist_ok=True, parents=True)
    compare.write(out / "pairs.csv", rows)
    compare.write(
        out / "scenarios.csv",
        [
            dict(
                case=c,
                task="landing" if sim.CASES[c][0] else "takeoff",
                wind_e=sim.CASES[c][1],
                result=f["result"],
                error_m=error(f),
                aim_N=f["event_N"] if sim.CASES[c][0] else None,
                sink=f["sink"],
                commands=len(f["actions"]),
                ticks=f["ticks"],
                end_s=f["t_end"],
            )
            for c, f in sorted(cases.items())
        ],
    )
    summary = []
    for name, codes in [("core", "ABCD"), ("extra", "EFGH")]:
        for task in ("takeoff", "landing"):
            for level in (*replay.LEVELS, "six"):
                match = [
                    row
                    for row in rows
                    if row["case"] in codes
                    and row["task"] == task
                    and (
                        row["astra_effort"] == level
                        if level != "six"
                        else row["astra_effort"] in replay.LEVELS[:6]
                    )
                ]

                def avg(key):
                    values = [row[key] for row in match if row[key] is not None]
                    return mean(values) if values else None

                diffs = [
                    row["astra_minus_pid_m"]
                    for row in match
                    if row["astra_minus_pid_m"] is not None
                ]
                summary.append(
                    dict(
                        block=name,
                        task=task,
                        effort=level,
                        matched=len(match),
                        astra_pass=sum(row["astra_pass"] == "pass" for row in match),
                        pid_pass=sum(row["pid_pass"] == "pass" for row in match),
                        astra_mae=avg("astra_error_m"),
                        pid_mae=avg("pid_error_m"),
                        astra_closer=sum(x < 0 for x in diffs),
                        pid_closer=sum(x > 0 for x in diffs),
                        ties=diffs.count(0),
                        measured=len(diffs),
                    )
                )
    compare.write(out / "summary.csv", summary)
    checks = dict(
        controller_sha256=hashlib.sha256(
            (ROOT / "src/controller.py").read_bytes()
        ).hexdigest(),
        matched=len(rows),
        passed=sum(row["pid_pass"] == "pass" for row in rows),
        commands=sum(row["pid_commands"] for row in rows),
        ticks=sum(row["pid_ticks"] for row in rows),
        distinct_paths=len({row["pid_path_sha256"] for row in rows}),
    )
    for name, obj in [
        ("pid.json", dict(sorted(cases.items()))),
        ("checks.json", checks),
    ]:
        (out / name).write_text(
            json.dumps(obj, indent=2 if obj is checks else None, allow_nan=False) + "\n"
        )
    print(checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "rebuilt/pid")
    export(parser.parse_args().output)
