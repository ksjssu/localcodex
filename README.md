# Signal Lab

**네트워크 시뮬레이션과 로컬 AI를 연결하는 한국어 연구 도구입니다.** The ONE과 ns-3 실험을 실행하고 전달률과 지연을 분석한 뒤 Word, Excel, PowerPoint 보고서로 내보낼 수 있습니다.

## WSL에서 한 번에 시작하기

[ZIP 다운로드](https://github.com/ksjssu/localcodex/archive/refs/heads/main.zip) 후 압축을 풉니다. **`start.sh`가 보이는 폴더에서 WSL 터미널을 열고** 원하는 명령 하나를 실행하세요. 처음과 다음 실행에 같은 명령을 사용합니다.

**연구 대시보드 열기**

```bash
bash start.sh
```

**터미널에서 로컬 Codex 바로 쓰기**

```bash
bash start.sh --cli
```

터미널에 `/model`을 입력하면 **`qwen3.5:4b`**와 Ollama에 설치된 다른 도구 호출 지원 모델이 표시됩니다. 새 모델을 받았다면 로컬 터미널을 다시 시작하세요. 기본 `codex`의 모델 목록과 로그인 설정은 그대로 유지합니다.

아직 다운로드하지 않았다면 Git이 있는 WSL에서 아래 한 줄로 받을 수도 있습니다.

```bash
git clone https://github.com/ksjssu/localcodex.git && cd localcodex && bash start.sh
```

### 대화에서 최신 뉴스와 문서 작업 요청하기

새 세션에서 “최신 AI 뉴스 좀”을 입력하면 언론사 피드를 조회합니다. 문서에 본인 이름을 넣으려면 WSL에서 `codex-local set-name 홍길동`으로 자신의 이름을 먼저 등록하세요. 대시보드의 **문서 도구 → 이름 넣기**에서도 PPTX 표지와 일부 HWP 양식을 편집할 수 있습니다. [직접 실행 명령과 HWP 지원 범위](research_assistant/CODEX_LOCAL.md)를 참고하세요.

### 첫 실행 안내

- WSL2의 **Ubuntu x86_64**가 대상입니다. Ubuntu 22.04와 Python 3.10에서 검증했습니다. Windows 탐색기에서 폴더를 열었다면 주소 표시줄에 `wsl`을 입력해 해당 위치에서 WSL을 열 수 있습니다. Windows 기본 WSL 배포판이 Ubuntu라면 `Signal Lab.cmd`로도 시작할 수 있습니다.
- 필요한 Ubuntu 패키지가 없는 경우에만 `sudo` 암호를 요청할 수 있습니다. 처음 Codex에서 폴더 신뢰 여부를 묻는다면 작업할 폴더가 맞는지 확인하세요. 별도의 Node.js 설치나 OpenAI API 키는 필요하지 않습니다.
- 전체 설치는 호환되는 기존 도구를 재사용합니다. 전부 없을 때는 **Qwen3.5 4B 약 3.3GB, Ollama 약 1.76GB, Codex CLI 약 198MB**와 개발 도구를 받습니다. WSL 저장 공간은 10GB 이상 여유를 권장합니다. 최초 실행에는 네트워크와 시간이 필요합니다. 다운로드가 중단되면 같은 명령을 다시 실행하세요.
- 브라우저가 자동으로 열리지 않으면 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)에 접속하세요. 전체 실행은 당일 브리핑이 없을 때 공개 사이트에서 자료를 수집합니다. 매일 정해진 시각에 실행하려면 [Windows 예약 방법](AI-통신-브리핑/README.md)을 참고하세요.

| 명령 | 용도 |
| --- | --- |
| `bash start.sh --lite` | 모델과 시뮬레이터 설치를 건너뛰고 예제, CSV, 문서 도구부터 사용 |
| `bash start.sh --no-browser` | 브라우저를 자동으로 열지 않고 전체 서비스 시작 |
| `bash start.sh --brief` | 당일 브리핑 수집 |
| `bash start.sh --stop` | 이 실행기가 직접 시작한 서비스만 종료 |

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

## 설치 위치와 검증

- 실행 파일과 Python 가상 환경은 WSL의 `~/.local/share/signal-lab/`, 시뮬레이터는 `~/.local/share/research-assistant/`를 사용합니다. 대시보드 실행 로그는 `~/.local/state/signal-lab/`에 있습니다. 실행 중인 서비스를 재사용했다면 해당 서비스의 기존 로그를 확인하세요.
- 전용 실행기는 사용자 홈에서 동작하며 systemd 등록이 필요하지 않습니다. 실행기가 직접 띄운 Ollama에는 클라우드 기능을 끕니다. 기존 Ollama와 다른 서비스의 설정은 변경하지 않습니다.
- 개인 문서, 대화, SQLite 파일, 생성된 일일 브리핑, 모델 가중치와 시뮬레이터 바이너리는 Git에서 제외합니다. 소스·측정 예제·자동 설치 코드만 포함합니다.

전체 설치 후 아래 명령으로 검증할 수 있습니다. 샌드박스를 사용하는 테스트에는 Codex CLI와 각 컴파일러가 필요합니다.

```bash
export PATH="$HOME/.local/share/signal-lab/bin:$HOME/.local/bin:$PATH"
source "$HOME/.local/share/signal-lab/venv/bin/activate"
(cd deploy && python -B -m unittest)
(cd research_assistant && python -B -m unittest)
(cd AI-통신-브리핑 && python -B -m unittest)
```

[한국어 사용 안내](Signal%20Lab%20사용법.md)
