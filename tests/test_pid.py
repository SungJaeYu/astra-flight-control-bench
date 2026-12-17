"""Offline regression tests against the published PID runs."""

import csv
import hashlib
import json
import unittest
from unittest import mock
from statistics import mean
from experiments import bench
from src.controller import Pilot, PID


def table(file):
    with (bench.REFERENCE / file).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class TestReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bench.winds.enable()
        cls.pid = json.loads((bench.REFERENCE / "pid.json").read_text())

    def test_pid_sign_and_clamp(self):
        loop = PID(2, 1, 3, 5)
        self.assertEqual(loop.update(4, -1), 10)
        self.assertEqual(loop.update(-6, 1), -14)

    def test_commands_on_archived_panels(self):
        self.assertEqual(set(self.pid), set("ABCDEFGH"))
        for case, f in self.pid.items():
            pilot = Pilot(bench.sim.CASES[case][0])
            pairs = zip(f["actions"], f["observations"], strict=True)
            self.assertEqual(len(f["actions"]), (f["ticks"] + 239) // 240)
            for i, (action, panel) in enumerate(pairs):
                self.assertEqual(action[0], 2 * i)
                self.assertEqual(len(panel), 14)
                cmd = bench.fly.parse(pilot.command(tuple(panel)))
                for actual, recorded in zip(cmd, action[1:], strict=True):
                    self.assertAlmostEqual(actual, recorded, delta=1e-12)

    def test_fresh_flights(self):
        # The smoke run uses its own starts and never rewrites the archive.
        with mock.patch.object(bench.sim, "start", bench.winds.release_start):
            for case in "ABCDEFGH":
                with self.subTest(case=case):
                    v = bench.sim.Plane(case)
                    pilot = Pilot(v.land)
                    self.assertFalse(v.curr["strike"])
                    self.assertEqual(v.panel()[12], bench.sim.CASES[case][1])
                    while not v.result:
                        self.assertEqual(v.tick % 240, 0)
                        bench.fly.advance(v, bench.fly.parse(pilot.command(v.panel())))
                    self.assertEqual(v.result, "pass")

    def test_primary_comparison(self):
        rows = [r for r in table("pairs.csv")
                if r["case"] in "ABCD" and r["astra_effort"] != "persistent"]
        self.assertEqual(len(rows), 144)
        self.assertEqual(len({r["pid_path_sha256"] for r in rows}), 4)
        for task, a, b, closer in [("takeoff", 2.61, 2.98, 52), ("landing", 10.42, 2.14, 11)]:
            group = [r for r in rows if r["task"] == task]
            self.assertEqual(len(group), 72)
            self.assertTrue(all(r["astra_pass"] == r["pid_pass"] == "pass" for r in group))
            for pilot, expected in [("astra", a), ("pid", b)]:
                self.assertEqual(round(mean(float(r[pilot + "_error_m"]) for r in group), 2), expected)
            self.assertEqual(sum(float(r["astra_minus_pid_m"]) < 0 for r in group), closer)

    def test_prompt_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "prompt mismatch"):
            bench.trial("C", 1, 1, dict(prompt="bad", prompt_sha256="bad"))

    def test_matches(self):
        pairs = table("pairs.csv")
        flights = table("../astra/flights.csv")
        self.assertEqual(len(pairs), 196)
        self.assertEqual(len({(r["astra_effort"], r["astra_id"]) for r in pairs}), 196)
        for a, b in zip(flights, pairs, strict=True):
            self.assertEqual(
                (a["effort"], a["id"], a["error_m"], a["result"]),
                (b["astra_effort"], b["astra_id"], b["astra_error_m"], b["astra_pass"]),
            )
            self.assertEqual(a["case"], b["case"])
            f = self.pid[a["case"]]
            self.assertEqual(f["result"], b["pid_pass"])
            self.assertAlmostEqual(
                float(b["astra_minus_pid_m"]), float(a["error_m"]) - bench.error(f)
            )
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
        summary = json.loads((bench.REFERENCE / "checks.json").read_text())
        self.assertEqual(
            summary["controller_sha256"],
            hashlib.sha256((bench.ROOT / "src/controller.py").read_bytes()).hexdigest(),
        )
        self.assertEqual(summary["distinct_paths"], 8)


if __name__ == "__main__":
    unittest.main()
