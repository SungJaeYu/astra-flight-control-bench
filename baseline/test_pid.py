"""Offline regression tests against the published PID runs."""

import csv
import hashlib
import json
import unittest
from statistics import mean
from baseline import bench
from baseline.controller import Pilot, PID


def table(file):
    with (bench.HERE / file).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class TestReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bench.winds.enable()
        cls.pid = json.loads((bench.HERE / "pid.json").read_text())

    def test_pid_sign_and_clamp(self):
        loop = PID(2, 1, 3, 5)
        self.assertEqual(loop.update(4, -1), 10)
        self.assertEqual(loop.update(-6, 1), -14)

    def test_panel_only_determinism_and_replay(self):
        self.assertEqual(set(self.pid), set("ABCDEFGH"))
        for c, f in self.pid.items():
            with self.subTest(case=c):
                v = bench.sim.Plane(c)
                pilot = Pilot(v.land)
                self.assertEqual(len(f["actions"]), len(f["observations"]))
                for i, (a, panel) in enumerate(zip(f["actions"], f["observations"])):
                    self.assertFalse(v.result)
                    self.assertEqual(v.tick, 240 * i)
                    self.assertEqual(a[0], 2 * i)
                    self.assertEqual(len(panel), 14)
                    self.assertEqual(panel, v.panel())
                    self.assertEqual(
                        bench.fly.parse(pilot.command(tuple(panel))), a[1:]
                    )
                    v.apply(a[1:])
                self.assertEqual(v.result, f["result"])
                self.assertEqual(v.tick, f["ticks"])
                self.assertEqual(
                    bench.digest(
                        [[s[k] for k in bench.replay.FIELDS] for s in v.trace]
                    ),
                    f["path_sha256"],
                )
                if v.land:
                    self.assertTrue(v.accepted_arc)
                    self.assertEqual(v.td["sink"], f["sink"])
                    self.assertEqual(abs(v.td["N"] - 150), bench.error(f))
                else:
                    self.assertEqual(abs(v.curr["E"]), bench.error(f))

    def test_prompt_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "prompt mismatch"):
            bench.trial("C", 1, 1, dict(prompt="bad", prompt_sha256="bad"))

    def test_matches(self):
        pairs = table("pairs.csv")
        flights = table("../reasoning/flights.csv")
        self.assertEqual(len(pairs), 196)
        self.assertEqual(len({(r["astra_effort"], r["astra_id"]) for r in pairs}), 196)
        for a, b in zip(flights, pairs, strict=True):
            self.assertEqual(
                (a["effort"], a["id"], a["error_m"], a["result"]),
                (b["astra_effort"], b["astra_id"], b["astra_error_m"], b["astra_pass"]),
            )
            f = self.pid[a["case"]]
            self.assertEqual(float(b["pid_error_m"]), bench.error(f))
            self.assertEqual(b["pid_path_sha256"], f["path_sha256"])
        for s in table("summary.csv"):
            group = [
                r
                for r in pairs
                if r["task"] == s["task"]
                and ("core" if r["case"] in "ABCD" else "extra") == s["block"]
                and (
                    r["astra_effort"] == s["effort"]
                    or (s["effort"] == "six" and r["astra_effort"] != "persistent")
                )
            ]
            self.assertEqual(len(group), int(s["matched"]))
            for pilot in ["astra", "pid"]:
                self.assertAlmostEqual(
                    float(s[pilot + "_mae"]),
                    mean(float(r[pilot + "_error_m"]) for r in group),
                )

    def test_frozen_controller(self):
        summary = json.loads((bench.HERE / "checks.json").read_text())
        self.assertEqual(
            summary["controller_sha256"],
            hashlib.sha256((bench.HERE / "controller.py").read_bytes()).hexdigest(),
        )
        self.assertEqual(summary["distinct_paths"], 8)


if __name__ == "__main__":
    unittest.main()
