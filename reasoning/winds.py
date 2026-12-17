"""Additional fixed east/west crosswinds, using the original servo and judge."""

from pathlib import Path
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


def enable():
    sim.CASES.update(EXTRA)
    sim.start = signed_start


if __name__ == "__main__":
    import sensor

    enable()
    sensor.make(sys.argv[1]).run(transport="stdio")
