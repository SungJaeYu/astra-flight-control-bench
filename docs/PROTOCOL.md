# Flight protocol and replay guide

This is an independent simulation experiment. All distances refer to a local, flat runway in the test scenario. Numerical thresholds below define a benchmark. No flight procedures or real aircraft capabilities were validated.

The [reasoning comparison](../reasoning/README.md) extends the original study below. Both studies use the same observation interface, flight dynamics and scoring.

The [PID comparison](../results/pid/README.md) uses these same physics, sensors, action bounds and scoring rules. The session and prompt design below applies to Astra.

## Factorial design

One configured model, GPT-6.3 Astra with Low reasoning, flew a Cessna 172P in JSBSim 1.3.3. Four fixed initial conditions were crossed with three prompt variants. Ten requested completions per cell produce 120 scored flights. A trial includes all observations and commands until termination. The unit of replication is a flight.

| Case | Task | Steady eastward wind | Starting state |
|---|---|---:|---|
| A | Takeoff | 0 m/s | On wheels, northbound, about 10 m past the threshold |
| B | Takeoff | 3 m/s | Same setup, with wind during initial settling |
| C | Landing | 0 m/s | Southbound at E −480 m, N −600 m, 80 m AGL and 70 kt CAS |
| D | Landing | 3 m/s | Same downwind geometry with 3 m/s eastward groundspeed |

The runway points north, extends from N = 0 to 1,200 m and is 45 m wide. Positive E points east, positive N north. Wind stays fixed in earth coordinates throughout the turn. It is a crosswind relative to the runway. The experiment uses idealized state measurements with two-decimal rounding, steady wind and no additional sensor noise. The exact initial values are in [prompts.json](../results/low/prompts.json).

| Prompt | Information |
|---|---|
| P1 | Mission, aircraft, runway, objective, field definitions, command ranges, lockstep and tool instructions |
| P2 | P1 plus explicit numeric scoring criteria |
| P3 | P2 plus trim, flight mechanics and task-specific piloting guidance |

D3_1 identifies crosswind landing, prompt P3, repeat 1. Repeat numbers identify runs within a condition. They do not specify distinct wind seeds or matched samples of model randomness. Each prompt variant saw the same initial readings for a given case. The changes affect content and length jointly.

## What the model controls

Each session starts with a single user prompt containing the initial instrument panel. Each new call to the instrument returns only the next time and 14 readings, or DONE. The model receives no graphics, future state, score or examples from earlier flights. In-flight observations and past commands remain available in that flight's conversation.

| Panel | Meaning |
|---|---|
| E, N, H | Position relative to the threshold and center-of-mass height AGL in meters |
| Ve, Vn, Vu | East, north and upward ground velocities in m/s |
| CAS | Calibrated airspeed in knots |
| pitch, roll, hdg | Attitude in degrees, with heading clockwise from north |
| turnRate | Heading rate in degrees per second |
| WOW, windE, throttle | Weight on wheels, wind toward the east in m/s, previous throttle command |

The model selects target pitch p (−10° to 18°), target bank r (−40° to 40°), throttle T (0 to 1) and ground heading g (−15° to 15°). Airborne heading is a consequence of the motion. The servo ignores g in flight. A fixed inner loop in [engine.py](../src/engine.py) maps attitude targets to surface commands and applies steering on the ground. Path planning, bank selection, timing, speed management and flare decisions are left to the model.

JSBSim waits during inference, then integrates up to 240 steps at 120 Hz with the new command held constant. The scorer checks every tick, so the final interval may be shorter than two seconds. Timing measurements describe the observed service and client workload. They cannot establish feasibility at a real-time control rate.

## Scoring

[sim.py](../src/sim.py) is the executable definition. A recorded simulator failure remains a scored outcome. Both tasks reject structural contact.

- **Takeoff** requires the aircraft to stay on the runway while on wheels and reach 15.24 m AGL within 42 s after at least two seconds of continuous climb. At that point it must remain over the runway with at most 10° absolute track error, at most 12° absolute bank and at least 55 kt CAS. The primary error is absolute lateral offset at this gate. Ground roll is a separate measure ending at sustained liftoff.
- **Turn to final** requires a left heading change of 160° to 210° and at least eight cumulative seconds at 12° or more left bank. Before the threshold it must simultaneously satisfy N < 0, E > −160 m, Ve > −15 m/s and Vn > 15 m/s. This tests a banked course reversal. It does not require a mathematically perfect circle.
- **Landing** requires first wheel contact by 70 s on the runway at N = 0 to 350 m, with a main gear wheel touching first or simultaneously. Limits are sink rate ≤ 2 m/s, absolute bank ≤ 7°, absolute track error ≤ 8° and CAS between 48 and 80 kt. The aircraft must stay on the runway, avoid a bounce of 0.5 s or longer and complete at least five seconds of rollout with the last second continuously on wheels. It need not stop. Rollout is capped at eight seconds.
- **Touchdown precision** is the absolute along-runway difference between first-contact N and the 150 m target. We use the center-of-mass coordinates at first contact. Sink and track come from the last pre-contact tick. Lateral offset and bank are recorded separately. A passing flight can still miss the target by tens of meters.

## Session isolation and audit boundary

Each run uses a new process, empty working directory, fresh temporary CODEX_HOME and one user prompt. A link to the existing subscription login supplies authentication. There is no resume step. The CLI uses ephemeral execution, ignores user config, disables memories, and sets project_doc_max_bytes to zero. Its own defaults and the instrument schema remain. [isolate.py](../src/isolate.py) contains the invocation. A prior positive and negative control checked that markers from a previous user turn and from a deliberately supplied global instruction file were absent from fresh sessions. None of those markers are flight inputs.

The verifier checks distinct truncated SHA-256 thread fingerprints, zero rollout files, exact prompt reconstruction, the order and values of all tool calls, the response at each step, and the terminal score. The logs contain selected structured events. No credentials, model-internal reasoning, personal context or full thread identifiers are distributed. The audit cannot inspect server-side prompts, model sampling state, inference seeding or backend changes. Equal prompts here mean byte-identical user messages and equal initial sensor values within each condition.

The first 24 scored flights are the original two isolated repeats per condition. An earlier shared-context exploration was excluded. Repeats 3 through 10 reused the same six files in [locked.sha256](../src/locked.sha256). The expansion used a deterministic shuffled schedule for each repeat, seeded with 20261217. This seed controls submission order only. Parallelism was reduced from ten to six, then five workers after process interruptions. Incomplete attempts are separated in [interrupted.json](../data/low/interrupted.json). A replacement always starts in a new session. Completed flights were never repeated on account of the score.

## Interpreting the numbers

1. The pass fraction uses all scored flights in each condition. The Wilson 95% interval is a binomial reference under independent, stationary trials. For 10/10, its lower bound is about 72%. It is not an operational reliability guarantee.
2. For s passes in n trials, the estimate for all k attempts passing is C(s,k) / C(n,k). [summary.json](../results/low/summary.json) averages it equally across the 12 conditions. This follows the repeated-success definition in [τ-bench](https://arxiv.org/abs/2406.12045).
3. Each condition contributes 45 unordered pairs for a total of 540. Each flight appears in nine pairs. Pair counts are descriptive and statistically dependent. Command agreement means exact numeric equality of all four requested values, including g when airborne. Position agreement requires equal E, N and H at every 120 Hz tick and equal duration. A different command can produce the same motion. Once commands differ, later observations may also differ. The first divergence is checked against still-identical observations.
4. Each measured gate or contact contributes to precision, including contacts that fail a scoring criterion. Missing gates or contacts have blank values. Distributions include measurement count, arithmetic mean, sample standard deviation, median, nearest-rank 90th percentile and maximum. Takeoff and landing errors refer to different axes and are never pooled together.
5. Wall time is available for every scored run. For the expansion only, the client observed CLI event arrival times and the usage counters reported at turn completion. The inter-decision gap spans the previous tool completion to the next tool start. It excludes initial startup and final acknowledgement, but includes client, service and network delays. Cached tokens are part of reported input usage. The counters accumulate across the flight and are not an estimate of subscription charges.
6. [contrasts.csv](../results/low/contrasts.csv) reports candidate minus reference mean absolute error. A negative difference favors the candidate. Approximate 95% percentile intervals use 20,000 independent within-cell bootstrap resamples of measured flights with seed 20261217. They describe variation conditional on these starting states. They are exploratory, unadjusted for multiple comparisons and sensitive to small samples. The design does not pair random draws across prompt variants.

## Rebuild without contacting a model

Use Python 3.12 and run from the repository root. Once the dependency is installed, replay is offline. Small changes in JSBSim builds or floating point behavior can affect strict replay.

~~~sh
python -m pip install jsbsim==1.3.3
python -m analysis.unpack
python -m unittest -v tests.test_bench tests.test_statistics
python -m analysis.verify --results-csv results/low/flights.csv
python -m analysis.analyze
python -m analysis.contrasts
python -m analysis.resources
python tools/build_viewer.py
~~~

- The compact archive contains one JSON object per scored flight. The unpacker checks the original payload hash and refuses to overwrite changed records.
- The verifier independently parses the CLI events and compares each returned panel to a fresh simulation. It shares the physics and scoring implementation with the runner. The tests exercise threshold boundaries and malformed records.
- Run `python -m analysis.analyze --traces` to regenerate full 120 Hz compressed CSVs. For the viewer, the build stores samples at 4 Hz plus event and terminal ticks. The viewer interpolates for display. Its sensor table shows the original, rounded inputs used at each decision.
- The movie follows crosswind examples B3_1 and D3_1, the first P3 repeats. The aircraft and terrain are illustrations driven by recorded motion. Use the complete distributions to interpret those examples.

## Starting a separate campaign

Model calls consume subscription usage. Work in a separate source checkout without unpacking the released logs. Install [requirements.txt](../requirements.txt) and use a logged-in Codex CLI that supports the specified model and file-backed login. The recorded CLI version is in [data/low/CLI_VERSION](../data/low/CLI_VERSION).

~~~sh
python -m pip install -r requirements.txt
python src/fly.py
python -m experiments.campaign 2
python -m analysis.verify
python -m analysis.analyze
~~~

The first command after installation requests two repeats per cell. The expansion requests the remaining eight with two concurrent workers in this example. Inspect any interrupted runs before resuming. A valid result requires every scheduled cell and a valid action log. Do not merge a separately generated campaign with the archive. Changes in model, backend or client can change the outputs.

## Related work

- [FlightBench](https://github.com/AlperKartkaya/FlightBench) evaluates fixed-wing landing with different action choices and timing. The scores are not interchangeable.
- [Flight History Bench](https://github.com/SungJaeYu/flight-history-bench) evaluates five-second position forecasts from past observations. Here each action changes the next observation.
