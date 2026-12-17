"""Unit tests for the comparison extension. All tests run offline."""

from pathlib import Path
import copy
import gzip
import json
import tempfile
import unittest
from unittest import mock
from collections import Counter
import run, replay, winds
import fly, sim, verify


class MatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        winds.enable()
        cls.low = list(replay.read(replay.HERE.parent / "data/events.jsonl.gz"))

    def test_schedule(self):
        for levels in (run.EFFORTS, run.EFFORTS[:6], ["low"]):
            rows = list(run.design(levels))
            self.assertEqual(len(rows), 28 * len(levels))
            self.assertEqual(len(set(rows)), len(rows))
            self.assertEqual(rows, list(run.design(levels)))
            self.assertEqual(
                Counter((c, p) for _, c, p, _ in rows),
                Counter(
                    {
                        **{(c, p): 2 * len(levels) for c in "ABCD" for p in (1, 2, 3)},
                        **{(c, 2): len(levels) for c in "EFGH"},
                    }
                ),
            )
        self.assertEqual(
            [
                m["effort"]
                for m in json.loads((replay.HERE / "catalog.json").read_text())[
                    "supported_reasoning_levels"
                ]
            ],
            run.EFFORTS[:-1],
        )

    def test_frozen_prompts(self):
        run.check_source()
        for row in self.low:
            d = row["flight"]
            self.assertEqual(fly.initial(d["case"], d["level"]), d["prompt"])
        self.assertEqual(
            len({fly.initial(c, p) for _, c, p, _ in run.design(["low"])}), 16
        )

    def test_signs_and_initial_states(self):
        for c, (land, w) in sim.CASES.items():
            v = sim.Plane(c)
            self.assertEqual(v.panel()[12], w)
            if land:
                self.assertEqual(v.panel()[:4], [-480, -600, 80, w])
                self.assertEqual(v.panel()[6], 70)
                self.assertEqual(v.panel()[11], 0)
            else:
                self.assertEqual(v.panel()[11], 1)
            for i in range(2):
                v.apply([4.3, 0, 0.59, 0] if land else [2, 0, 1, 0])
                self.assertEqual(v.tick, 240 * (i + 1))
                self.assertEqual(v.panel()[12], w)

    def test_tampering(self):
        row = copy.deepcopy(self.low[0])
        d = row["flight"]
        d["items"][0][6][0]["text"] = "DONE"
        with self.assertRaisesRegex(ValueError, "simulator response mismatch"):
            verify.replay(d, d["case"], d["level"], d["repeat"])
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "changed.gz"
            path.write_bytes(gzip.compress(json.dumps(row).encode()))
            with self.assertRaisesRegex(ValueError, "invalid archived flight"):
                list(replay.read(path))

    def test_no_repeat_of_scored_attempt(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "low/flights/A1_1.json"
            p.parent.mkdir(parents=True)
            d = dict(self.low[0]["flight"], exit=-9, status="no_turn")
            d["items"] = d["items"][:-1]
            p.write_text(json.dumps(d))
            run.archive_interrupted(Path(td))
            self.assertTrue(p.is_file())
            row = dict(self.low[0], effort="low", flight=d)
            self.assertFalse(replay.inspect(row)[0]["cli_completed"])
            with self.assertRaises(ValueError):
                verify.replay(d, "A", 1, 1)
            d["items"][-1][6][0]["text"] = "NO TERMINAL EVENT"
            p.write_text(json.dumps(d))
            with self.assertRaisesRegex(ValueError, "Already scored"):
                run.archive_interrupted(Path(td))
            self.assertTrue(p.is_file())

    def test_requested_cli_arguments(self):
        # Only exercise process construction. Block all CLI execution, including --version.
        seen = []

        def intercept(cmd, **kw):
            seen.append(
                (
                    run.local.effort,
                    run.local.case,
                    cmd,
                    kw["cwd"],
                    kw["env"]["CODEX_HOME"],
                )
            )
            raise RuntimeError("offline")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "auth.json").touch()
            with mock.patch.dict("os.environ", {"CODEX_HOME": td}), mock.patch.object(
                run.subprocess, "check_output", return_value="cli"
            ), mock.patch.object(
                run.campaign, "monitor", side_effect=intercept
            ), mock.patch(
                "builtins.print"
            ):
                for i, e in enumerate(run.EFFORTS):
                    for c in ("B", "F"):
                        with mock.patch.object(
                            run, "design", return_value=[(e, c, 2, 1)]
                        ):
                            run.collect(root / f"batch{i}{c}", [e], 1, spacing=0)
        self.assertEqual(len(seen), 14)
        self.assertEqual(len({entry[3] for entry in seen}), 14)
        self.assertEqual(len({entry[4] for entry in seen}), 14)
        for e, c, cmd, cwd, state in seen:
            self.assertEqual(
                cmd[:4], ["codex", "exec", "--ephemeral", "--ignore-user-config"]
            )
            self.assertIn(f'model_reasoning_effort="{e}"', cmd)
            for option in (
                "project_doc_max_bytes=0",
                "memories.use_memories=false",
                "memories.generate_memories=false",
                "read-only",
            ):
                self.assertIn(option, cmd)
            self.assertEqual(cmd[-1], fly.initial(c, 2))
            mcp = [v for v in cmd if v.startswith("mcp_servers.instrument.args=")]
            self.assertEqual(len(mcp), 1)
            script, case = json.loads(mcp[0].split("=", 1)[1])
            self.assertEqual(Path(script).name, "sensor.py" if c == "B" else "winds.py")
            self.assertEqual(case, c)


if __name__ == "__main__":
    unittest.main()
