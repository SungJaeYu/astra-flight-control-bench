"""Describe observed client timing and CLI usage. No pricing assumptions."""

import csv
import math
from pathlib import Path
from statistics import median


def subset(rows, cases):
    return [r for r in rows if r["case"] in cases]


def values(rows, name):
    return [float(r[name]) for r in rows if r[name] != ""]


def describe(flights, actions, cases):
    rows = subset(flights, cases)
    gaps = sorted(values(subset(actions, cases), "decision_gap_s"))
    result = dict(
        cases=cases,
        n=len(rows),
        timed_flights=sum(bool(r["startup_to_first_action_s"]) for r in rows),
        token_flights=len(values(rows, "input_tokens")),
        gaps=len(gaps),
    )
    for col in [
        "wall_s",
        "commands",
        "startup_to_first_action_s",
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
    ]:
        v = values(rows, col)
        result[col + "_median"] = median(v) if v else None
    result["gap_median_s"] = median(gaps) if gaps else None
    result["gap_p95_s"] = gaps[math.ceil(0.95 * len(gaps)) - 1] if gaps else None
    result["gap_gt_2s"] = sum(g > 2 for g in gaps)
    return result


def main():
    folder = Path("results/low")

    def load(name):
        with (folder / name).open(newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    flights = load("flights.csv")
    commands = load("commands.csv")
    data = [
        describe(flights, commands, g) for g in ["A", "B", "C", "D", "AB", "CD", "ABCD"]
    ]
    with (folder / "resources.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


if __name__ == "__main__":
    main()
