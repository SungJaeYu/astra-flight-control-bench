"""Create a sanitized, lossless archive of the benchmark CLI events."""

import argparse
import gzip, hashlib, json
from pathlib import Path
import run
import fly
from verify import require

HERE = Path(__file__).resolve().parent


def pack_record(e, raw, timing):
    require(
        set(raw)
        == set(
            "thread status exit wall_s rollouts items diagnostic prompt prompt_sha256 case level repeat".split()
        ),
        "unexpected flight fields",
    )
    require(
        not raw["diagnostic"] and not raw["rollouts"],
        "unexpected diagnostic or rollout",
    )
    for a in raw["items"]:
        require(
            (a[0] == "msg" and isinstance(a[1], str))
            or (a in (["error"], ["reasoning"]))
            or (
                a[:3] == ["mcp", "instrument", "observe"]
                and a[4:6] == ["completed", "None"]
            ),
            "inspect unexpected event before publication",
        )
    require(
        isinstance(timing, dict)
        and set(timing) <= set(("usage", "tool_events", "errors")),
        "unexpected timing",
    )
    public = {k: timing[k] for k in ("tool_events", "usage")}
    body = json.dumps(raw, ensure_ascii=False, indent=1).encode("utf8")
    return dict(
        effort=e,
        id=fly.key(raw["case"], raw["level"], raw["repeat"]),
        flight=raw,
        sha256=hashlib.sha256(body).hexdigest(),
        timing=public,
    )


def compress(rows):
    return gzip.compress(
        (
            "".join(
                json.dumps(x, separators=(",", ":"), allow_nan=False) + "\n"
                for x in rows
            )
        ).encode("utf8"),
        mtime=0,
    )


def pack(source, dest, reuse):
    run.check_source()
    completed = []
    for e, c, p, r in sorted(run.design(run.EFFORTS)):
        if reuse and e == "low" and c in "ABCD":
            continue
        f = source / e / "flights" / (fly.key(c, p, r) + ".json")
        t = source / e / "timing" / f.name
        data = json.loads(f.read_text())
        require(
            (data["status"] == "turn.completed" and data["exit"] == 0)
            or run.simulator_done(data),
            "check " + str(f),
        )
        x = pack_record(e, data, json.loads(t.read_text()))
        require(
            x["id"] == f.stem
            and x["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest(),
            str(f),
        )
        completed.append(x)
    partial = []
    for f in sorted((source / "interrupted").glob("*/*.json")):
        raw = json.loads(f.read_text())
        partial.append(pack_record(f.parent.name, raw["flight"], raw["timing"]))
    dest.mkdir(parents=True, exist_ok=True)
    for name, records in [("events", completed), ("interrupted", partial)]:
        (dest / (name + ".jsonl.gz")).write_bytes(compress(records))
        print(name, len(records))
    (dest / "CLI_VERSION").write_bytes((source / "CLI_VERSION").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--reuse-low", action="store_true")
    args = parser.parse_args()
    pack(args.source, args.dest, args.reuse_low)
