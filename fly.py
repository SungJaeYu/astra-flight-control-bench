"""Run each flight in its own short-lived CLI process. Only the simulator exchanges data with the pilot."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess, json, time, os, sys, hashlib, threading, traceback
from isolate import invoke
from protocol import Plane, prompt, panel, advance, parse

HERE = Path(__file__).resolve().parent
TOOL = "Your only interface is the instrument observe tool. Call it exactly once per current integer t with t and your four numbers p,r,T,g. The tool returns the next single observation. Wait for it before each new decision. Use no other tools. Do not output progress reports or explanations. Continue until DONE and reply only DONE."


def initial(c, l):
    return prompt(c, l, Plane(c).panel(), TOOL)


def sha(s):
    return hashlib.sha256(s.encode("utf8")).hexdigest()


def key(c, l, i):
    return f"{c}{l}_{i}"


def plan():
    return [
        (c, l, i)
        for i in (1, 2)
        for l in ((1, 2, 3) if i == 1 else (3, 2, 1))
        for c in ("CADB" if i == 1 else "DBCA")
    ]


def audit(result, c):
    v = Plane(c)
    rows = []
    for item in result["items"]:
        if item[0] == "msg":
            continue
        if item[:3] != ["mcp", "instrument", "observe"] or item[4] != "completed":
            raise ValueError("unexpected tool or execution error")
        args = item[3]
        if (
            set(args) != {"p", "r", "T", "g", "t"}
            or args["t"] != 2 * len(rows)
            or v.result
        ):
            raise ValueError("out of sequence")
        u = parse([args[k] for k in "prTg"])
        z = v.panel()
        nxt = advance(v, u)
        wanted = "DONE" if nxt is None else panel(2 * len(rows) + 2, nxt)
        actual = [b.get("text") for b in item[6] if b.get("type") == "text"]
        if actual != [wanted]:
            raise ValueError(
                "mismatch at "
                + str(args["t"])
                + " "
                + repr(actual)[:210]
                + " vs "
                + wanted
            )
        rows.append(dict(t=args["t"], sensor=z, u=u, next=nxt))
    if (
        not v.result
        or result["exit"] != 0
        or result["status"] != "turn.completed"
        or result["rollouts"] != 0
    ):
        raise ValueError("incomplete session")
    return v, rows


def one(args):
    out, c, l, i = args
    name = key(c, l, i)
    dest = out / (name + ".json")
    msg = initial(c, l)
    if dest.exists():
        raise FileExistsError(name)
    print("START", name, flush=True)
    try:
        r = invoke(msg, timeout=1200, server=[HERE / "sensor.py", c])
        r.update(prompt=msg, prompt_sha256=sha(msg), case=c, level=l, repeat=i)
        dest.write_text(json.dumps(r, ensure_ascii=False, indent=1))
        v, rows = audit(r, c)
        print(
            "END",
            name,
            v.result,
            len(rows),
            round(v.curr["E"], 3),
            round(v.curr["N"], 2),
            r["wall_s"],
            flush=True,
        )
        return True
    except Exception as e:
        print("ERROR", name, type(e).__name__, str(e)[:280], flush=True)
        return False


if __name__ == "__main__":
    out = Path("flights")
    out.mkdir(exist_ok=True)
    (out / "CLI_VERSION").write_text(
        subprocess.check_output(["codex", "--version"], text=True)
    )
    schedule = [
        (out, c, l, i)
        for c, l, i in plan()
        if not (out / (key(c, l, i) + ".json")).exists()
    ]
    if len(sys.argv) > 1:
        schedule = [a for a in schedule if key(*a[1:]) in sys.argv[1:]]
    with ThreadPoolExecutor(max_workers=6) as ex:
        print("fully verified", sum(ex.map(one, schedule)), "of", len(schedule))
