# Astra Flight Control Bench

[**웹에서 비행 비교하기**](https://sungjaeyu.github.io/astra-flight-control-bench/?lang=ko) · [**영어 해설 영상 · 1분 20초**](https://sungjaeyu.github.io/astra-flight-control-bench/demo.mp4) · [영문 자막](reasoning/Flight-Control-EN.srt) · [기존 35초 영상](reasoning/Astra-Reasoning.mp4) · [결과 PDF](https://sungjaeyu.github.io/astra-flight-control-bench/results.pdf) · [English](README.md)

**모의 착륙에서 목표 지점과의 평균 오차는 PID 자동조종기가 2.14m, Astra가 10.42m였다.** 이륙 때는 Astra가 활주로 중심선에 평균 0.37m 더 가까웠다.

이륙과 착륙은 각각 다른 초기 상태에서 시작했다. 두 조종기 모두 계기값 14개를 읽고 모의 시간 2초마다 목표를 정했다. 그 사이에는 공통 제어기가 초당 120번 세스나 172P의 자세와 지상 방향을 제어했다. JSBSim은 답이 올 때까지 기다렸다.

| 기본 시험 평균 절대 오차 | Astra 6개 설정 | PID | 오차가 더 작았던 횟수 |
|---|---:|---:|---|
| 이륙 · 지상고 50ft에서 좌우 편차 | **2.61m** | 2.98m | Astra 52/72 |
| 착륙 · 180° 좌선회 후 활주로 길이 방향 오차 | 10.42m | **2.14m** | PID 61/72 |

**착륙 오차가 8.28m나 차이 나는데 왜 둘 다 통과했을까?** 다른 요건을 충족하면 활주로 시작점에서 350m 이내에 접지해도 통과한다. 정밀도는 목표인 150m 지점보다 얼마나 짧게 또는 길게 내렸는지로 측정했다. 좌우 편차는 이 수치에 포함하지 않았다.

**기본 비교 144쌍**은 초기 조건 4개(이륙·착륙 × 무풍·횡풍)에 Astra 설정 6개, 프롬프트 3종, 반복 2회를 조합한 결과다. PID는 매번 초기화했고 같은 조건에서는 같은 궤적이 나왔다. 서로 다른 기본 궤적은 4개로 각각 36번씩 비교했다. 두 조종기 모두 채점이 끝난 144편을 통과했다. 전체 실험에서 채점 전에 중단된 53건과 시간 초과 1건은 [별도 집계](reasoning/README.md#audit-and-exclusions)했다.

[PID 자동조종기](baseline/README.md)는 미리 정한 경로와 피드백 제어를 사용하며 무풍 이륙·착륙으로 조정했다. 추가 횡풍 조건까지 합치면 PID의 서로 다른 궤적은 8개다. 프롬프트 변경은 Astra에만 적용된다. [추가 횡풍 시험](baseline/README.md#errors-by-wind)에서는 이륙과 착륙 모두 PID의 평균 오차가 더 작았다.

[![횡풍 속 이륙과 착륙을 추론 설정별로 비교하는 리플레이 열기](reasoning/Astra-Reasoning-Cover.png)](https://sungjaeyu.github.io/astra-flight-control-bench/?lang=ko)

[PID 접지 순간 보기](https://sungjaeyu.github.io/astra-flight-control-bench/?lang=ko&run=D3_1&effort=pid&at=event) · [34.58m 앞에서 접지한 순간 보기](https://sungjaeyu.github.io/astra-flight-control-bench/?lang=ko&run=D1_2&effort=low&at=event) · [횡풍 이륙 보기](https://sungjaeyu.github.io/astra-flight-control-bench/?lang=ko&run=B3_1) · [오프라인 리플레이 다운로드](https://raw.githubusercontent.com/SungJaeYu/astra-flight-control-bench/main/reasoning/index.html)

## 추론 수준에 따라 오차가 줄었을까?

[모델 목록에 있는 6개 설정](reasoning/catalog.json)마다 이륙 12편과 착륙 12편을 비교했다. 무풍과 동쪽으로 부는 3m/s 횡풍에 프롬프트 3종을 조합하고 조건별로 독립 세션을 2회씩 실행했다. **채점을 마친 144편 모두 통과했다.**

| 요청한 추론 설정 | 이륙 시 중심선 편차 | 착륙 시 접지 오차 |
|---|---:|---:|
| Low | 2.89m | 14.98m |
| Medium | 2.87m | 9.34m |
| High | 2.36m | 10.36m |
| **XHigh** | **2.11m** | **8.54m** |
| Max | 2.65m | 9.83m |
| Ultra | 2.81m | 9.46m |

이륙은 지상고 50ft에서 중심선까지의 좌우 거리, 착륙은 첫 접지점과 목표점 사이의 활주로 길이 방향 거리를 절댓값으로 평균했다. 목표점은 활주로 시작점에서 150m이고, [통과 기준](PROTOCOL.md#scoring)은 0~350m 구간의 접지를 허용한다. Astra 설정 중 두 오차 모두 XHigh에서 가장 작았지만, 조건당 2회라서 설정 간 우열을 단정하기는 어렵다.

- **프롬프트**에 임무와 계기·조종 방법만 주면 평균 접지 오차가 16.40m였다. 채점 기준을 추가하면 7.62m, 트림과 조종 요령까지 주면 7.24m였다. 각 평균은 착륙 24편 기준이다.
- **횡풍**이 불 때 평균 이륙 편차는 4.32m로 무풍의 0.91m보다 컸다. [바람과 프롬프트별 상세 결과](reasoning/README.md#by-wind-and-prompt)

## Astra는 어디까지 조종했을까?

![Astra 또는 PID가 모의 시간 2초마다 목표를 정하면 고정 제어기와 JSBSim이 120Hz로 동작하고 계기값 14개를 돌려준다.](docs/loop.ko.svg)

Astra의 각 비행은 새 CLI 세션에서 [프롬프트 하나](protocol.py)로 시작했다. CLI 기본 지침과 계기 도구 설명은 유지했고, 이미지와 이전 비행 기록은 전달하지 않았다. Astra가 선회와 착륙 직전 기수를 드는 시점을 결정하고 [고정 제어기](engine.py)가 목표 자세를 추종하며 지상 방향을 제어했다. 추론 중에는 시뮬레이션을 멈췄다. 이상적인 계기값과 일정한 바람을 가정한 모의시험으로, 실시간 조종 가능성은 검증하지 않았다.

## 결과 재현

[비행별 데이터](reasoning/flights.csv) · [조건별 통계](reasoning/groups.csv) · [검증과 제외 사유](reasoning/README.md#audit-and-exclusions) · [기존 Low 단독 실험 120편](docs/low.ko.md)

기존 Astra 기록과 같은 조건으로 PID를 다시 실행해 **196쌍을 비교**했다. [PID 결과](baseline/summary.csv) · [비행별 비교](baseline/pairs.csv)

기본 화면의 168편은 위 144편과 서버 적용 수준을 확인할 수 없는 `persistent` 요청 24편을 합친 수치다. 추가 횡풍 시험 28편에서는 풍향을 뒤집거나 풍속을 두 배로 높여 조건당 1회씩 실행했다. 전체 196편 중 24편은 기존 Low 실험과 겹친다. 채점 직후 CLI가 종료된 1편은 재생 검증을 거쳐 점수를 유지했다.

Python 3.12에서 저장소 루트를 기준으로 실행한다. 모델을 호출하지 않고 저장된 프롬프트, 명령 시각, PID 출력과 비교표를 대조한다. 별도 동작 시험에서는 이륙 직전에 바람을 적용해 8개 조건에서 PID를 새로 실행한다.

~~~sh
python -m pip install jsbsim==1.3.3
python -m unittest discover -s reasoning -p 'test_matrix.py'
python -m unittest baseline.test_pid
~~~

**기존 비행의 완전 재현 여부는 실행 환경에 따라 달라진다.** Apple Silicon Mac에서 JSBSim 1.3.3으로 확인했을 때 B와 E의 첫 계기값이 기존 기록과 달랐고, G에서는 첫 명령 전에 기체 구조물이 지면에 닿았다. [원본 재현 검사](baseline/README.md#exact-replay)는 기존 초기화 방식과 매 시점의 값 비교를 그대로 유지한다. 별도 동작 시험 결과는 공개 점수에서 제외했다.

[재현 절차](reasoning/README.md#offline-verification) · [새 비행 실행](reasoning/README.md#run-a-new-campaign) · [프로젝트 구조](docs/guide.md)

## 라이선스

직접 작성한 소프트웨어와 관련 문서에 [MIT 라이선스](LICENSE)를 적용한다. 외부 의존성, 글꼴, 모델 출력과 원본 비행 기록은 적용 범위에서 제외한다.
