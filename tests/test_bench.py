"""Offline scoring and log integrity tests. Run python -m unittest -v tests.test_bench."""

import copy
import gzip
import json
import unittest

from analysis.verify import compare_pair, replay
from src import ROOT, sim


class Thresholds(unittest.TestCase):
    """Exercise the scorer one step from each decision boundary."""

    def test_controls(self):
        sim.validate((-10, -40, 0, -15))
        sim.validate((18, 40, 1, 15))
        for bad in [(0, 40.01, 1, 0), (0, 0, float("nan"), 0), (0, 0, 0)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sim.validate(bad)

    def test_takeoff(self):
        def gate(**changes):
            pilot = sim.Plane("A")
            pilot.up = 2 * sim.RATE - 1
            sample = dict(
                pilot.curr,
                WOW=0,
                Ve=0,
                Vn=30,
                Vu=1,
                H=15.24,
                E=22.5,
                N=500,
                CAS=55,
                roll=-12,
                t=42,
            )
            sample.update(changes)
            return pilot.score(sample, pilot.curr)

        self.assertEqual(gate(), "pass")
        self.assertEqual(gate(CAS=54.99), "climb_slow")
        self.assertEqual(gate(E=22.51), "climb_offset")
        self.assertEqual(gate(roll=-12.01), "climb_bank")
        self.assertEqual(gate(H=15.23), "takeoff_timeout")
        self.assertEqual(gate(Vu=0), "takeoff_timeout")

    def test_first_contact_uses_previous_vertical_velocity(self):
        def contact(sink=2, arc=True, **changes):
            pilot = sim.Plane("C")
            pilot.accepted_arc = arc
            prior = dict(pilot.curr, Vn=28, Ve=0, Vu=-sink)
            now = dict(
                prior,
                WOW=1,
                left=1,
                right=0,
                nose=0,
                N=350,
                E=0,
                Vu=0,
                CAS=48,
                roll=7,
                t=47,
            )
            now.update(changes)
            return pilot.score(now, prior)

        self.assertIsNone(contact())
        self.assertEqual(contact(sink=2.01), "hard_touch")
        self.assertEqual(contact(arc=False), "arc_incomplete")
        self.assertEqual(contact(N=350.01), "long_landing")
        self.assertEqual(contact(left=0, nose=1), "nose_first")
        self.assertEqual(contact(roll=7.01), "touch_bank")
        self.assertEqual(contact(CAS=80.01), "touch_speed")

    def test_turn_gate_before_threshold(self):
        def accepted(north, banked):
            pilot = sim.Plane("C")
            pilot.rot = 160
            pilot.banked = banked
            sample = dict(pilot.curr, WOW=0, Ve=0, Vn=30, N=north, E=-80, roll=-12)
            pilot.score(sample, pilot.curr)
            return pilot.accepted_arc

        self.assertTrue(accepted(-1, 8 * sim.RATE - 1))
        self.assertFalse(accepted(0, 8 * sim.RATE - 1))
        self.assertFalse(accepted(-1, 8 * sim.RATE - 2))

    def test_bounce_and_rollout(self):
        def rollout(ticks, ground=0, air=0, wow=1):
            pilot = sim.Plane("C")
            pilot.td = {"t": 45}
            pilot.tick = 45 * sim.RATE + ticks
            pilot.air, pilot.ground = air, ground
            sample = dict(pilot.curr, WOW=wow, N=225, E=0, t=pilot.tick / sim.RATE)
            return pilot.score(sample, pilot.curr)

        self.assertEqual(rollout(60, air=59, wow=0), "bounce")
        self.assertIsNone(rollout(59, air=58, wow=0))
        self.assertIsNone(rollout(599, ground=598))
        self.assertIsNone(rollout(600, ground=118))
        self.assertEqual(rollout(600, ground=119), "pass")


class RecordedFlight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(ROOT / "data/low/events.jsonl.gz", "rt", encoding="utf-8") as f:
            cls.log = next(row["flight"] for row in map(json.loads, f) if row["id"] == "A1_1")

    def test_replay_twice(self):
        a = replay(self.log, "A", 1, 1)
        b = replay(self.log, "A", 1, 1)
        self.assertIsNone(compare_pair(a, b))
        self.assertEqual(a.results["result"], "pass")
        self.assertEqual(len(a.positions), 1 + a.results["ticks"])

    def test_changed_prompt(self):
        data = dict(self.log, prompt=self.log["prompt"] + " ")
        with self.assertRaisesRegex(ValueError, "prompt"):
            replay(data, "A", 1, 1)

    def test_changed_sensor(self):
        data = copy.deepcopy(self.log)
        data["items"][0][6][0]["text"] = "DONE"
        with self.assertRaisesRegex(ValueError, "response mismatch"):
            replay(data, "A", 1, 1)

    def test_changed_timestamp(self):
        data = copy.deepcopy(self.log)
        data["items"][0][3]["t"] = 2
        with self.assertRaisesRegex(ValueError, "timestamp"):
            replay(data, "A", 1, 1)

    def test_unexpected_tool(self):
        data = copy.deepcopy(self.log)
        data["items"][0][1] = "another_server"
        with self.assertRaisesRegex(ValueError, "unexpected event"):
            replay(data, "A", 1, 1)


if __name__ == "__main__":
    unittest.main()
