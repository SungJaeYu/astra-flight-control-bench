# Astra Flight Control Bench

[**웹에서 비행 비교하기**](https://sungjaeyu.github.io/astra-flight-control-bench/?lang=ko) · [**영어 해설 영상 · 1분 20초**](https://sungjaeyu.github.io/astra-flight-control-bench/demo.mp4) · [영문 자막](reasoning/Flight-Control-EN.srt) · [기존 35초 영상](reasoning/Astra-Reasoning.mp4) · [결과 PDF](https://sungjaeyu.github.io/astra-flight-control-bench/results.pdf) · [English](README.md)

**기본 시험에서 이륙 편차는 Astra가, 착륙 오차는 PID 자동조종기가 더 작았다.** 두 조종기 모두 채점을 마친 144회씩을 통과했다. JSBSim 세스나 172P의 초기 상태, 계기값 14개, 조종 명령과 채점 기준을 맞췄다.

| 기본 시험 평균 절대 오차 | Astra 6개 설정 | PID | 오차가 더 작았던 횟수 |
|---|---:|---:|---|
| 이륙 시 지상고 50ft | **2.61m** | 2.98m | Astra 52/72 |
| 180° 좌선회 후 접지 | 10.42m | **2.14m** | PID 61/72 |

[PID 자동조종기](baseline/README.md)는 미리 정한 경로와 피드백 제어를 사용하며 무풍 이륙·착륙으로 조정했다. 196회 모두 새로 초기화했지만 서로 다른 궤적은 8개다. 프롬프트 변경은 Astra에만 적용된다. [추가 횡풍 시험](baseline/README.md#errors-by-wind)에서는 이륙과 착륙 모두 PID의 평균 오차가 더 작았다.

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

기본 화면의 168편은 위 144편과 서버 적용 수준을 확인할 수 없는 `persistent` 요청 24편을 합친 수치다. 추가 횡풍 시험 28편에서는 풍향을 뒤집거나 풍속을 두 배로 높여 조건당 1회씩 실행했다. 전체 196편 중 24편은 기존 Low 실험과 겹친다. 채점 전 중단 53건과 시간 초과 1건은 따로 집계했다. 채점 직후 CLI가 종료된 1편은 재생 검증을 거쳐 점수를 유지했다.

Python 3.12에서 저장소 루트를 기준으로 실행한다. 모델을 호출하지 않고 저장된 조종 명령으로 비행을 재현한다.

~~~sh
python -m pip install jsbsim==1.3.3
python -m unittest discover -s reasoning -p 'test_matrix.py'
python -m unittest baseline.test_pid
python reasoning/replay.py --output rebuilt
python baseline/bench.py --output rebuilt/baseline
~~~

[재현 절차](reasoning/README.md#offline-verification) · [새 비행 실행](reasoning/README.md#run-a-new-campaign) · [프로젝트 구조](docs/guide.md)

## 라이선스

직접 작성한 소프트웨어와 관련 문서에 [MIT 라이선스](LICENSE)를 적용한다. 외부 의존성, 글꼴, 모델 출력과 원본 비행 기록은 적용 범위에서 제외한다.
