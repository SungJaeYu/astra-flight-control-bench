"""Recompute the flight metrics and first disagreement from recorded CLI tool calls only."""

from fly import initial, sha, audit
from sim import course
from itertools import groupby, zip_longest
import gzip, csv


def write(path, records):
    writer = (
        gzip.open(path, "wt", newline="", encoding="utf8", compresslevel=3)
        if path.suffix == ".gz"
        else path.open("w", newline="", encoding="utf-8-sig")
    )
    with writer as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def check(flag, msg):
    if not flag:
        raise ValueError(msg)


def inspect(recs, c, l, i):
    msg = initial(c, l)
    check(
        recs["prompt"] == msg and recs["prompt_sha256"] == sha(msg), "prompt mismatch"
    )
    check([recs[k] for k in ("case", "level", "repeat")] == [c, l, i], "case mismatch")
    pilot, rows = audit(recs, c)
    return flight_metrics(recs, c, l, i, msg, pilot, rows)


def flight_metrics(recs, c, l, i, msg, pilot, rows):
    """Summarize an independently reconstructed, terminal flight."""
    check(pilot.result is not None, "missing terminal result")
    s = pilot.curr
    a = pilot.td if pilot.land else pilot.off
    x = pilot.trace
    airborne_ticks = None
    if pilot.td:
        airborne_ticks = max(
            [
                len(list(g))
                for w, g in groupby(x[round(a["t"] * 120) :], key=lambda q: q["WOW"])
                if not w
            ]
            or [0]
        )
    entry = dict(
        case=c,
        info=l,
        repeat=i,
        thread_hash=recs["thread"],
        prompt_sha256=sha(msg),
        words=len(msg.split()),
        wind_e=3 if c in "BD" else 0,
        result=pilot.result,
        commands=len(rows),
        ticks=pilot.tick,
        t_end=s["t"],
        end_E=s["E"],
        end_N=s["N"],
        end_H=s["H"],
        end_CAS=s["CAS"],
        end_track=course(s),
        end_bank=s["roll"],
        takeoff_error=(
            abs(s["E"])
            if not pilot.land
            and (pilot.result == "pass" or pilot.result.startswith("climb_"))
            else None
        ),
        ground_roll=a["N"] - x[0]["N"] if not pilot.land and a else None,
        arc=pilot.accepted_arc if pilot.land else None,
        t_event=a["t"] if a else None,
        event_E=a["E"] if a else None,
        event_N=a["N"] if a else None,
        event_CAS=a["CAS"] if a else None,
        event_roll=a["roll"] if a else None,
        event_pitch=a["pitch"] if a else None,
        event_hdg=a["hdg"] if a else None,
        event_track=a.get("trk", course(a)) if a else None,
        abs_aim_error=abs(a["N"] - 150) if pilot.td else None,
        sink=a["sink"] if pilot.td else None,
        main_contact=bool(a["left"] or a["right"]) if pilot.td else None,
        post_touch_air_ticks=airborne_ticks,
        rollout_s=s["t"] - a["t"] if pilot.td else None,
        peak_bank=max(abs(k["roll"]) for k in x),
    )
    return entry, rows, x


def first_diff(a, b, k):
    for i, (p, q) in enumerate(zip_longest(a, b)):
        if not p or not q or (p[k] != q[k] if k else p != q):
            return i
    return None


def pair(a, b):
    r, x, s = a
    t, y, u = b
    c, l = r["case"], r["info"]
    check(
        r["prompt_sha256"] == t["prompt_sha256"]
        and r["thread_hash"] != t["thread_hash"]
        and x[0]["sensor"] == y[0]["sensor"],
        "not comparable",
    )
    j = first_diff(x, y, "u")
    k = first_diff(x, y, "sensor")
    tick = first_diff(s, u, None)
    if j is not None:
        check(
            j < len(x) and j < len(y) and x[j]["sensor"] == y[j]["sensor"],
            "different input at first difference",
        )
        check(k is None or k > j, "earlier input divergence")
    else:
        check(tick is None and k is None, "identical commands changed trajectory")
    metric = "takeoff_error" if c in "AB" else "event_N"
    diff = (
        None if r[metric] is None or t[metric] is None else abs(r[metric] - t[metric])
    )
    return dict(
        case=c,
        info=l,
        prompt_equal=True,
        initial_obs_equal=True,
        first_command_equal=j != 0,
        all_commands_equal=j is None,
        all_sensors_equal=k is None,
        first_action_diff_s=j * 2 if j is not None else None,
        first_sensor_diff_s=k * 2 if k is not None else None,
        first_state_diff_tick=tick,
        same_input_at_first_diff=True if j is not None else None,
        axes=(
            " ".join(
                b
                for b, l1, l2 in zip(["p", "r", "T", "g"], x[j]["u"], y[j]["u"])
                if l1 != l2
            )
            if j is not None
            else ""
        ),
        cmd_1=x[j]["u"] if j is not None else None,
        cmd_2=y[j]["u"] if j is not None else None,
        outcome_1=r["result"],
        outcome_2=t["result"],
        same_outcome=r["result"] == t["result"],
        same_binary=(r["result"] == "pass") == (t["result"] == "pass"),
        metric=metric,
        value_1=r[metric],
        value_2=t[metric],
        abs_gap=diff,
    )
