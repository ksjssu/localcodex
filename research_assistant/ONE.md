# 로컬 The ONE 실험

[시작 안내](../README.md)를 따라 환경을 준비한 뒤 WSL에서 `research_assistant` 폴더를 열고 실행합니다. 최초 설치 시 인터넷이 필요합니다. 준비된 시뮬레이터와 분석기에는 모델 호출이나 인터넷 연결이 필요하지 않습니다.

```bash
python3 -B one_runner.py ./trial-01 --nodes 30 --seeds 3 --copies 6
python3 -B assistant.py evaluate ./trial-01/runs.csv --baseline EpidemicRouter
```

결과 폴더는 새 폴더 또는 비어 있는 폴더를 지정합니다. `experiment.txt`는 적용한 조건, `reports/`는 프로토콜과 시드별 MessageStatsReport 원본, `runs.csv`는 분석기가 읽는 목록입니다. 새 결과는 실행이 끝난 후에만 복사합니다.

| 입력 | 허용값 | 기본값 |
|---|---:|---:|
| 노드 수 | 10~100 | 30 |
| 이동 시드 개수 | 1~5 | 3 |
| Binary Spray and Wait의 초기 사본 수 | 2~20 | 6 |

모든 값은 정수입니다. 시드 1부터 지정한 수까지 Epidemic과 Binary Spray and Wait를 각각 실행합니다. 기본 설정은 시드 3가지 × 프로토콜 2개로 총 6회입니다. 시뮬레이션 시간은 각 1,800초이며 [기본 실험 조건](examples/one/README.md)을 따릅니다. 이 PC에서 기본 조건으로 생성한 보고서 여섯 개가 기존 [검증 자료](examples/one/reports/)와 바이트 단위로 일치했습니다.

## 실행 환경

[시뮬레이터 설치기](../deploy/simulators.py)는 [The ONE 고정 버전](https://github.com/akeranen/the-one/tree/c973bfb892ee3d624549a0142018f4d1dedf17d7)의 소스 압축 파일을 받아 SHA-256을 대조하고, 임시 홈에서 JDK로 컴파일해 10개 노드 실험을 실행합니다. 두 프로토콜을 모두 확인한 뒤 WSL의 `~/.local/share/research-assistant/the-one/source`에 배치합니다. 기존 설치가 있으면 덮어쓰지 않고 실행만 점검합니다. 소스의 LICENSE.txt에서 사용 조건을 확인할 수 있습니다. Codex CLI 샌드박스에서 검증한 설정만 실행하며 별도 임시 폴더를 사용합니다. 실행당 45초, 일괄 실행 총 180초의 대기 한도가 있습니다.

설치만 다시 점검하려면 저장소 루트에서 `python3 -B deploy/simulators.py`를 실행하세요. 컴파일된 파일을 다시 만들어야 할 때는 `research_assistant` 폴더에서 `python3 -B one_runner.py --prepare`를 실행합니다. 설치 원본은 [GitHub 커밋 압축 파일](https://codeload.github.com/akeranen/the-one/tar.gz/c973bfb892ee3d624549a0142018f4d1dedf17d7)이며 검증한 압축 파일의 SHA-256은 `4d7704f0d9113c828f0618520dbc12aaee131a143756617da27ac5d9477a3f33`입니다. 대시보드 실험의 재현성을 위해 `examples/one/experiment.txt`가 변경되면 실행을 중단합니다.
