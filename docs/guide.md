# Finding your way around the benchmark

[Overview](../README.md) · [한국어](../README.ko.md) · [Live replay](https://sungjaeyu.github.io/astra-flight-control-bench/)

| Question | Where to look |
|---|---|
| How does PID compare? | [Methods and wind results](../results/pid/README.md), [controller](../src/controller.py), [matched results](../results/pid/pairs.csv) |
| What could the pilot see? | [Prompt construction](../src/protocol.py), [original prompts](../results/low/prompts.json), [instrument tool](../src/sensor.py) |
| Who controlled the aircraft? | [Targets and servos](../src/engine.py), [JSBSim and scoring](../src/sim.py), [additional winds](../src/winds.py) |
| How was each session isolated? | [Process launch](../src/isolate.py) and [session design](PROTOCOL.md#session-isolation-and-audit-boundary) |
| How do I audit all 196 flights? | [Instructions](../reasoning/README.md#offline-verification), [replay code](../analysis/replay.py), [recorded checks](../results/astra/checks.json) |
| Where are the 120 original Low flights? | [Study](low.md), [data dictionary](../results/low/README.md), [raw logs](../data/low) and [original media](../demo/low) |
| What can I run offline? | The [comparison viewer](../demo/index.html) and the [original viewer](../demo/low/index.html) each contain their own flight data. Save either HTML file and open it locally. |

## Repository layout

| Directory | Contents |
|---|---|
| [src](../src) | JSBSim interface, instruments, prompts, scoring, PID controller and the six frozen files |
| [experiments](../experiments) | Astra collection and archival, original Low campaign and matched PID runs |
| [analysis](../analysis) | Replay, log verification, statistics and comparisons |
| [tests](../tests) | Offline regression tests and the separate strict PID replay |
| [data](../data) | Recorded CLI events for the [original Low study](../data/low) and [additional trials](../data/astra) |
| [results](../results) | Published tables for [Astra](../results/astra), [PID](../results/pid) and [original Low](../results/low) |
| [reasoning](../reasoning) | Detailed comparison and recorded model settings |
| [docs](.) | Protocol, control diagrams and the original Low study |
| [demo](../demo) | Offline viewers, films, captions, reports and images. The original study is in [low](../demo/low). |
| [tools](../tools) | Video, figure, PDF and Low viewer builders |

Run commands from the repository root. After installing JSBSim 1.3.3, run `python -m unittest discover -s tests` to check the archive without calling a model. See [exact replay](../results/pid/README.md#exact-replay) for the separate platform-sensitive checks. The comparison exporters default to `rebuilt/` so the published files remain intact.

To verify a clean checkout, run `sha256sum -c SHA256SUMS` from the root. To check only the original six files, run `(cd src && sha256sum -c locked.sha256)`.

## Trace a landing

[Open Low D1_2 at touchdown](https://sungjaeyu.github.io/astra-flight-control-bench/?run=D1_2&effort=low&at=event). Switch to the full path and restart to see the entire left turn. The map points north to the right. Select the **Commands** tab to compare the targets sent by each setting.

Find the row with `effort=low` and `id=D1_2` in [flights.csv](../results/astra/flights.csv). The first contact coordinate `event_N` is 115.42 m. The aircraft touched down 34.58 m before the 150 m target. Its sink rate was 1.19 m/s. It passed both the touchdown and rollout checks. The [35-second film](https://sungjaeyu.github.io/astra-flight-control-bench/original-35s.mp4) shows a different pair of runs, B3_1 and D3_1.

## Rebuild the public demo

Rebuild and verify [the PID data](../results/pid/README.md#offline-reproduction) before changing a reference. The [comparison exporter](../analysis/replay.py) injects replay data into [viewer.in](../demo/viewer.in). The [offline verification steps](../reasoning/README.md#offline-verification) produce `rebuilt/index.html`. Compare it against `demo/index.html` after regenerating the release. The published site uses a separate `gh-pages` branch. Changes on `main` do not deploy automatically.

| Source on main | Published path |
|---|---|
| `demo/index.html` | `index.html` |
| `demo/low/index.html` | `low/index.html` |
| `demo/Flight-Control-EN.mp4` | `demo.mp4` |
| `demo/Flight-Control-EN.srt` | `Flight-Control-EN.srt` |
| `demo/Astra-Reasoning.mp4` | `original-35s.mp4` |
| `demo/Astra-Reasoning.pdf` | `results.pdf` |
| `demo/Astra-Reasoning-Cover.png` | `cover.png` |

Keep `.nojekyll` at the site root. For links to a particular flight, use `?run=D1_2&effort=low&at=event`. Omit `at=event` to start at zero. Use `effort=pid` to highlight the reference for that start. English is the default on both viewers. Add `&lang=ko` for Korean.
