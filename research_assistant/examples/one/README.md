# The ONE으로 확인한 라우팅 성능 비교

2026년 12월 27일 WSL Ubuntu 22.04, OpenJDK 17에서 [The ONE 소스 c973bfb](https://github.com/akeranen/the-one/tree/c973bfb892ee3d624549a0142018f4d1dedf17d7)를 컴파일해 실행했습니다. [실제 보고서 6개](reports/)와 [실행 목록](runs.csv)으로 [집계 결과](RESULT.md)를 다시 만들 수 있습니다.

## 관찰 결과

Epidemic은 생성한 메시지 366개 중 293개, Binary Spray and Wait는 251개를 전달했습니다. 사본을 제한한 쪽은 전송 오버헤드 비율이 26.78에서 6.32로 낮아졌지만, 평균 전달률이 11.48%p 낮아지고 평균 지연이 24.07초 늘었습니다. 지연은 전달된 메시지에 한해 각 실행의 평균을 구한 뒤 시드 세 개에 같은 가중치를 주었습니다. 전달에 성공한 메시지 집합은 두 방식에서 다를 수 있습니다.

같은 설정으로 다시 컴파일하고 6개 실행을 반복한 뒤 원본과 비교했습니다. 보고서 6개 모두 바이트 단위로 일치했습니다. 같은 시드를 다시 실행한 결과이므로 표본 크기는 3쌍입니다. 이 소규모 검증은 다른 환경에서 성능 우위를 주장하거나 통계적 유의성을 판단하는 근거로는 부족합니다.

## 같은 조건으로 확인하기

[설정 파일](experiment.txt)에 사용한 조건을 담았습니다. The ONE의 기본 설정에 이 파일과 각 실행의 시드·라우터 설정을 차례로 적용합니다.

| 항목 | 값 |
|---|---|
| 이동 모형 | RandomWaypoint, 30노드, 900 × 900 m |
| 이동 속도, 대기 | 1~4 m/s, 0~15초 |
| 통신 거리, 속도 | 50 m, 250k 바이트/초 |
| 버퍼, 메시지 TTL | 10M, 15분 |
| 생성 간격, 크기 | 10~20초, 50k~100k 바이트 |
| 시뮬레이션 시간 | 1,800초, 갱신 주기 1초, 이동 초기화 120초 |
| 이동 난수 시드 | 1, 2, 3 |
| 프로토콜 | EpidemicRouter, SprayAndWaitRouter (이진 분배, 사본 6개) |

기존 보고서를 분석할 때는 연구 비서 폴더에서 아래 명령만 실행합니다.

```bash
python3 -B assistant.py evaluate examples/one/runs.csv --baseline EpidemicRouter
```

시뮬레이션까지 다시 실행할 때는 해당 버전의 The ONE 소스가 있는 별도의 작업 폴더에 experiment.txt를 복사합니다. 그 폴더에서 실행할 예시는 아래와 같습니다. 새 실행은 build/reports에 저장됩니다.

```bash
set -eu
bash compile.sh
mkdir -p build/reports
for seed in 1 2 3; do
  for router in EpidemicRouter SprayAndWaitRouter; do
    printf 'Scenario.name = %s_s%s\nMovementModel.rngSeed = %s\nGroup.router = %s\n' \
      "$router" "$seed" "$seed" "$router" > build/run.txt
    bash one.sh -b 1 experiment.txt build/run.txt
  done
done
```

새 보고서에 같은 목록을 쓰려면 runs.csv를 The ONE의 build 폴더에 복사해서 평가 명령의 CSV 경로로 지정합니다. 검증에 사용한 시뮬레이터는 임시 폴더에서 실행했으며 이 연구 비서에 포함되지 않습니다.
