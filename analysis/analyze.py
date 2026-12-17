"""Rebuild every score and chart input from the original CLI events, offline."""

import argparse
import collections
import itertools
import json
import math
from pathlib import Path
from statistics import mean, median, stdev
from analysis.compare import inspect, pair, write
from src import fly, sim


def distribution(values, prefix):
    x = sorted(y for y in values if y is not None)
    n = len(x)
    return {
        prefix + "_" + k: v
        for k, v in dict(
            n=n,
            mean=mean(x) if n else None,
            sd=stdev(x) if n >= 2 else None,
            median=median(x) if n else None,
            p90=x[math.ceil(0.9 * n) - 1] if n else None,
            worst=x[-1] if n else None,
        ).items()
    }


def metrics(group):
    n = len(group)
    s = sum(x["result"] == "pass" for x in group)
    z = 1.95996398454
    center = (s + z * z / 2) / (n + z * z)
    h = z * math.sqrt(s * (1 - s / n) + z * z / 4) / (n + z * z)
    out = dict(
        n=n,
        passed=s,
        success=s / n,
        wilson95_lo=max(0, center - h),
        wilson95_hi=min(1, center + h),
    )
    for k in (2, 4, 10):
        out["pass_all_" + str(k)] = (
            math.comb(s, k) / math.comb(n, k) if n >= k else None
        )
    for name in ["error_m", "abs_cross_track_m", "sink", "wall_s", "commands"]:
        out.update(distribution((q[name] for q in group), name))
    return out


def overhead(name, rows):
    src = Path("timing", name + ".json")
    data = json.loads(src.read_text()) if src.exists() else {}
    events = data.get("tool_events", [])
    usage = data.get("usage", {})
    fields = [
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
    ]
    out = {x: usage.get(x) for x in fields}
    assert not (data and len(events) != 2 * len(rows)), name
    delays = []
    for i, a in enumerate(rows):
        if events:
            t, mark, sim = events[i * 2]
            assert (
                mark == "started"
                and sim == a["t"]
                and events[i * 2 + 1][1:] == ["completed", sim]
            )
            if i:
                delays.append(t - events[i * 2 - 1][0])
    out.update(
        startup_to_first_action_s=events[0][0] if events else None,
        decision_gap_median_s=median(delays) if delays else None,
    )
    return out, delays


def compact_trace(trace, rec):
    sample = set(range(0, len(trace), sim.RATE // 4)) | {len(trace) - 1}
    if rec["t_event"] is not None:
        sample.add(round(rec["t_event"] * sim.RATE))
    return [
        [i]
        + [
            round(trace[i][k], 3)
            for k in ("E", "N", "H", "CAS", "roll", "pitch", "hdg", "Vu")
        ]
        for i in sorted(sample)
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats", type=int, default=10)
    p.add_argument(
        "--traces", action="store_true", help="also write compressed 120 Hz CSV traces"
    )
    p.add_argument("--out", type=Path, default=Path("results/low"))
    args = p.parse_args()
    if not 2 <= args.repeats <= 10:
        p.error("Select between 2 and 10 repeats")
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    if args.traces:
        (out / "traces").mkdir(exist_ok=True)
    records = []
    actions = []
    pairs = []
    groups = []
    display = []
    prompts = {}
    for c, l in itertools.product("ABCD", range(1, 4)):
        cell = []
        for i in range(1, args.repeats + 1):
            name = fly.key(c, l, i)
            raw = json.loads(Path("flights", name + ".json").read_text())
            rec, rows, trace = inspect(raw, c, l, i)
            timing, delays = overhead(name, rows)
            landing = c in "CD"
            x = (
                rec["event_E"]
                if landing
                else (rec["end_E"] if rec["takeoff_error"] is not None else None)
            )
            rec.update(
                id=name,
                wall_s=raw["wall_s"],
                error_m=rec["abs_aim_error"] if landing else rec["takeoff_error"],
                abs_cross_track_m=abs(x) if x is not None else None,
                **timing,
            )
            if args.traces:
                write(out / "traces" / (name + ".csv.gz"), trace)
            records.append(rec)
            cell.append((rec, rows, trace))
            for j, a in enumerate(rows):
                actions.append(
                    dict(
                        id=name,
                        case=c,
                        info=l,
                        repeat=i,
                        t=a["t"],
                        **dict(zip(sim.PANEL, a["sensor"])),
                        **dict(zip(["p", "r", "T", "g"], a["u"])),
                        decision_gap_s=(
                            round(delays[j - 1], 4) if j and delays else None
                        ),
                    )
                )
            display.append(
                dict(
                    rec=rec,
                    u=[a["u"] for a in rows],
                    obs=[a["sensor"] for a in rows],
                    path=compact_trace(trace, rec),
                )
            )
            prompts[c + str(l)] = raw["prompt"]
        pp = []
        for a, b in itertools.combinations(cell, 2):
            r = pair(a, b)
            r.update(run1=a[0]["id"], run2=b[0]["id"])
            ix = next(
                (
                    idx
                    for idx, (v, w) in enumerate(itertools.zip_longest(a[2], b[2]))
                    if v is None
                    or w is None
                    or (v["E"], v["N"], v["H"]) != (w["E"], w["N"], w["H"])
                ),
                None,
            )
            r["first_xyz_diff_tick"] = ix
            r["same_xyz"] = ix is None
            pp.append(r)
        pairs += pp
        group = dict(
            case=c,
            mission="landing" if c in "CD" else "takeoff",
            wind_mps=3 if c in "BD" else 0,
            info=l,
            **metrics([r[0] for r in cell]),
        )
        group.update(
            pairs=len(pp),
            same_first=sum(r["first_command_equal"] for r in pp),
            same_commands=sum(r["all_commands_equal"] for r in pp),
            same_xyz=sum(r["same_xyz"] for r in pp),
            same_pass_fail=sum(r["same_binary"] for r in pp),
        )
        groups.append(group)
        del cell, a, b
    assert len({r["thread_hash"] for r in records}) == len(records)
    assert len({r["prompt_sha256"] for r in records}) == 12
    assert len(pairs) == math.comb(args.repeats, 2) * 12
    for name, values in [
        ("flights", records),
        ("commands", actions),
        ("pairs", pairs),
        ("groups", groups),
    ]:
        write(out / (name + ".csv"), values)
    summary = dict(
        n=len(records),
        passed=sum(x["result"] == "pass" for x in records),
        ticks=sum(x["ticks"] for x in records),
        commands=len(actions),
        pairs=len(pairs),
        same_first=sum(r["first_command_equal"] for r in pairs),
        same_commands=sum(r["all_commands_equal"] for r in pairs),
        same_xyz=sum(r["same_xyz"] for r in pairs),
        same_binary=sum(r["same_binary"] for r in pairs),
        divergence=collections.Counter(str(r["first_action_diff_s"]) for r in pairs),
        outcomes=collections.Counter(x["result"] for x in records),
    )
    summary["overall_pass_all"] = {
        str(k): mean(g[f"pass_all_{k}"] for g in groups)
        for k in (2, 4, 10)
        if k <= args.repeats
    }
    summary["telemetry"] = {
        "flights": sum(x["input_tokens"] is not None for x in records),
        "gap_median_s": median(
            [q["decision_gap_s"] for q in actions if q["decision_gap_s"] is not None]
            or [None]
        ),
        "wall_median_s": median(x["wall_s"] for x in records),
    }
    for k in (
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
    ):
        values = [r[k] for r in records if r[k] is not None]
        summary["telemetry"][k + "_median"] = median(values) if values else None
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")
    (out / "viewer-data.json").write_text(
        json.dumps(
            dict(summary=summary, groups=groups, flights=display, prompts=prompts),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
