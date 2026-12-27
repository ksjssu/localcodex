# 라우팅 실험 자동 평가

`research_assistant` 폴더에서 실행합니다. [예제 CSV](examples/metrics/synthetic.csv)는 계산과 누락 처리를 검증하기 위해 만든 **합성 데이터**입니다. 시뮬레이터 측정값으로 인용하면 안 됩니다.

```bash
python3 -B assistant.py evaluate examples/metrics/synthetic.csv --baseline Epidemic
```

## 지표를 직접 입력하는 방법

UTF-8 CSV 한 행은 한 시나리오에서 한 프로토콜을 한 시드로 실행한 결과입니다. 아래 여섯 열만 사용합니다. 시나리오·프로토콜·시드 조합이 중복되면 중단합니다.

| 열 | 입력 기준 |
|---|---|
| scenario | 노드 수, 이동 모형, 버퍼, TTL 등 비교 조건이 같을 때만 같은 이름 사용 |
| protocol | 라우팅 프로토콜 이름. 대소문자를 구별하며 `--baseline`과 일치해야 함 |
| seed | 동일한 이동·메시지 발생 조건을 나타내는 시드. 문자열로 비교하므로 01과 1은 다름 |
| delivery_prob | 전달률을 0~1로 입력. 예를 들어 80%는 0.8 |
| latency_avg | 전달 성공 메시지의 평균 지연을 초 단위로 입력 |
| overhead_ratio | 실험 전체에 동일한 정의를 적용한 오버헤드 비율. 0 이상이며 1을 넘을 수 있음 |

전달 성공 건수가 0인 실행의 전달률은 0으로 두고 지연과 오버헤드는 비워 둡니다. 이 경우에만 NaN, N/A, Inf, Infinity도 결측치로 인식합니다. 생성된 메시지 자체가 없는 실행은 전달률을 정의할 수 없으므로 사전에 분리합니다. ns-3의 측정값도 같은 형식으로 변환할 수 있습니다. 전달률의 분모, 오버헤드의 정의와 시간 단위가 다른 실험은 따로 평가하세요.

## The ONE 보고서 파일을 직접 연결하는 방법

이미 [MessageStatsReport](https://github.com/akeranen/the-one/blob/master/src/report/MessageStatsReport.java) 출력이 있다면 세 지표 대신 보고서 경로를 넣은 UTF-8 CSV를 같은 명령에 전달할 수 있습니다. 예를 들어 아래 목록을 `runs.csv`로 저장하고 `python3 -B assistant.py evaluate runs.csv --baseline Epidemic`을 실행합니다. 다음 경로는 형식 설명을 위한 예시입니다.

```csv
scenario,protocol,seed,report
Nodes50,Epidemic,1,reports/epidemic-1_MessageStatsReport.txt
Nodes50,Proposed,1,reports/proposed-1_MessageStatsReport.txt
```

각 보고서에는 created, delivered, delivery_prob, latency_avg, overhead_ratio가 한 번씩 있어야 합니다. 생성 메시지 수가 0이거나 전달 수가 생성 수보다 크면 중단합니다. 표시된 전달률이 반올림 범위에서 메시지 수와 일치하는지 검사하고, 비교에는 전달 수를 생성 수로 나눈 값을 사용합니다. 소수점은 마침표를 사용합니다.

목록과 같은 폴더 또는 하위 폴더에 있는 UTF-8 텍스트 파일만 읽습니다. 파일당 최대 1MiB이며 절대 경로, 상위 경로 이동, 외부를 가리키는 심볼릭 링크는 거부합니다. 시나리오 이름과 시드는 목록에서 가져오므로 각 행이 올바른 실험 파일을 가리키는지 확인하세요.

## 결과 읽기

- 같은 시나리오에서 공통 시드만 짝지어 후보와 기준을 비교합니다. 한쪽에만 있는 시드는 제외 목록에 표시합니다. 여러 프로토콜이 있을 때 각 후보의 비교 대상 시드 집합이 다를 수 있습니다.
- 각 시드에 같은 가중치를 줍니다. 전송 메시지가 많은 실행에 별도 가중치를 부여하지 않습니다. 한쪽이라도 전달률이 0이면 그 쌍은 전달률 비교에만 사용합니다.
- 변화량은 시드별 후보값에서 기준값을 뺀 차이의 평균입니다. 표준편차는 이 차이의 표본 표준편차이고, 한 쌍만 있으면 생략합니다. 전달률 차이는 퍼센트포인트(%p)로 표기합니다. 오버헤드는 무차원 비율의 차이입니다.
- 합성 예제 Synthetic-50에서 전달률은 70%에서 80%로 10%p 개선되고, 오버헤드 비율은 11에서 8로 줄지만 지연은 50초에서 60초로 늘어납니다. Synthetic-100에서는 전달률 두 쌍과 지연·오버헤드 한 쌍만 비교할 수 있습니다.
- 각 지표의 개선·악화와 승·무·패는 관측값의 방향을 설명합니다. 표본의 대표성, 통계적 유의성 또는 특정 알고리즘의 일반적 우수성은 이 도구로 판정할 수 없습니다.
