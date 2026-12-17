"""Conditional mean differences for the four tested initial conditions.

Resample whole flights independently within each case and prompt. Do not
bootstrap command rows or pairs. Intervals are descriptive, unadjusted
percentile intervals for the observed cells only.
"""

from collections import defaultdict
from csv import DictReader, DictWriter
from itertools import combinations
from pathlib import Path
from random import Random
from statistics import mean
import argparse


def contrast(reference, candidate, rng, draws=20000):
    if not reference or not candidate:
        return None, None, None
    n = len(reference)
    m = len(candidate)
    points = sorted(
        sum(rng.choices(candidate, k=m)) / m - sum(rng.choices(reference, k=n)) / n
        for _ in range(draws)
    )
    return (
        mean(candidate) - mean(reference),
        points[draws // 40 - 1],
        points[-draws // 40 - 1],
    )


def build(folder):
    rng = Random(20261217)
    cells = defaultdict(list)
    with (folder / "flights.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in DictReader(f):
            if row["error_m"]:
                cells[row["case"], int(row["info"])].append(float(row["error_m"]))
    results = []

    def add(a, b, change):
        u, v = cells[a], cells[b]
        delta, lo, hi = contrast(u, v, rng)
        results.append(
            dict(
                mission="takeoff" if a[0] in "AB" else "landing",
                factor=change,
                reference=a[0] + str(a[1]),
                candidate=b[0] + str(b[1]),
                n_reference=len(u),
                n_candidate=len(v),
                delta_mae_m=delta,
                boot_p025_m=lo,
                boot_p975_m=hi,
            )
        )

    for c in "ABCD":
        for i, j in combinations((1, 2, 3), 2):
            add((c, i), (c, j), "prompt")
    for calm, wind in ("AB", "CD"):
        for i in range(1, 4):
            add((calm, i), (wind, i), "wind")
    with (folder / "contrasts.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default=Path("results/low"), type=Path)
    build(p.parse_args().out)
