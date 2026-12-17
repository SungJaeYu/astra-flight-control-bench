# Finding your way around the benchmark

[Overview](../README.md) · [한국어](../README.ko.md) · [Live replay](https://sungjaeyu.github.io/astra-flight-control-bench/)

| Question | Where to look |
|---|---|
| How does PID compare? | [Methods and wind results](../baseline/README.md), [controller](../baseline/controller.py), [matched results](../baseline/pairs.csv) |
| What could the pilot see? | [Prompt construction](../protocol.py), [original prompts](../results/prompts.json), [instrument tool](../sensor.py) |
| Who controlled the aircraft? | [Targets and servos](../engine.py), [JSBSim and scoring](../sim.py), [additional winds](../reasoning/winds.py) |
| How was each session isolated? | [Process launch](../isolate.py) and [session design](../PROTOCOL.md#session-isolation-and-audit-boundary) |
| How do I audit all 196 flights? | [Instructions](../reasoning/README.md#offline-verification), [replay code](../reasoning/replay.py), [recorded checks](../reasoning/checks.json) |
| Where are the 120 original Low flights? | [Study](low.md), [data dictionary](../results/README.md), [raw logs](../data) and [original media](../media) |
| What can I run offline? | The [comparison viewer](../reasoning/index.html) and the [original viewer](../index.html) each contain their own flight data. Save either HTML file and open it locally. |

## Trace a landing

[Open Low D1_2 at touchdown](https://sungjaeyu.github.io/astra-flight-control-bench/?run=D1_2&effort=low&at=event). Switch to the full path and restart to see the entire left turn. The map points north to the right. Select the **Commands** tab to compare the targets sent by each setting.

Find the row with `effort=low` and `id=D1_2` in [flights.csv](../reasoning/flights.csv). The first contact coordinate `event_N` is 115.42 m. The aircraft touched down 34.58 m before the 150 m target. Its sink rate was 1.19 m/s. It passed both the touchdown and rollout checks. The [35-second film](https://sungjaeyu.github.io/astra-flight-control-bench/original-35s.mp4) shows a different pair of runs, B3_1 and D3_1.

## Rebuild the public demo

Rebuild and verify [the PID data](../baseline/README.md#offline-reproduction) before changing a reference. The [comparison exporter](../reasoning/replay.py) injects replay data into [viewer.in](../reasoning/viewer.in). The [offline verification steps](../reasoning/README.md#offline-verification) produce `rebuilt/index.html`. Compare it against `reasoning/index.html` after regenerating the release. The published site uses a separate `gh-pages` branch. Changes on `main` do not deploy automatically.

| Source on main | Published path |
|---|---|
| `reasoning/index.html` | `index.html` |
| `index.html` | `low/index.html` |
| `reasoning/Flight-Control-EN.mp4` | `demo.mp4` |
| `reasoning/Flight-Control-EN.srt` | `Flight-Control-EN.srt` |
| `reasoning/Astra-Reasoning.mp4` | `original-35s.mp4` |
| `reasoning/Astra-Reasoning.pdf` | `results.pdf` |
| `reasoning/Astra-Reasoning-Cover.png` | `cover.png` |

Keep `.nojekyll` at the site root. For links to a particular flight, use `?run=D1_2&effort=low&at=event`. Omit `at=event` to start at zero. Use `effort=pid` to highlight the reference for that start. English is the default on both viewers. Add `&lang=ko` for Korean.
