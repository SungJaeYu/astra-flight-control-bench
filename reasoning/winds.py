"""Additional fixed east/west crosswinds, using the original servo and judge."""

from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent if (HERE.parent / "sim.py").exists() else HERE))
import engine, sim

EXTRA = {"E": (False, -3), "F": (True, -3), "G": (False, 6), "H": (True, 6)}


def signed_start(land, wind):
    if not (land and wind < 0):
        return engine.start(land, wind)
    # JSBSim takes wind magnitude as non-negative. Mirror the positive
    # downwind initial condition and set the direction before run_ic.
    x = engine.start(True, abs(wind))
    x["ic/vw-mag-fps"] = abs(wind) / 0.3048
    x["ic/vw-dir-deg"] = 270
    x["ic/ve-fps"] = wind / 0.3048
    x.run_ic()
    x["atmosphere/wind-east-fps"] = wind / 0.3048
    return x


def release_start(land, wind):
    """Independent smoke test only. Apply takeoff wind at release."""
    if land:
        return signed_start(land, wind)
    x = engine.start(False, 0)
    brakes = ["fcs/left-brake-cmd-norm", "fcs/right-brake-cmd-norm"]
    for key in brakes:
        x[key] = 1
    x["atmosphere/wind-east-fps"] = wind / 0.3048
    # One held tick updates airspeed before the first panel is sampled.
    if not x.run():
        raise RuntimeError("JSBSim stopped before brake release")
    for key in brakes:
        x[key] = 0
    return x


def check_starts(cases):
    """Reject an incompatible comparison before launching any model process."""
    reference = json.loads((HERE.parent / "baseline/pid.json").read_text())
    issues = []
    for case in sorted(set(cases)):
        v = sim.Plane(case)
        if v.curr["strike"]:
            issues.append(f"{case}: structure contact before first command")
        elif v.panel() != reference[case]["observations"][0]:
            issues.append(f"{case}: initial panel differs from archived PID")
    if issues:
        raise ValueError("Incompatible JSBSim start. " + ". ".join(issues))


def enable():
    sim.CASES.update(EXTRA)
    sim.start = signed_start


if __name__ == "__main__":
    import sensor

    enable()
    sensor.make(sys.argv[1]).run(transport="stdio")
