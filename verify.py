"""Offline replay of isolated flight logs. This program never calls the model.

Run from the repository root. Add --partial during a campaign to permit missing
files. Incomplete or inconsistent files still fail. For the released results,
add --results-csv results/flights.csv to check the published score table.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from fly import TOOL
from protocol import panel, prompt
from sim import CASES, RATE, Plane, validate


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass
class Replay:
    thread: str
    prompt_hash: str
    commands: list
    observations: list
    positions: list
    results: dict


def replay(record, case, level, repeat):
    """Replay in a new JSBSim instance and compare every visible response."""
    require(
        record["status"] == "turn.completed" and record["exit"] == 0,
        "incomplete CLI process",
    )
    events = record["items"]
    require(events and events[-1] == ["msg", "DONE"], "missing closing message")
    return replay_controls(record, case, level, repeat, events[:-1])


def replay_controls(record, case, level, repeat, events):
    """Check the entire simulator exchange independently of CLI acknowledgement."""
    require(record["rollouts"] == 0, "unexpected session files")
    thread = record["thread"]
    require(
        re.fullmatch("[0-9a-f]{16}", thread)
        and thread != hashlib.sha256(b"").hexdigest()[:16],
        "missing thread",
    )
    require(
        (record["case"], record["level"], record["repeat"]) == (case, level, repeat),
        "metadata does not match filename",
    )

    aircraft = Plane(case)
    message = prompt(case, level, aircraft.panel(), TOOL)
    digest = hashlib.sha256(message.encode()).hexdigest()
    require(
        record["prompt"] == message and record["prompt_sha256"] == digest,
        "unexpected prompt, initial observation or digest",
    )

    commands, observations = [], []
    for step, event in enumerate(events):
        t = 2 * step
        require(
            aircraft.result is None and aircraft.tick == t * RATE,
            f"command after simulator termination at t={t}",
        )
        require(
            len(event) == 7
            and event[:3] == ["mcp", "instrument", "observe"]
            and event[4:6] == ["completed", "None"],
            f"unexpected event at t={t}",
        )
        args = event[3]
        require(
            args.keys() == {"p", "r", "T", "g", "t"}
            and type(args["t"]) is int
            and args["t"] == t,
            f"bad command schema or timestamp at t={t}",
        )
        action = tuple(args[k] for k in ("p", "r", "T", "g"))
        require(
            all(type(x) in (int, float) for x in action),
            f"non-numeric command at t={t}",
        )
        validate(action)
        observations.append(aircraft.panel())
        commands.append(action)
        aircraft.apply(action)
        expected = "DONE" if aircraft.result else panel(t + 2, aircraft.panel())
        require(
            event[6] == [{"type": "text", "text": expected}],
            f"simulator response mismatch after t={t}",
        )

    require(aircraft.result is not None, "flight ended before a terminal score")
    require(len(aircraft.trace) == aircraft.tick + 1, "missing simulator ticks")
    positions = [(s["E"], s["N"], s["H"]) for s in aircraft.trace]
    event = aircraft.td if aircraft.land else aircraft.off
    climbed = not aircraft.land and (
        aircraft.result == "pass" or aircraft.result.startswith("climb_")
    )
    results = {
        "result": aircraft.result,
        "commands": len(commands),
        "ticks": aircraft.tick,
        "t_end": aircraft.curr["t"],
        "end_E": aircraft.curr["E"],
        "end_N": aircraft.curr["N"],
        "takeoff_error": abs(aircraft.curr["E"]) if climbed else None,
        "event_E": event["E"] if event else None,
        "event_N": event["N"] if event else None,
        "abs_aim_error": abs(event["N"] - 150) if aircraft.td else None,
        "sink": event["sink"] if aircraft.td else None,
    }
    return Replay(thread, digest, commands, observations, positions, results)


def compare_pair(a, b):
    """Return the first divergent command time, or None for identical commands."""
    require(a.prompt_hash == b.prompt_hash, "prompts differ within a condition")
    require(a.observations[0] == b.observations[0], "initial instruments differ")
    for i, (u, v) in enumerate(itertools.zip_longest(a.commands, b.commands)):
        require(
            u is not None and v is not None, "identical prefix terminated differently"
        )
        require(
            a.observations[i] == b.observations[i],
            "observations diverged before commands",
        )
        if u != v:
            return 2 * i
    require(a.positions == b.positions, "same commands produced different positions")
    require(a.results == b.results, "same commands produced different scores")
    return None


def check_table(path, replays):
    with Path(path).open(encoding="utf-8-sig", newline="") as fd:
        seen = set()
        for row in csv.DictReader(fd):
            key = row["case"], int(row["info"]), int(row["repeat"])
            require(key in replays and key not in seen, f"unexpected result row {key}")
            seen.add(key)
            for field, expected in replays[key].items():
                value = row[field]
                if expected is None:
                    matches = not value
                elif isinstance(expected, str):
                    matches = value == expected
                else:
                    matches = math.isclose(
                        float(value), expected, abs_tol=1e-9, rel_tol=1e-12
                    )
                require(matches, f"{key} {field} differs from replay")
        require(seen == replays.keys(), "missing result rows")


def verify(folder, repeats=10, partial=False, results_csv=None):
    """Measure all unordered pairs within each fixed scenario and prompt."""
    folder = Path(folder)
    require(repeats > 0, "expected repeats must be positive")
    design = list(itertools.product(CASES, (1, 2, 3)))
    expected = {f"{c}{l}_{i}.json" for c, l in design for i in range(1, repeats + 1)}
    present = {p.name for p in folder.glob("*.json")}
    require(present, "no flight logs")
    require(present <= expected, f"unexpected files {sorted(present - expected)[:4]}")
    require(
        partial or present == expected, f"missing {len(expected - present)} flight logs"
    )
    threads, results = set(), {}
    outcomes, divergence, match, cells = Counter(), Counter(), Counter(), {}
    for case, level in design:
        group = []
        for i in range(1, repeats + 1):
            name = f"{case}{level}_{i}.json"
            if name not in present:
                continue
            try:
                run = replay(
                    json.loads((folder / name).read_text(encoding="utf-8")),
                    case,
                    level,
                    i,
                )
                require(run.thread not in threads, "reused thread")
            except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
                raise ValueError(f"{name} {exc}") from exc
            threads.add(run.thread)
            results[case, level, i] = run.results
            group.append(run)
            outcomes[run.results["result"]] += 1
        cells[f"{case}{level}"] = {
            "n": len(group),
            "passes": sum(r.results["result"] == "pass" for r in group),
            "unique_controls": len({tuple(r.commands) for r in group}),
        }
        for a, b in itertools.combinations(group, 2):
            t = compare_pair(a, b)
            divergence[str(t) if t is not None else "identical"] += 1
            match["first_command"] += t != 0
            match["all_commands"] += t is None
            match["all_observations"] += a.observations == b.observations
            match["all_positions_120hz"] += a.positions == b.positions
            match["same_pass_fail"] += (a.results["result"] == "pass") == (
                b.results["result"] == "pass"
            )
    if results_csv:
        check_table(results_csv, results)
    return {
        "complete": present == expected,
        "flights": len(results),
        "unique_threads": len(threads),
        "commands": sum(r["commands"] for r in results.values()),
        "ticks": sum(r["ticks"] for r in results.values()),
        "outcomes": dict(outcomes),
        "pairs": sum(divergence.values()),
        "matching_pairs": dict(match),
        "first_command_difference_s": dict(divergence),
        "results_csv_checked": bool(results_csv),
        "conditions": cells,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flights", type=Path, default=Path("flights"))
    parser.add_argument("--expected-repeats", type=int, default=10)
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--results-csv", type=Path)
    args = parser.parse_args()
    try:
        result = verify(
            args.flights, args.expected_repeats, args.partial, args.results_csv
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Verification failed. {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
