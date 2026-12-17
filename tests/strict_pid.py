"""Exact per-tick reference replay. Requires compatible JSBSim numerics."""

import json
import unittest
from experiments import bench
from src.controller import Pilot


class StrictReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bench.winds.enable()
        cls.pid = json.loads((bench.REFERENCE / "pid.json").read_text())

    def test_original_initial_panels(self):
        bench.winds.check_starts(bench.sim.CASES)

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
