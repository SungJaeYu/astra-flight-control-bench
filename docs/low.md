# Original study · 120 flights on Low

[Back to the reasoning comparison](../README.md) · [한국어](low.ko.md) · [Replay two flights side by side](https://sungjaeyu.github.io/astra-flight-control-bench/low/)

This study used ten repeats for each of four scenarios and three prompts. The later comparison includes repeats 1 and 2 from every cell, a total of 24 shared flights. Run all commands below from the repository root.

[Original video](../demo/low/Astra-Flight-Control.mp4) · [Original PDF](../demo/low/Astra-Flight-Control.pdf) · [Low replay](https://raw.githubusercontent.com/SungJaeYu/astra-flight-control-bench/main/demo/low/index.html) · [Original data](../results/low)

**Can a language model fly a 180° approach and land in a crosswind using only instrument readings?** GPT-6.3 Astra on Low passed **30/30 crosswind landings** in this JSBSim setup. Across all 120 flights, **0/540** matched pairs used exactly the same sequence of commands.

[![JSBSim replay of run D3_1 through the banked approach and touchdown](../demo/low/approach.gif)](../demo/low/Astra-Flight-Control.mp4)

*An accelerated replay of D3_1, the first P3 crosswind landing. The film also shows takeoff B3_1 and the full result distribution. The pilot saw only numbers. All graphics were rendered afterwards.*

## What changed with the prompt?

Each error value summarizes 10 flights with one starting state and one prompt. **P1** describes the mission, runway, instruments and controls. **P2** adds the scoring rules. **P3** also supplies trim and piloting guidance. The wind cases use a steady 3 m/s flow toward the east. Bold marks the lowest observed mean in each row.

| Scenario | Passed | P1 | P2 | P3 |
|---|---:|---:|---:|---:|
| Takeoff · calm | 30/30 | 1.04 | **1.03** | 1.16 |
| Takeoff · wind | 30/30 | **3.92** | 4.70 | 4.53 |
| Landing · calm | 30/30 | 21.00 | **9.22** | 10.68 |
| Landing · wind | 30/30 | 20.41 | **8.48** | 8.68 |

Values are **mean absolute error in meters**. For takeoff this is lateral offset at 50 ft AGL. For landing this is distance along the runway from the 150 m aim point at first contact. The two errors measure different axes.

- The three landing means across both winds were **20.71 / 8.85 / 9.68 m** for P1 / P2 / P3. Mean absolute lateral offset at touchdown was 0.13 m.
- Takeoff offset averaged **1.08 m in calm air** and **4.39 m with crosswind** across prompts.
- Adding flight guidance to the scoring rules changed landing error by **+1.47 m [-5.90, +9.10]** in calm air and **+0.20 m [-5.14, +5.69]** in wind. Brackets show exploratory 95% bootstrap intervals for P3 minus P2. With only 10 runs per cell the ranking is uncertain. [All comparisons](../results/low/contrasts.csv)

<details>
<summary>All 12 cells, dispersion and first-command matches</summary>

| Cell | Pass | Mean error | SD | Median | Max | Mean sink (m/s) | Same first command |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 10/10 | 1.04 | 0.24 | 1.11 | 1.32 | — | 45/45 |
| A2 | 10/10 | 1.03 | 0.30 | 1.11 | 1.36 | — | 18/45 |
| A3 | 10/10 | 1.16 | 0.34 | 1.20 | 1.65 | — | 16/45 |
| B1 | 10/10 | 3.92 | 0.78 | 4.09 | 5.25 | — | 16/45 |
| B2 | 10/10 | 4.70 | 0.99 | 4.92 | 5.80 | — | 29/45 |
| B3 | 10/10 | 4.53 | 0.73 | 4.51 | 5.85 | — | 45/45 |
| C1 | 10/10 | 21.00 | 7.83 | 22.35 | 30.67 | 0.94 | 0/45 |
| C2 | 10/10 | 9.22 | 8.92 | 6.13 | 25.97 | 1.02 | 0/45 |
| C3 | 10/10 | 10.68 | 9.00 | 9.32 | 33.79 | 1.02 | 0/45 |
| D1 | 10/10 | 20.41 | 10.60 | 21.54 | 34.58 | 1.10 | 0/45 |
| D2 | 10/10 | 8.48 | 4.94 | 6.28 | 15.79 | 1.07 | 1/45 |
| D3 | 10/10 | 8.68 | 7.67 | 7.88 | 21.46 | 1.07 | 0/45 |

A, B, C and D follow the row order above. The number denotes the prompt. Error statistics are in meters. SD is the sample standard deviation. First-command matches use all unordered pairs within that cell.

</details>

## How repeatable was it?

| Check | Observed |
|---|---:|
| Flights passing all gates | 120/120 |
| Pairs agreeing on pass or fail | 540/540 |
| Pairs with the same first command | 170/540 |
| Pairs with identical command sequences | 0/540 |
| Pairs with identical 120 Hz positions throughout | 0/540 |

There are 45 pairs per condition. Pairs reuse flights. The first command matched in **169/270 takeoff pairs** and only **1/270 landing pairs**. The first command already differed in 370 pairs before the controls could change any next observation. Across cells, the estimated fractions of 2, 4 and 10 trials all passing were 100.0%, 100.0% and 100.0%. Even a 10/10 cell has a 95% Wilson lower bound of about 72% under the binomial model.

## How did the loop work?

Each flight started in a fresh ephemeral CLI session with one user prompt and the first 14 numeric readings. Every two simulated seconds, Astra chose pitch and bank targets, throttle and ground heading. Fixed servos followed those commands at 120 Hz. JSBSim paused during inference. The landing task required a banked left turn, main-gear contact within the scoring envelope and at least five seconds on the runway.

A separate replay checked **2,247 commands** over **524,353 simulation ticks**. The median wall time per flight was 85.2 s. The median gap from a tool response to the next control request was 3.04 s across the 96 runs with event timing. All 1,703 measured gaps exceeded the simulated two-second command period. These timings include infrastructure delays. [Timing and usage](../results/low/resources.csv)

**Limits.** Four starting conditions, one aircraft, steady wind, idealized sensor values and one reasoning setting. The prompt variants change both length and content. Default CLI instructions and the tool schema remain. We recorded 4 interrupted processes separately and restarted their unscored slots from fresh sessions. No scored flight was replaced. The findings concern this simulated task only.

## Replay locally

Save [index.html](https://raw.githubusercontent.com/SungJaeYu/astra-flight-control-bench/main/demo/low/index.html) to disk and open it in a recent browser. Choose a condition and two repeats, then jump to the first divergent decision or touchdown. The English / Korean viewer works offline. [Download the full project](https://github.com/SungJaeYu/astra-flight-control-bench/archive/refs/heads/main.zip) for the logs and code.

~~~sh
python -m pip install jsbsim==1.3.3
python -m analysis.unpack
python -m unittest -v tests.test_bench tests.test_statistics
python -m analysis.verify --results-csv results/low/flights.csv
~~~

These commands replay recorded actions without calling a model. See the [flight protocol](PROTOCOL.md), [column guide](../results/low/README.md) and [media build instructions](../tools/README.md) for details.

Independent simulation study · 17 December 2026
