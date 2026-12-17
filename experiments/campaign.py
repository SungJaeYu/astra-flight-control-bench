"""Run the balanced expansion. The six protocol files and each command line stay unchanged."""

import json, subprocess, time, random, hashlib, sys, threading
from pathlib import Path
from src import fly
from concurrent.futures import ThreadPoolExecutor, as_completed

original_run = subprocess.run
local = threading.local()


def monitor(cmd, **kw):
    if cmd[:2] != ["codex", "exec"]:
        return original_run(cmd, **kw)
    to = kw.pop("timeout")
    if not kw.pop("capture_output"):
        raise RuntimeError("Expected the normal CLI capture mode")
    t0 = time.monotonic()
    eventlog = []
    with subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw
    ) as p:

        def grab():
            for line in p.stdout:
                eventlog.append((round(time.monotonic() - t0, 4), line))

        def stderr():
            errors.append(p.stderr.read())

        errors = []
        a = threading.Thread(target=grab)
        b = threading.Thread(target=stderr)
        a.start()
        b.start()
        try:
            p.wait(timeout=to)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            raise
        finally:
            a.join()
            b.join()
    meta = {"tool_events": [], "usage": {}, "errors": []}
    for t, line in eventlog:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        k = e.get("type")
        item = e.get("item", {})
        if k == "turn.completed":
            meta["usage"] = e.get("usage") or {}
        if k in ("turn.failed", "error"):
            meta["errors"].append(str(e.get("message", e.get("error", "")))[:185])
        if (
            k in ("item.started", "item.completed")
            and item.get("type") == "mcp_tool_call"
        ):
            meta["tool_events"].append(
                [
                    t,
                    k[5:],
                    (
                        item.get("arguments", {}).get("t")
                        if isinstance(item.get("arguments"), dict)
                        else None
                    ),
                ]
            )
    dest = Path("timing") / (local.key + ".json")
    dest.write_text(json.dumps(meta))
    return subprocess.CompletedProcess(
        cmd, p.returncode, "".join(l for t, l in eventlog), "".join(errors)
    )


def job(row):
    local.key = fly.key(*row)
    if fail.is_set():
        return False
    good = fly.one((Path("flights"), *row))
    if not good:
        fail.set()
    return good


def design():
    rng = random.Random(20261217)
    for r in range(3, 11):
        order = [(c, p, r) for c in "ABCD" for p in range(1, 4)]
        rng.shuffle(order)
        yield from order


def main():
    for line in (fly.HERE / "locked.sha256").read_text().splitlines():
        h, f = line.split()
        assert hashlib.sha256((fly.HERE / f).read_bytes()).hexdigest() == h
    assert (
        subprocess.check_output(["codex", "--version"], text=True)
        == Path("flights/CLI_VERSION").read_text()
    )
    for c, p, r in fly.plan():
        data = json.loads(Path("flights", fly.key(c, p, r) + ".json").read_text())
        assert (
            data["prompt"] == fly.initial(c, p) and data["status"] == "turn.completed"
        )
    todo = [
        row for row in design() if not Path("flights", fly.key(*row) + ".json").exists()
    ]
    Path("timing").mkdir(exist_ok=True)
    # Only observe CLI output. Preserve the pilot arguments and process environment.
    subprocess.run = monitor
    with ThreadPoolExecutor(
        max_workers=int(sys.argv[1]) if len(sys.argv) > 1 else 2
    ) as ex:
        jobs = [ex.submit(job, j) for j in todo]
        print(
            "audited",
            sum(f.result() for f in as_completed(jobs)),
            "of",
            len(jobs),
            flush=True,
        )


if __name__ == "__main__":
    fail = threading.Event()
    main()
