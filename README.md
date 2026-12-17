# Astra Flight Control Bench

[**Open the interactive replay**](https://sungjaeyu.github.io/astra-flight-control-bench/) · [**Narrated demo · 1:20**](https://sungjaeyu.github.io/astra-flight-control-bench/demo.mp4) · [English subtitles](reasoning/Flight-Control-EN.srt) · [Original 35-second film](reasoning/Astra-Reasoning.mp4) · [Results PDF](https://sungjaeyu.github.io/astra-flight-control-bench/results.pdf) · [한국어](README.ko.md)

**In simulated landings, the PID autopilot touched down 2.14 m from the target on average, compared with 10.42 m for Astra.** On takeoff, Astra was 0.37 m closer to the centerline on average.

Takeoff and landing started separately. Both pilots read the same 14 instruments and issued targets every two simulated seconds. The same 120 Hz controller flew the Cessna 172P between decisions. JSBSim waited for each answer, so these results measure accuracy with a paused clock.

| Mean absolute error · core trials | Astra, six settings | PID | Closer in more pairs |
|---|---:|---:|---|
| Takeoff · lateral offset at 50 ft | **2.61 m** | 2.98 m | Astra · 52/72 |
| Landing · along-runway error after a 180° left turn | 10.42 m | **2.14 m** | PID · 61/72 |

**How can both pass and still differ by 8.28 m on landing?** Touchdown can occur anywhere in the first 350 m if the other gates are met. Precision measures how far short or long of the 150 m target the wheels first touched, along the runway only.

The **144 scored pairs** come from four starts (two tasks × two winds), six Astra settings, three prompts and two repeats. The deterministic reference produced just **four distinct core paths**. Each path recurred 36 times with a freshly initialized controller. Both pilots passed every scored pair. Across the full study, 53 interrupted attempts and one timeout were excluded from the pass counts. [Attempt accounting](reasoning/README.md#audit-and-exclusions)

The [PID autopilot](baseline/README.md) uses fixed guidance and feedback tuned on the two calm scenarios. The full archive has eight distinct PID paths including four additional wind conditions. Prompt variations apply only to Astra. In the [additional wind tests](baseline/README.md#errors-by-wind), PID had lower mean errors on both tasks.

[![Open the synchronized flight replay for a crosswind takeoff and landing](reasoning/Astra-Reasoning-Cover.png)](https://sungjaeyu.github.io/astra-flight-control-bench/)

[Inspect PID touchdown](https://sungjaeyu.github.io/astra-flight-control-bench/?run=D3_1&effort=pid&at=event) · [See Astra land 34.58 m short](https://sungjaeyu.github.io/astra-flight-control-bench/?run=D1_2&effort=low&at=event) · [Replay a crosswind takeoff](https://sungjaeyu.github.io/astra-flight-control-bench/?run=B3_1) · [Download the offline viewer](https://raw.githubusercontent.com/SungJaeYu/astra-flight-control-bench/main/reasoning/index.html)

## What changed with reasoning effort?

The [six listed settings](reasoning/catalog.json) each flew 12 takeoffs and 12 landings. We crossed calm air and a steady 3 m/s eastward crosswind with three prompts and two independent sessions per condition. All **144 scored flights** passed.

| Requested effort | Takeoff offset at 50 ft | Touchdown error |
|---|---:|---:|
| Low | 2.89 m | 14.98 m |
| Medium | 2.87 m | 9.34 m |
| High | 2.36 m | 10.36 m |
| **XHigh** | **2.11 m** | **8.54 m** |
| Max | 2.65 m | 9.83 m |
| Ultra | 2.81 m | 9.46 m |

Both columns show mean absolute distances. Takeoff measures lateral distance from the centerline. Landing measures distance along the runway from the 150 m aim point at first contact. The [pass criteria](PROTOCOL.md#scoring) allow touchdown within the first 350 m. XHigh had the smallest means among Astra settings. Two repeats per condition give limited evidence for ranking settings.

- **Prompt.** Mean landing error was 16.40 m with the mission and interface, 7.62 m with scoring criteria added, and 7.24 m with additional trim and flying guidance. Each mean covers 24 landings.
- **Wind.** Mean takeoff offset rose from 0.91 m in calm air to 4.32 m with the crosswind. [Compare individual settings, winds and prompts](reasoning/README.md#by-wind-and-prompt).

## Who controlled the aircraft?

![Astra or PID chooses targets every two simulated seconds. A fixed controller and JSBSim advance at 120 Hz and return 14 readings.](docs/loop.svg)

Each Astra flight began in a fresh CLI session with one [pilot brief](protocol.py). CLI defaults and the instrument schema remained. No images or prior flight records were supplied. Astra chose the maneuver and flare timing. The [shared inner controller](engine.py) tracked attitude targets and steered on the ground. Simulation paused during inference. This experiment measures simulated control accuracy under idealized sensing and steady winds. Real-time operation remains untested.

## Reproduce the results

[Flight records](reasoning/flights.csv) · [Grouped results](reasoning/groups.csv) · [Methods and exclusions](reasoning/README.md#audit-and-exclusions) · [Original 120-flight Low study](docs/low.md)

The replay contains **196 matched pairs**, using the existing Astra records. [PID results](baseline/summary.csv) · [Matched flights](baseline/pairs.csv)

The default view combines the 144 above with 24 supplementary `persistent` requests whose backend setting is unverified. The wind challenge adds 28 single trials with reversed or stronger wind. The comparison reuses 24 original Low flights. One flight completed scoring before the CLI exited early. Its replay confirmed the score.

Run from the repository root with Python 3.12. The offline tests check archived prompts, decision timing, PID outputs and the published comparisons. A separate smoke test flies eight fresh PID scenarios with wind applied at brake release for takeoffs.

~~~sh
python -m pip install jsbsim==1.3.3
python -m unittest discover -s reasoning -p 'test_matrix.py'
python -m unittest baseline.test_pid
~~~

**Exact replay is platform-sensitive.** With JSBSim 1.3.3 on the tested Apple Silicon Mac, B and E had different initial readings and G registered a structure strike before the first command. The [strict checks](baseline/README.md#exact-replay) retain the original initialization and compare every tick. Fresh smoke runs never enter the published scores.

[Full verification guide](reasoning/README.md#offline-verification) · [Run new flights](reasoning/README.md#run-a-new-campaign) · [Project layout](docs/guide.md)

## License

[MIT](LICENSE) covers the original project software and accompanying documentation. Third-party dependencies, fonts, model outputs and raw flight archives are outside this grant. No endorsement by any model or simulator provider is implied.
