# Astra vs PID

[Replay the crosswind landing](https://sungjaeyu.github.io/astra-flight-control-bench/?run=D3_1&effort=pid&at=event) · [196 matched pairs](pairs.csv) · [Summary by setting](summary.csv) · [Eight physical scenarios](scenarios.csv) · [Controller](../../src/controller.py)

The two pilots passed the simulator gates in all 196 scored matches. The gap in precision depended on the task. The primary comparison covers the six listed Astra settings. The extra CLI request and additional wind trials are separate.

| Primary comparison | Astra MAE | PID MAE | Astra closer | PID closer |
|---|---:|---:|---:|---:|
| Takeoff at 50 ft | 2.61 m | 2.98 m | 52/72 | 20/72 |
| 180° approach and landing | 10.42 m | 2.14 m | 11/72 | 61/72 |

MAE is mean absolute error. Takeoff uses lateral distance from the centerline. Landing uses along-runway distance from the 150 m target at first wheel contact. Each of 72 pairs per task matches one scored Astra flight with one new PID execution. The counts describe the observed pairs. They do not provide 72 independent estimates of PID performance.

## What was held constant?

- Same JSBSim 1.3.3 Cessna 172P, initial state, wind, 14 rounded observations, action bounds, 2 s hold, 120 Hz inner servo and [scoring code](../../src/sim.py). The caller checks the original prompt and first panel against the archived record. After the first decision each pilot receives the observations resulting from its own commands.
- The [runner](../../experiments/bench.py) initializes a new plane and controller for **each** match. The pilot gets the mission type and current panel. It has no access to the simulator object, Astra actions, effort, prompt level, repeat, trial ID or score.
- The original Astra records were replayed offline. No new inference was requested. The [original exclusions](../../reasoning/README.md#audit-and-exclusions) still apply. Every scored record has a match. The 196 PID runs produced 3,584 commands, 841,246 simulation ticks and **eight distinct trajectories**. Each case A–D ran 42 times and E–H ran seven times. The display stores one PID trace per case and counts each distinct start once in the distribution plots.
- Three prompt variants affect Astra alone. The autopilot always knows the task geometry and has built-in guidance. The comparison measures these complete pilot implementations under matched physical conditions. Only the archived Astra runs include inference time. The benchmark does not measure real-time operation.

## What the autopilot does

The [outer loop](../../src/controller.py) uses bounded integral feedback with error rates from panel velocities or changes in airspeed. It commands pitch, bank, throttle and ground heading every two simulated seconds. The [common inner loop](../../src/engine.py) applies the same steering and flight-control logic as in the Astra study.

- Takeoff uses centerline steering, a speed-triggered rotation, wind compensation and airborne lateral feedback.
- Landing uses a fixed 240 m radius left arc, turn feedforward, radial feedback and a switch to centerline tracking. The controller follows scheduled height and airspeed references with a near-ground flare rule and rollout steering.
- Development used calm cases A and C, including unsuccessful trials. Gains and guidance were frozen before evaluating this controller in the six wind cases. Those cases share the same runway geometry and were already known from the Astra study. This is a task-specific PID baseline with guidance and feedforward. Results on the two development cases are in-sample. No claim about PID controllers in general follows from these eight starts.

## Errors by wind

All distances below are in meters. East and west denote the direction of travel of the air. The first four Astra means include P1–P3 and both repeats. The last four only include P2. Use the P2 column when comparing wind effects across all rows. Each PID value is identical across prompts and effort settings.

| Case | Mission | Wind | Astra, available prompts | Astra P2 | PID |
|---|---|---|---:|---:|---:|
| A | Takeoff | Calm | 0.91 | 1.06 | 1.23 |
| B | Takeoff | East 3 m/s | 4.32 | 4.80 | 4.74 |
| C | Landing | Calm | 11.44 | 7.14 | 1.05 |
| D | Landing | East 3 m/s | 9.40 | 8.09 | 3.22 |
| E | Takeoff | West 3 m/s | 0.26 | 0.26 | 0.15 |
| F | Landing | West 3 m/s | 10.02 | 10.02 | 1.35 |
| G | Takeoff | East 6 m/s | 9.19 | 9.19 | 8.32 |
| H | Landing | East 6 m/s | 9.85 | 9.85 | 7.34 |

For the extra conditions alone, the six listed settings contributed 12 takeoffs and 12 landings. Mean takeoff errors were 4.73 m for Astra and 4.24 m for PID. Mean landing errors were 9.93 m and 4.35 m. The takeoff advantage seen in the primary comparison did not extend to this additional wind set.

## Offline reproduction

Run from the repository root with Python 3.12. No subscription or model access is needed.

~~~sh
python -m pip install jsbsim==1.3.3
python -m unittest tests.test_pid
~~~

The standard tests recompute commands from each archived panel (absolute tolerance 1e−12), check all 196 pairings and recalculate the primary scores. They also exercise the controller on eight fresh flights. On takeoff, that separate test settles the airframe in calm air and applies wind for one braked tick before release. Landing initialization is unchanged. The smoke test checks the flight gates only. Its paths and errors are never substituted into the published comparison.

### Exact replay

The original experiment applied wind throughout the 500 braked ticks. The strict test below retains that procedure, exact command equality and full trajectory hashes. On one macOS arm64 setup with Python 3.12 and JSBSim 1.3.3, none of the eight cases reproduced bit for bit. B and E diverged in the first panel. G (+6 m/s takeoff) already had a structure contact before the first command. Small differences in other cases can also change a full trajectory hash.

The exporters check the original starts before rebuilding. A mismatch means that this local run cannot verify the archived simulation. Keep the reference data intact and report the environment and failing cases. For a compatible environment, run the following from the project root.

~~~sh
set -e
python -m unittest tests.strict_pid
python -m analysis.replay --output rebuilt
python -m experiments.bench --output rebuilt/pid
cmp demo/index.html rebuilt/index.html
for f in flights.csv groups.csv pairs.csv checks.json
do
  cmp "results/astra/$f" "rebuilt/$f"
done
for f in pid.json pairs.csv scenarios.csv summary.csv checks.json
do
  cmp "results/pid/$f" "rebuilt/pid/$f"
done
~~~

The Astra replay embeds the checked-in PID reference. The PID exporter recomputes that reference independently. The runner checks the [locked sources](../../src/locked.sha256), prompt hashes, case coverage and repeated trajectory equality. [Checks](checks.json) identify the controller by SHA-256. Exact floating-point replay may be platform sensitive.

- [pid.json](pid.json) records each case's decision panels, four targets per timestamp, result and display samples. Each path hash covers every tick of time, E, N, H, pitch, roll, heading and calibrated airspeed. The interactive view interpolates 4 Hz samples including event and terminal ticks.
- In [pairs.csv](pairs.csv), join on Astra effort and run ID. Positive `astra_minus_pid_m` means PID was closer. The two pass columns contain verdict strings.
- In [summary.csv](summary.csv), `six` is the pooled subtotal for the six listed settings. Keep the separate `persistent` request outside that subtotal. Compare core and extra blocks separately. MAE uses measured distances and pass counts use all scored runs.
