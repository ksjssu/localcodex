# Signal Lab

**네트워크 시뮬레이션과 로컬 AI를 연결하는 한국어 연구 도구입니다.** The ONE과 ns-3 실험을 실행하고 전달률과 지연을 분석한 뒤 Word, Excel, PowerPoint 보고서로 내보낼 수 있습니다.

![Signal Lab 연구 대시보드](research_assistant/preview.png)

## 주요 기능

| 도구 | 사용 범위 |
| --- | --- |
| [로컬 AI와 Codex CLI](research_assistant/CODEX_LOCAL.md) | Ollama의 Qwen3.5 4B로 대화하고 프로젝트에서 코드 수정과 테스트 실행 |
| [The ONE](research_assistant/ONE.md) | Epidemic과 Binary Spray and Wait를 같은 이동 시드로 비교 |
| [ns-3](research_assistant/NS3.md) | 5개 노드의 링크 장애와 복구에 따른 경로 전환 확인 |
| [실험 평가](research_assistant/METRICS.md) | CSV 및 The ONE 보고서의 전달률, 지연, 오버헤드 분석 |
| [코드 검증과 하네스 실험](research_assistant/README.md) | 계획·구현·검토 역할 분리, 수정 반복, 별도 과제에서 지침 비교 |
| 문헌·기억 | PDF와 TXT 본문 키워드 검색, 쪽 번호 확인, 프로젝트별 SQLite 기록 |
| 문서 도구 | 실험 결과를 DOCX, XLSX, PPTX, Markdown으로 저장하고 Office 파일의 구조와 필수 문구 검사 |
| [데일리 브리핑](AI-통신-브리핑/README.md) | AI·통신 뉴스와 논문, AI 서비스, 주요 인물 발언 후보를 수집하고 출처 표시 |

## 먼저 결과 확인하기

[The ONE에서 얻은 실제 측정값](research_assistant/examples/one/RESULT.md)과 [ns-3 경로 전환 결과](research_assistant/examples/ns3/result.json)를 바로 열어볼 수 있습니다. 기본 The ONE 예제는 30개 노드와 이동 시드 3개로 실행했습니다. 이 조건에서만 Epidemic의 평균 전달률은 80.05%, Binary Spray and Wait는 68.58%였습니다. [재현 조건](research_assistant/examples/one/README.md)을 확인한 후 비교하세요.

## 실행 환경

검증 환경은 Windows의 WSL2 Ubuntu 22.04, Python 3.10, OpenJDK 17, g++, Codex CLI와 Ollama입니다. 웹 서버는 현재 PC의 127.0.0.1에 바인딩합니다.

저장소 루트에서 다음 명령을 실행합니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B research_assistant/assistant.py evaluate research_assistant/examples/one/runs.csv --baseline EpidemicRouter
python -B research_assistant/dashboard.py
```

브라우저에서 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)를 엽니다. 예제 결과 열람과 CSV 평가는 모델 없이 사용할 수 있습니다.

- **로컬 추론**에는 Ollama가 필요합니다. 서버에서 `OLLAMA_NO_CLOUD=1`을 설정하고 `ollama pull qwen3.5:4b`로 모델을 준비하세요. 모델 가중치는 저장소에 포함하지 않습니다.
- **샌드박스와 시뮬레이터**에는 Codex CLI와 별도의 시뮬레이터 설치가 필요합니다. 실행 위치와 버전은 위의 The ONE 및 ns-3 문서를 참고하세요. ns-3 예제에는 소스와 실행 파일 해시 검사가 있으므로 다른 컴파일 환경에서는 재현 여부를 확인해야 합니다.
- **Windows 실행기**는 WSL 사용자 서비스 두 개가 이미 구성돼 있을 때 사용합니다. [서비스 예시](deploy/)는 저장소가 `~/signal-lab`에 있고 Ollama와 Codex 실행 파일이 PATH에 있는 경우를 기준으로 합니다. 실제 설치 경로에 맞게 조정하세요. Windows 브리핑 예약은 선택 사항입니다.
- **데이터 관리**를 위해 개인 문서, 모델, 인증 정보, SQLite 파일, 생성된 일일 브리핑, 시뮬레이터 바이너리는 제외했습니다. 예제 디렉터리에는 검증에 사용한 입력과 비식별 측정 결과만 포함합니다. 공개 정보 수집에는 인터넷 연결이 필요합니다.

## 검증

```bash
(cd research_assistant && python -B -m unittest)
(cd AI-통신-브리핑 && python -B -m unittest)
```

코드 검증 테스트에는 Codex CLI의 Linux 샌드박스, JDK와 g++가 필요합니다. The ONE 재현 테스트 일부는 준비된 시뮬레이터가 있을 때만 실행합니다.

[한국어 사용 안내](Signal%20Lab%20사용법.md)
