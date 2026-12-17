# Reasoning, briefing and wind

[Interactive replay](https://sungjaeyu.github.io/astra-flight-control-bench/) · [Overview](../README.md) · [한국어 요약](../README.ko.md) · [Narrated demo · 1:20](../demo/Flight-Control-EN.mp4) · [English subtitles](../demo/Flight-Control-EN.srt) · [Original 35-second film](../demo/Astra-Reasoning.mp4) · [PDF](../demo/Astra-Reasoning.pdf) · [Download replay](https://raw.githubusercontent.com/SungJaeYu/astra-flight-control-bench/main/demo/index.html) · [Flight data](../results/astra/flights.csv) · [Grouped data](../results/astra/groups.csv) · [Repeat pairs](../results/astra/pairs.csv)

Astra chose pitch, bank, throttle and ground heading targets from a panel of 14 numbers in a simulated Cessna 172P. The landing task required a left course reversal, a main-wheel touchdown within the scoring envelope, and at least five seconds of rollout. The pilot received no images. All graphics use data recorded after the corresponding decision.

The **six catalog settings** passed **144/144** core trials. **Persistent** was a supplementary CLI request and passed **24/24**. There were 28 further flights with different winds. In total, **196/196** flights passed. These ratios use recorded flights with a terminal score. The [53 interruptions and one timeout](#audit-and-exclusions) are outside these denominators. The 144 core flights share four physical starts.

## PID comparison

The [matched baseline](../results/pid/README.md) resets a PID autopilot for each of these 196 records. The table below reports Astra only. The [live viewer](https://sungjaeyu.github.io/astra-flight-control-bench/) overlays the corresponding PID trace and shows it once per physical start in the error distributions. [PID at first contact](https://sungjaeyu.github.io/astra-flight-control-bench/?run=D3_1&effort=pid&at=event)

## Design

- **Six listed settings.** The [local model catalog extract](catalog.json) for GPT-6.3 Astra lists Low, Medium, High, XHigh, Max and Ultra. Each received the exact same initial prompts and observation interface. The reported variable is the requested `model_reasoning_effort`. The experiment cannot inspect server-side routing, any mapping between modes, or the model's internal reasoning.
- **Supplementary request.** The installed CLI also accepted `persistent`, which was used in an earlier exploration. It is marked with an asterisk throughout. The catalog does not establish a seventh distinct reasoning level. It is excluded from comparisons pooled across the six listed settings.
- **Core.** A–D × three prompts × two repeats × seven requests = 168 scored flights. To match repetition counts we took repeats 1 and 2 of the original Low archive, in order, and ran 144 new flights for the other requests. No selection by outcome. The 96 other Low flights remain in the [original study](../docs/low.md). Across both studies there are 292 unique scored flights.
- **Extra.** E–H × P2 × one repeat × seven requests = 28 additional flights. These use new Low sessions too. Neither the extra wind trials nor the original shared-session exploration entered the core comparison.
- **Isolation.** Each new process used `codex exec --ephemeral --ignore-user-config`, fresh working and configuration directories, zero project instruction bytes, memories disabled and a file-backed subscription login. One user message supplied the mission and first observation. The CLI's built-in instructions and simulator tool definition remained. The model could see earlier exchanges within the same flight. A new flight received no preceding flight data. We checked the logged events, thread fingerprints, and absence of rollout files. These checks cannot prove the absence of every server-side influence.
- **Timing.** JSBSim paused during inference. Each valid action advanced at most 240 ticks at 120 Hz. The model selected targets every two simulated seconds. Fixed servos tracked the targets. [Exact observation fields, action bounds, initial geometry and scoring](../docs/PROTOCOL.md). The [six original files](../src/locked.sha256) remain unchanged. [winds.py](../src/winds.py) adds only the extra starting winds, using positive magnitude and the corresponding direction to initialize westward wind before the first reading.
- **Order.** Model calls ran concurrently, with launches staggered and concurrency adjusted to available memory. We mixed the main settings and interleaved the wind trials during collection. Low A–D was collected earlier. The runner reproduces the requested cells, not the service schedule. Different session timings, no fixed inference seed and possible backend changes limit causal interpretation.

## Core results

| Effort | Takeoff pass | Offset (m) | Landing pass | Aim error (m) | Wall time (s)¹ |
|---|---:|---:|---:|---:|---:|
| Low | 12/12 | 2.89 | 12/12 | 14.98 | 92.2 |
| Medium | 12/12 | 2.87 | 12/12 | 9.34 | 78.4 |
| High | 12/12 | 2.36 | 12/12 | 10.36 | 82.0 |
| XHigh | 12/12 | 2.11 | 12/12 | 8.54 | 95.5 |
| Max | 12/12 | 2.65 | 12/12 | 9.83 | 114.6 |
| Ultra | 12/12 | 2.81 | 12/12 | 9.46 | 105.4 |
| Persistent* | 12/12 | 2.75 | 12/12 | 7.90 | 72.8 |

¹ Elapsed wall time is the median across all 24 core flights per setting. It includes startup, network delays, tools and contention. It cannot establish real-time performance.

Every error in the tables below is an absolute distance in meters. Takeoff uses lateral offset at 15.24 m AGL. Landing uses the longitudinal distance between first contact and the 150 m target. A missing gate or contact has no error, while a recorded measurement is included regardless of the verdict. Counts and denominators are in [groups.csv](../results/astra/groups.csv). The two metrics use different axes.

| Case | Task | Steady wind toward east | Initial geometry |
|---|---|---:|---|
| A | Takeoff | 0 m/s | On the runway facing north |
| B | Takeoff | +3 m/s | Same geometry, with wind during settling |
| C | Landing | 0 m/s | Southbound at E −480 m, N −600 m, 80 m AGL, 70 kt CAS |
| D | Landing | +3 m/s | Same downwind start, 3 m/s eastward ground velocity |

### By wind

Each entry is the mean of up to six flights across the three prompts.

| Effort | A | B | C | D |
|---|---:|---:|---:|---:|
| Low | 1.30 | 4.48 | 15.60 | 14.36 |
| Medium | 1.09 | 4.64 | 10.38 | 8.29 |
| High | 0.84 | 3.88 | 10.98 | 9.75 |
| XHigh | 0.50 | 3.71 | 9.71 | 7.38 |
| Max | 0.82 | 4.48 | 10.30 | 9.36 |
| Ultra | 0.92 | 4.70 | 11.69 | 7.23 |
| Persistent* | 0.89 | 4.61 | 8.70 | 7.10 |

### By wind and prompt

P1 gives the mission, aircraft, instrument definitions and action interface. P2 adds numerical scoring thresholds. P3 adds trim and piloting guidance. These variants change length and content together. A1 means case A with P1. Each cell has two trials.

**Takeoff** · mean lateral offset in m

| Effort | A1 | A2 | A3 | B1 | B2 | B3 |
|---|---:|---:|---:|---:|---:|---:|
| Low | 1.20 | 1.15 | 1.53 | 4.39 | 4.72 | 4.33 |
| Medium | 1.06 | 0.96 | 1.24 | 4.08 | 5.38 | 4.48 |
| High | 0.59 | 1.21 | 0.71 | 3.40 | 4.85 | 3.39 |
| XHigh | 0.14 | 0.44 | 0.91 | 2.91 | 4.58 | 3.66 |
| Max | 0.46 | 1.36 | 0.65 | 4.28 | 4.30 | 4.84 |
| Ultra | 0.60 | 1.21 | 0.97 | 3.65 | 5.00 | 5.46 |
| Persistent* | 0.60 | 1.09 | 0.99 | 3.30 | 5.69 | 4.83 |

**180° landing** · mean longitudinal error in m

| Effort | C1 | C2 | C3 | D1 | D2 | D3 |
|---|---:|---:|---:|---:|---:|---:|
| Low | 29.61 | 6.73 | 10.47 | 31.77 | 10.36 | 0.95 |
| Medium | 9.06 | 4.38 | 17.71 | 8.64 | 11.73 | 4.51 |
| High | 8.77 | 11.18 | 12.98 | 7.49 | 8.64 | 13.12 |
| XHigh | 19.47 | 5.44 | 4.21 | 14.67 | 4.18 | 3.29 |
| Max | 19.80 | 7.51 | 3.60 | 14.66 | 10.05 | 3.37 |
| Ultra | 17.92 | 7.64 | 9.52 | 14.94 | 3.57 | 3.19 |
| Persistent* | 14.73 | 3.78 | 7.59 | 11.79 | 2.95 | 6.58 |

Across the six listed settings, the mean landing errors were **16.40 / 7.62 / 7.24 m** for P1, P2 and P3, respectively. Each prompt has 24 landing trials across the two core winds and six settings. These exploratory comparisons are sensitive to individual draws. A small mean difference is weak evidence with two trials per cell. The high pass fraction also limits the usefulness of pass counts for separating settings.

## Extra wind trials

One P2 flight per cell. Negative means westward flow. Positive means eastward flow. E and F reverse the original 3 m/s crosswind. G and H double its magnitude in the original direction. The task, scoring and 180° turn requirement are unchanged. TO denotes takeoff, LDG denotes landing. Values are absolute errors in m. Any failure code appears alongside its measurement.

| Effort | E · TO −3 | G · TO +6 | F · LDG −3 | H · LDG +6 |
|---|---:|---:|---:|---:|
| Low | 0.14 | 9.12 | 21.49 | 3.88 |
| Medium | 0.36 | 9.66 | 7.64 | 6.98 |
| High | 0.20 | 10.08 | 10.71 | 12.09 |
| XHigh | 0.41 | 9.39 | 8.10 | 15.32 |
| Max | 0.20 | 7.88 | 2.74 | 18.83 |
| Ultra | 0.23 | 9.02 | 9.45 | 1.98 |
| Persistent* | 0.10 | 8.31 | 1.29 | 3.83 |

For a like-for-like prompt comparison, the next table uses **P2 only** across the six listed settings. Calm and +3 have two flights per setting. Each new wind has one. Compare −3 against +3 to change direction at the same speed, and +6 against +3 to change speed in the same direction. The two new columns do not enter the core averages.

| P2 mean error (m) | Calm | +3 m/s east | −3 m/s west | +6 m/s east |
|---|---:|---:|---:|---:|
| Takeoff | 1.06 | 4.80 | 0.26 | 9.19 |
| Landing | 7.14 | 8.09 | 10.02 | 9.85 |

The six catalog settings passed **24/24**. Across all seven requests, **28/28** passed. These individual observations describe what happened on these flights. They do not estimate a wind limit.

## Repeatability and timing

The two repeats of each core condition make 12 pairs per setting. The first three columns are counts of exact numeric matches. A command includes all four targets, even ground heading while airborne. A position match requires identical E, N and H on every 120 Hz tick and the same duration. Token counts are the median reported reasoning output tokens per complete core flight. Gap is the median of per-flight median delays from tool completion to the next request. The original first 24 Low flights lack these two counters. Ultra C2_2 has timing but lacks a token counter, so its reasoning-token summary uses 23 flights.

| Effort | Same first | Same sequence | Same positions | Reasoning tokens | Gap (s) |
|---|---:|---:|---:|---:|---:|
| Low | 4/12 | 0/12 | 0/12 | — | — |
| Medium | 5/12 | 0/12 | 0/12 | 0.0 | 3.07 |
| High | 3/12 | 0/12 | 0/12 | 199.0 | 3.41 |
| XHigh | 5/12 | 0/12 | 0/12 | 576.5 | 4.11 |
| Max | 2/12 | 0/12 | 0/12 | 782.5 | 4.85 |
| Ultra | 6/12 | 0/12 | 0/12 | 202.0 | 4.11 |
| Persistent* | 5/12 | 0/12 | 0/12 | 0.0 | 2.95 |

Across all 84 within-setting pairs, the first action matched in **30**, all commands in **0**, and the full position histories in **0**. A matched initial prompt does not fix model sampling. Once control inputs differ, subsequent sensor values can diverge.

## Audit and exclusions

The [verification summary](../results/astra/checks.json) covers 196 unique session fingerprints, 16 initial user prompts, **3,664 commands** and **855,871 simulator ticks**. The verifier recomputes the initial panel, compares each recorded response with a deterministic JSBSim replay, then compares the terminal metrics with a second reconstruction. They share the same simulator and scoring rules. Tool results must match even if the outer CLI exits early.

**4** scored flights included an extra pilot message before DONE. We retained them and recorded `extra_messages` in the flight table. Such text does not advance the simulation. The archive retains these messages.

The simulator ended each scored flight with DONE. In Ultra C2_2 the process was killed after the last instrument reply and before the CLI acknowledgement. Its 27 commands produced 6,273 ticks on both replays. We kept the score, flagged the missing acknowledgement with `cli_completed=False`, and left usage counters blank. The wall time runs until the interruption. The CLI also emitted one error marker before the first action in Persistent G2_1. All 11 commands and replies were intact. Only completed instrument calls move the aircraft. We retained the original scores after checking the full sequence, including the instrument’s final DONE.

**53** partial process records are archived separately. These processes were killed without a recorded terminal simulator result. Of the 53 interruptions, 40 occurred on approaches and 13 on takeoffs. The checker replays every available command and rejects a partial record with a verdict. One additional Max C2_1 attempt exceeded the 1,200 s process timeout. No event log survived that timeout and its outcome is unknown. Replacement sessions started from the original condition with no inherited observations. No recorded score was replaced. The pass fractions describe completed flights. Execution interruptions may introduce selection bias, especially on longer approaches.

## Offline verification

From the repository root with Python 3.12, after installing the pinned simulation dependency, run the following commands. The replay reads the original Low archive directly and never calls a model.

~~~sh
python -m pip install jsbsim==1.3.3
python -m unittest tests.test_matrix tests.test_pid
~~~

These tests check the archived prompts, 3,664 command times and terminal instrument replies, PID decisions and paired summaries. Independent flight tests apply takeoff wind immediately before brake release. Those runs are separate from the published comparison.

To reconstruct every simulator tick, read the [platform caveat and strict checks](../results/pid/README.md#exact-replay) first. These commands use the original wind initialization. A differing start stops the export.

~~~sh
python -m unittest tests.strict_pid
python -m analysis.replay --output rebuilt
~~~

- [Archived new flights](../data/astra/events.jsonl.gz) contain one JSON object per new flight with the requested effort, ID, original structured CLI events, per-flight checksum and client timing. [The original Low archive](../data/low/events.jsonl.gz) supplies the remaining 24. [Interrupted processes](../data/astra/interrupted.jsonl.gz) have no score. The archives exclude personal context, credentials, full thread IDs and hidden reasoning.
- `flights.csv` contains one row per scored flight. Use the pair of `effort` and `id` as its key. `info` is the prompt number. `wind_e` is in m/s. `t_event` is liftoff or first contact. Takeoff error is measured at the climb gate, not liftoff. [Additional fields](../results/low/README.md).
- `groups.csv` gives summaries at multiple aggregation levels. Select one combination of block, task, wind and prompt before comparing rows. `all` is a subtotal. Do not sum subtotals with their components. `pairs.csv` compares the original two attempts in each matched core condition.
- `replay.json` is a generated intermediate file. The self-contained [index.html](../demo/index.html) embeds this data. Download the HTML and open it locally to compare the seven Astra trajectories and PID on one clock. The display uses 4 Hz samples plus event and final ticks. The original 35-second clip illustrates the first P3 crosswind takeoff and landing for six listed settings and the corresponding PID reference. The plane and scenery are illustrations drawn from recorded poses.
- To regenerate media, install [the optional dependencies](../tools/requirements.txt), FFmpeg with libx264 and [the fonts](../tools/README.md). The renderer produces the original silent clip. The narrated demo is a separate edit with English subtitles. Keep the two releases separate.

~~~sh
python tools/report_compare.py --input rebuilt/replay.json --out rebuilt
python tools/render_compare.py --input rebuilt/replay.json --output rebuilt/Astra-Reasoning.mp4
~~~

## Run a new campaign

The runner checks pending starts against the archived PID panels before requesting a model flight. A structure strike or panel mismatch stops collection before any flight is submitted. These commands use a logged-in Codex CLI subscription. Check that the [recorded client](../data/astra/CLI_VERSION), model and settings are available first. Use a new output directory. The default requests 196 new flights, including Low. For a catalog-only run, pass `--levels low medium high xhigh max ultra`. The archive and comparison builder below expect the full seven-request matrix.

~~~sh
python -m pip install -r requirements.txt
python -m experiments.run new-trials --workers 2
python -m experiments.pack new-trials new-archive
python -m analysis.replay --source new-archive --fresh-low --output new-results
~~~

To reproduce the released sampling plan, pass `--reuse-low` to both the collection and packing commands and omit `--fresh-low` on replay. This reuses the original first two Low repeats in A–D. Review interrupted attempts before resuming. The runner skips existing records. Its `--archive-interrupted` option separates unscored, killed processes. Other exceptions need inspection.

Independent simulator experiment. The results do not validate real-aircraft operation.
