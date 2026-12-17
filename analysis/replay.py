"""Offline verification, comparison and replay export. No Codex calls."""

import argparse, collections, gzip, hashlib, json, math, statistics, itertools
from pathlib import Path
from analysis import compare, verify
from analysis.verify import require
from experiments import run
from src import ROOT, fly, sim, winds
from statistics import mean, median

CORE = "ABCD"
LEVELS = run.EFFORTS
FIELDS = "E N H pitch roll hdg CAS".split()


def key(row):
    raw = row["flight"]
    return (row["effort"], raw["case"], raw["level"], raw["repeat"])


def digest(raw):
    return hashlib.sha256(
        json.dumps(raw, ensure_ascii=False, indent=1).encode()
    ).hexdigest()


def read(path):
    with gzip.open(path, "rt", encoding="utf8") as fp:
        for line in fp:
            row = json.loads(line)
            raw = row["flight"]
            name = fly.key(raw["case"], raw["level"], raw["repeat"])
            require(
                row["id"] == name and row["sha256"] == digest(raw),
                "invalid archived flight " + name,
            )
            yield row


def load(folder, reuse):
    records = {}

    def add(row):
        slot = key(row)
        require(slot not in records, "duplicate " + str(slot))
        records[slot] = row

    if reuse:
        require(
            (ROOT / "data/low/CLI_VERSION").read_bytes()
            == (folder / "CLI_VERSION").read_bytes(),
            "CLI versions differ",
        )
        for row in read(ROOT / "data/low/events.jsonl.gz"):
            if row["flight"]["repeat"] <= 2:
                add(dict(effort="low", **row))
    for row in read(folder / "events.jsonl.gz"):
        add(row)
    require(set(records) == set(run.design(LEVELS)), "missing or unexpected slots")
    return records


def interrupted(folder, records):
    counts = collections.Counter()
    for row in read(folder / "interrupted.jsonl.gz"):
        e, c, p, r = key(row)
        require((e, c, p, r) in records, "unmatched interruption")
        d = row["flight"]
        require(
            d["status"] == "no_turn" and d["exit"] == -9 and d["rollouts"] == 0,
            "process status",
        )
        require(
            d["prompt"] == records[e, c, p, r]["flight"]["prompt"],
            "interrupted prompt changed",
        )
        v = sim.Plane(c)
        for j, item in enumerate(
            q
            for q in d["items"]
            if q[0] != "msg" and q not in (["error"], ["reasoning"])
        ):
            require(
                item[:3] == ["mcp", "instrument", "observe"] and not v.result,
                "interrupted protocol",
            )
            a = item[3]
            require(a["t"] == j * 2, "interrupted t")
            v.apply([a[k] for k in "prTg"])
            require(not v.result, "scored interruption")
            require(
                item[6] == [{"type": "text", "text": fly.panel(j * 2 + 2, v.panel())}],
                "interrupted panel",
            )
        counts[e] += 1
    return counts


def timing(row, n):
    tm = row["timing"]
    field = (
        "input_tokens cached_input_tokens output_tokens reasoning_output_tokens".split()
    )
    stats = {k: None for k in field}
    stats["median_gap_s"] = None
    if tm is not None:
        times = tm["tool_events"]
        require(len(times) == n * 2, "tool count")
        for i, ev in enumerate(times):
            require(
                ev[1:] == [["started", "completed"][i % 2], i // 2 * 2], "tool timing"
            )
            require(i == 0 or times[i - 1][0] <= ev[0], "time order")
        for k in field:
            stats[k] = tm["usage"].get(k)
        if n > 1:
            stats["median_gap_s"] = median(
                times[i][0] - times[i - 1][0] for i in range(2, 2 * n, 2)
            )
    return stats


def inspect(row):
    e, c, p, r = key(row)
    raw = row["flight"]
    # Keep agent status text in the archive. Messages before DONE do not
    # advance the simulator. Flag them separately for format compliance.
    events = raw["items"]
    cli_done = raw["status"] == "turn.completed" and raw["exit"] == 0
    ack = bool(events and events[-1] == ["msg", "DONE"])
    require(
        (cli_done and ack) or run.simulator_done(raw),
        "missing simulator end or CLI failure",
    )
    markers = [ev for ev in events if ev in (["error"], ["reasoning"])]
    extras = sum(ev[0] == "msg" for ev in events) - int(ack)
    controls = [ev for ev in events if ev[0] != "msg" and ev not in markers]
    if cli_done:
        review = verify.replay(dict(raw, items=controls + [events[-1]]), c, p, r)
        values, actions, history = compare.inspect(
            dict(raw, items=controls + [events[-1]]), c, p, r
        )
    else:
        # The simulator emitted DONE and the CLI died before the final text.
        # Recompute every tick twice, without inventing a closing message.
        review = verify.replay_controls(raw, c, p, r, controls)
        plane = sim.Plane(c)
        actions = []
        for ev in controls:
            a = ev[3]
            u = fly.parse([a[k] for k in "prTg"])
            z = plane.panel()
            obs = fly.advance(plane, u)
            actions.append(dict(t=a["t"], sensor=z, u=u, next=obs))
        values, actions, history = compare.flight_metrics(
            raw, c, p, r, raw["prompt"], plane, actions
        )
    for k, value in review.results.items():
        require(values[k] == value, "replay mismatch " + k)
    land, w = sim.CASES[c]
    require(all(abs(a["sensor"][12] - w) < 1e-6 for a in actions), "wind mismatch")
    info = dict(
        effort=e,
        block="core" if c in CORE else "extra",
        task="landing" if land else "takeoff",
        id=row["id"],
        **values
    )
    info["wind_e"] = w
    info["cli_completed"] = cli_done
    info["extra_messages"] = extras
    info["cli_markers"] = len(markers)
    info["error_m"] = info["abs_aim_error"] if land else info["takeoff_error"]
    info["wall_s"] = raw["wall_s"]
    info.update(timing(row, len(actions)))
    ticks = set(range(0, len(history), sim.RATE // 4)) | {len(history) - 1}
    if info["t_event"] is not None:
        ticks.add(round(info["t_event"] * sim.RATE))
    track = [
        [i / sim.RATE] + [round(history[i][k], 4) for k in FIELDS]
        for i in sorted(ticks)
    ]
    display = {
        k: info[k]
        for k in "effort case info repeat result takeoff_error abs_aim_error event_N event_E sink t_event t_end".split()
    }
    display.update(track=track, actions=[[a["t"], *a["u"]] for a in actions])
    return info, display, review


def group_summary(rows):
    groups = []
    for e in LEVELS:
        for task in ("takeoff", "landing"):
            matched = [q for q in rows if q["effort"] == e and q["task"] == task]
            for block, winds_to_show in [("core", [None, 0, 3]), ("extra", [-3, 6])]:
                for wind in winds_to_show:
                    for p in ([None, 1, 2, 3] if block == "core" else [2]):
                        sub = [
                            q
                            for q in matched
                            if q["block"] == block
                            and (wind is None or q["wind_e"] == wind)
                            and (p is None or q["info"] == p)
                        ]
                        require(sub, "empty group")
                        summary = dict(
                            effort=e,
                            block=block,
                            task=task,
                            wind_e=wind if wind is not None else "all",
                            prompt=p or "all",
                            n=len(sub),
                            passed=sum(q["result"] == "pass" for q in sub),
                        )
                        for col in [
                            "error_m",
                            "sink",
                            "wall_s",
                            "reasoning_output_tokens",
                        ]:
                            x = [q[col] for q in sub if q[col] is not None]
                            summary[col + "_n"] = len(x)
                            for fn in [mean, median, max]:
                                summary[col + "_" + fn.__name__] = fn(x) if x else None
                        groups.append(summary)
    return groups


def export(records, out, stops, viewer=True):
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    pairs = []
    flights = []
    identities = set()
    prompts = {}
    for e in LEVELS:
        for c in sim.CASES:
            for p in ((1, 2, 3) if c in CORE else (2,)):
                reviews = []
                for i in ((1, 2) if c in CORE else (1,)):
                    row = records[e, c, p, i]
                    info, display, replay = inspect(row)
                    require(replay.thread not in identities, "reused session")
                    identities.add(replay.thread)
                    require(
                        replay.prompt_hash
                        == prompts.setdefault(c + str(p), replay.prompt_hash),
                        "unequal prompts",
                    )
                    rows.append(info)
                    flights.append(display)
                    reviews.append(replay)
                if len(reviews) == 2:
                    a, b = reviews
                    diff = verify.compare_pair(a, b)
                    pairs.append(
                        dict(
                            effort=e,
                            case=c,
                            info=p,
                            first_diff_s=diff,
                            first_equal=diff != 0,
                            all_commands_equal=diff is None,
                            positions_equal=a.positions == b.positions,
                            same_result=a.results["result"] == b.results["result"],
                        )
                    )
        print(e, "checked", len(rows), "flights so far", flush=True)
    require(
        len(prompts) == 16 and len(identities) == 196 and len(pairs) == 84,
        "design mismatch",
    )
    for name, table in [
        ("flights", rows),
        ("groups", group_summary(rows)),
        ("pairs", pairs),
    ]:
        compare.write(out / (name + ".csv"), table)
    totals = dict(
        flights=len(rows),
        cli_completed=sum(r["cli_completed"] for r in rows),
        flights_with_cli_markers=sum(r["cli_markers"] > 0 for r in rows),
        flights_with_extra_messages=sum(r["extra_messages"] > 0 for r in rows),
        distinct_threads=len(identities),
        distinct_prompts=len(set(prompts.values())),
        passed=sum(r["result"] == "pass" for r in rows),
        commands=sum(r["commands"] for r in rows),
        ticks=sum(r["ticks"] for r in rows),
        interrupted=dict(sorted(stops.items())),
        first_command_equal=sum(r["first_equal"] for r in pairs),
        identical_sequences=sum(r["all_commands_equal"] for r in pairs),
        identical_positions=sum(r["positions_equal"] for r in pairs),
        pairs=len(pairs),
    )
    (out / "checks.json").write_text(json.dumps(totals, indent=2) + "\n")
    print(totals, flush=True)
    # Store only the eight distinct PID paths. Each is independent of the
    # language prompt. Display them by physical case, never by model setting.
    pid = json.loads((ROOT / "results/pid/pid.json").read_text())
    require(set(pid) == set(sim.CASES), "incomplete PID reference")
    for case, item in pid.items():
        require(
            item["case"] == case
            and item["effort"] == "pid"
            and item["observations"][0] == sim.Plane(case).panel(),
            "PID reference mismatch",
        )
    data = json.dumps(
        dict(flights=flights, pid=pid, winds={k: w for k, (_, w) in sim.CASES.items()}),
        separators=(",", ":"),
        allow_nan=False,
    )
    (out / "replay.json").write_text(data)
    if viewer:
        template = (ROOT / "demo/viewer.in").read_text()
        require(template.count("__REPLAY_DATA__") == 1, "invalid viewer template")
        (out / "index.html").write_text(template.replace("__REPLAY_DATA__", data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "data/astra")
    parser.add_argument("--output", type=Path, default=ROOT / "rebuilt")
    parser.add_argument(
        "--fresh-low",
        action="store_true",
        help="include Low in the new archive instead of borrowing 24 original trials",
    )
    args = parser.parse_args()
    run.check_source()
    winds.enable()
    winds.check_starts(sim.CASES)
    records = load(args.source, not args.fresh_low)
    export(records, args.output, interrupted(args.source, records))


if __name__ == "__main__":
    main()
