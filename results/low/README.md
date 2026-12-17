# Reading the original Low study data

All table units are meters, seconds, degrees and meters per second unless otherwise indicated. CAS is in knots. Blank cells denote a metric unavailable for that run. A zero is a recorded numeric value.

| File | Unit of analysis | What to look for |
|---|---|---|
| [groups.csv](groups.csv) | One row per condition | Pass count, Wilson reference interval, all-k pass estimates, measurement counts and error distributions |
| [flights.csv](flights.csv) | One row per scored flight | Status, command count, first touchdown or sustained liftoff, final state and precision |
| [commands.csv](commands.csv) | One row per action | The 14 numeric readings that preceded the action and the four commanded values |
| [resources.csv](resources.csv) | One case or pool of cases | Flight duration, CLI usage and inter-decision gap distributions |
| [pairs.csv](pairs.csv) | Two different repeats of the same condition | First divergence, affected axes and agreement in status, positions and inputs |
| [contrasts.csv](contrasts.csv) | Two conditions with one factor changed | Difference in mean absolute error and exploratory percentile intervals |
| [summary.json](summary.json) | Entire campaign | Counts, first-divergence histogram, all-k pass estimates and timing coverage |
| [prompts.json](prompts.json) | One entry per condition | Exact user prompt including the initial panel |
| [verification.json](verification.json) | Offline replay | Independent event validation and counts against the released tables |

## Column reference

- The four cases A, B, C, D stand for calm takeoff, crosswind takeoff, calm landing and crosswind landing. The `info` column identifies P1, P2 or P3. `repeat` runs from 1 to 10.
- `event_*` refers to liftoff during takeoff or first wheel contact during landing. `end_*` refers to termination, normally the 50 ft gate or the end of rollout. `t_event` and `t_end` are simulated times.
- `takeoff_error` is absolute E at the climb gate. `abs_aim_error` is absolute N minus the target in the sense of |N − 150| at contact. `error_m` selects the applicable one for each mission. `abs_cross_track_m` is absolute E at the gate or at touchdown.
- `sink` is positive down. `post_touch_air_ticks` counts the longest continuous airborne interval after first contact. `peak_bank` is a magnitude.
- `p`, `r`, `T` and `g` denote target pitch, target bank, throttle and ground heading. `roll` and `pitch` are actual attitudes. `t` is the observation time in the simulation.
- `first_action_diff_s` and `first_sensor_diff_s` use the model's two-second decision clock. `first_state_diff_tick` checks every recorded field at 120 Hz. `first_xyz_diff_tick` checks only position. A blank divergence value means that sequence matched through termination. A value of zero is a difference at the first step.
- `value_1` and `value_2` in the pair table compare absolute gate offset for takeoff or the signed N coordinate of landing contact. `abs_gap` is the absolute difference between those two values.
- `wall_s` includes setup and shutdown. The timing and token columns cover repetitions 3 to 10. `decision_gap_s` excludes the first action of each flight. Raw usage fields are cumulative across calls within a flight and include cached context.
- Distribution suffixes are n, mean, sd, median, p90 and worst. Worst denotes the largest value. `pass_all_k` is the fraction of all k-element subsets in which every flight passed. See [protocol](../../docs/PROTOCOL.md) for assumptions.

The [event archive](../../data/low/events.jsonl.gz) contains the original flight records and the available event timing. The [interruption log](../../data/low/interrupted.json) preserves unscored partial attempts separately.
