"""Start isolated model flights. Requires CLI subscription usage. See README before running."""

import argparse
import hashlib, json, random, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from experiments import campaign
from experiments.campaign import local
from src import fly, sim, winds

EFFORTS = "low medium high xhigh max ultra persistent".split()


def design(levels, repeats=2, block="both"):
    rng = random.Random(20261218)
    if block != "extra":
        for i in range(1, repeats + 1):
            rows = [(c, p, i) for c in "ABCD" for p in (1, 2, 3)]
            rng.shuffle(rows)
            for ix in range(len(rows)):
                batch = [
                    (e, *rows[(ix + 3 * j) % len(rows)]) for j, e in enumerate(levels)
                ]
                rng.shuffle(batch)
                yield from batch
    if block != "core":
        extra = [(e, c, 2, 1) for e in levels for c in "EFGH"]
        rng.shuffle(extra)
        yield from extra


def simulator_done(data):
    events = data["items"]
    return bool(
        events
        and len(events[-1]) == 7
        and events[-1][:3] == ["mcp", "instrument", "observe"]
        and events[-1][4:6] == ["completed", "None"]
        and events[-1][6] == [{"type": "text", "text": "DONE"}]
        and data["status"] == "no_turn"
        and data["exit"] == -9
    )


def archive_interrupted(out):
    """Preserve externally interrupted partial attempts only if no simulator verdict exists."""
    winds.enable()
    for f in sorted(out.glob("*/flights/*.json")):
        data = json.loads(f.read_text())
        if data["status"] == "turn.completed":
            continue
        if data["exit"] != -9 or data["status"] != "no_turn":
            raise ValueError(
                f"Unexpected process status at {f}. Inspect it before continuing."
            )
        v = sim.Plane(data["case"])
        for e in data["items"]:
            if e[0] == "msg":
                continue  # No physical action
            if e in (["error"], ["reasoning"]):
                continue  # Type-only marker, no tool call
            if e[:3] != ["mcp", "instrument", "observe"] or e[3]["t"] * 120 != v.tick:
                raise ValueError(f"Inspect the interrupted events in {f}")
            v.apply([e[3][k] for k in "prTg"])
        if v.result and simulator_done(data):
            print(
                "Keeping terminal simulator result despite missing CLI acknowledgement",
                f,
                flush=True,
            )
            continue
        if v.result:
            raise ValueError(f"Already scored {f}. Do not repeat.")
        target = out / "interrupted" / f.parent.parent.name
        target.mkdir(exist_ok=True, parents=True)
        n = 1
        while (target / f"{f.stem}.{n}.json").exists():
            n += 1
        tm = f.parent.parent / "timing" / f.name
        obj = dict(flight=data, timing=json.loads(tm.read_text()))
        with (target / f"{f.stem}.{n}.json").open("x") as fp:
            json.dump(obj, fp)
        tm.unlink()
        f.unlink()
        print(
            "ARCHIVED", target.name, f.stem, len(data["items"]), "commands", flush=True
        )


def check_source():
    for line in (fly.HERE / "locked.sha256").read_text().splitlines():
        digest, filename = line.split()
        if hashlib.sha256((fly.HERE / filename).read_bytes()).hexdigest() != digest:
            raise ValueError("Frozen file changed: " + filename)


def collect(
    out, levels, workers, block="both", repeats=2, spacing=6.0, existing_low=False
):
    if not levels or not set(levels) <= set(EFFORTS) or len(set(levels)) != len(levels):
        raise ValueError(levels)
    check_source()
    winds.enable()
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = subprocess.check_output(["codex", "--version"], text=True)
    vf = out / "CLI_VERSION"
    if vf.exists() and vf.read_text() != version:
        raise ValueError("CLI changed")
    vf.write_text(version)
    for e in levels:
        for folder in ["flights", "timing"]:
            (out / e / folder).mkdir(exist_ok=True, parents=True)
    # Keep the CLI isolation and prompt logic in one place. Change just the
    # effort flag, and load the signed-wind initialization for E through H.
    orig = campaign.original_run

    def monitor(cmd, **kw):
        if cmd[:2] != ["codex", "exec"]:
            return orig(cmd, **kw)
        cmd = list(cmd)
        cmd[cmd.index('model_reasoning_effort="low"')] = (
            f'model_reasoning_effort="{local.effort}"'
        )
        if local.case in winds.EXTRA:
            idx = next(
                i
                for i, s in enumerate(cmd)
                if s.startswith("mcp_servers.instrument.args=")
            )
            cmd[idx] = "mcp_servers.instrument.args=" + json.dumps(
                [str(winds.HERE / "winds.py"), local.case]
            )
        return campaign.monitor(cmd, **kw)

    subprocess.run = monitor
    lock = threading.Lock()
    last = 0

    def job(row):
        nonlocal last
        e, c, p, i = row
        with lock:
            if (out / "PAUSE").exists():
                return 0
            time.sleep(max(0, spacing + last - time.monotonic()))
            last = time.monotonic()
        local.effort = e
        local.case = c
        local.key = str(out / e / "timing" / fly.key(c, p, i))
        print("SUBMIT", e, fly.key(c, p, i), time.strftime("%T"), flush=True)
        ok = fly.one((out / e / "flights", c, p, i))
        print("CHECK", e, fly.key(c, p, i), ok, time.strftime("%T"), flush=True)
        if not ok:
            f = out / e / "flights" / (fly.key(c, p, i) + ".json")
            if not f.exists() or json.loads(f.read_text())["exit"] != -9:
                (out / "PAUSE").touch()
        return int(ok)

    todo = [
        row
        for row in design(levels, repeats, block)
        if not (existing_low and row[0] == "low" and row[1] in "ABCD")
        and not (out / row[0] / "flights" / (fly.key(*row[1:]) + ".json")).exists()
    ]
    try:
        winds.check_starts(row[1] for row in todo)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            print("verified", sum(pool.map(job, todo)), "out of", len(todo))
    finally:
        subprocess.run = orig


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--levels", nargs="+", choices=EFFORTS, default=EFFORTS)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--block", choices=["core", "extra", "both"], default="both")
    parser.add_argument("--spacing", type=float, default=6.0)
    parser.add_argument(
        "--reuse-low",
        action="store_true",
        help="Skip Low A–D when using the original two repeats",
    )
    parser.add_argument("--archive-interrupted", action="store_true")
    a = parser.parse_args()
    if a.archive_interrupted:
        archive_interrupted(a.out)
    collect(
        a.out,
        a.levels,
        a.workers,
        block=a.block,
        spacing=a.spacing,
        existing_low=a.reuse_low,
    )
