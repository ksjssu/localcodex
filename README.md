# Signal Lab · 내 PC에서 쓰는 AI 연구 비서

Windows에서 한국어로 AI와 대화하고, 네트워크 실험을 돌리고, 결과를 Word·Excel·PowerPoint로 저장할 수 있습니다. 기본 모델은 이 PC에서 실행되는 **Qwen3.5 4B**입니다. OpenAI API 키나 유료 구독 없이 시작할 수 있습니다.

**[ZIP 다운로드](https://github.com/ksjssu/localcodex/archive/refs/heads/main.zip)** · [첫 실행](#첫-실행) · [휴대폰 연결](#휴대폰-연결) · [터미널에서 코딩하기](#터미널에서-코딩하기) · [문제 해결](#문제-해결)

## 첫 실행

Windows에서 **WSL2와 Ubuntu**를 사용합니다. WSL은 Windows 안에서 Ubuntu를 실행하는 기능입니다. Intel·AMD 64비트 PC가 대상이며 Ubuntu 22.04에서 검증했습니다.

<details>
<summary><strong>Ubuntu를 처음 쓰거나 설치 여부를 모르면 여기를 펼치세요.</strong></summary>

1. Windows 시작 메뉴에서 **PowerShell**을 검색해 **관리자 권한으로 실행**합니다.
2. 아래 명령으로 설치된 Ubuntu가 있는지 확인합니다. Ubuntu 행의 `VERSION`이 `2`면 이 단계를 마치고 아래의 ZIP 다운로드로 넘어가세요.

   ```powershell
   wsl -l -v
   ```

3. WSL 또는 Ubuntu가 없다면 같은 PowerShell 창에서 아래 명령을 실행합니다.

   ```powershell
   wsl --install -d Ubuntu-22.04
   ```

4. Windows를 다시 시작하고 시작 메뉴에서 **Ubuntu 22.04**를 엽니다. 처음 한 번은 Ubuntu용 사용자 이름과 비밀번호를 만듭니다. 비밀번호를 입력할 때 화면에 글자나 별표가 나타나지 않아도 정상입니다.

이미 설치된 Ubuntu의 `VERSION`이 `1`이라면 [Microsoft WSL 설치 및 버전 전환 안내](https://learn.microsoft.com/ko-kr/windows/wsl/install)를 확인하세요.

</details>

### 1. 다운로드하고 압축 풀기

1. **[Signal Lab ZIP 받기](https://github.com/ksjssu/localcodex/archive/refs/heads/main.zip)**를 누릅니다.
2. 다운로드한 `localcodex-main.zip`을 마우스 오른쪽 버튼으로 클릭하고 **모두 압축 풀기**를 선택합니다.
3. 압축을 푼 폴더에서 **`start.sh`와 `Signal Lab.cmd`가 나란히 보이는 위치**까지 들어갑니다. 같은 이름의 폴더가 한 번 더 보이면 그 안으로 들어가세요.

### 2. 실행하기

**가장 쉬운 방법**은 `Signal Lab.cmd`를 두 번 클릭하는 것입니다. Windows의 기본 WSL 배포판이 Ubuntu일 때 사용할 수 있습니다.

**WSL에서 직접 실행하려면** 같은 폴더에서 파일 탐색기 주소 표시줄을 클릭하고 `wsl`을 입력한 뒤 Enter를 누르세요. 열린 **Ubuntu 터미널**에 아래 한 줄을 붙여넣습니다.

```bash
bash start.sh
```

두 방법 중 **하나만** 실행하면 됩니다. 다음에 다시 열 때도 같은 방법을 사용하세요.

- **첫 실행**에는 인터넷이 필요합니다. 모두 새로 받으면 모델 약 3.3GB, Ollama 약 1.76GB, Codex CLI 약 198MB와 개발 도구를 다운로드합니다. WSL 저장 공간은 10GB 이상 여유를 권장합니다.
- `sudo` 비밀번호를 물으면 Ubuntu를 처음 설정할 때 만든 비밀번호를 입력하고 Enter를 누르세요. 설치가 진행되는 동안 창을 열어 두세요.
- **화면부터 둘러보려면** 전체 설치 대신 `bash start.sh --lite`를 실행하세요. 모델과 시뮬레이터를 받지 않고 예제 결과, CSV 분석, 문서 내보내기를 써 볼 수 있습니다.

<details>
<summary>Git이 설치된 WSL에서 다운로드부터 한 줄로 실행하기</summary>

ZIP 다운로드를 생략하고 새 폴더에 처음 설치할 때 사용합니다.

```bash
git clone https://github.com/ksjssu/localcodex.git && cd localcodex && bash start.sh
```

다음부터는 복제한 `localcodex` 폴더에서 `bash start.sh`만 실행하세요.

</details>

### 3. 화면에서 첫 결과 확인하기

브라우저가 열리지 않으면 **[내 PC의 대시보드 열기](http://127.0.0.1:8765/)**를 누르세요. 이 주소는 Signal Lab을 실행한 PC에서만 열립니다.

1. **연구 개요 → 라우팅 실험 결과**에서 기본 예제의 전달률을 확인합니다. Epidemic **80.05%**, Spray and Wait **68.58%**가 보이면 예제 데이터를 읽은 것입니다.
2. 전체 설치를 했다면 왼쪽 아래 **로컬 모델 준비됨**을 확인하고 **실험 결과 해석**을 누릅니다. AI가 위 실험의 수치를 읽고 답합니다.
3. **문서 도구 → 실험 보고서 내보내기 → Excel**을 누릅니다. 내려받은 파일에서 수치와 차트를 확인하세요.

![Signal Lab 연구 개요 화면. 왼쪽에는 연구 메뉴, 가운데에는 AI 질문창과 라우팅 실험 그래프, 오른쪽에는 데일리 브리핑이 있습니다.](research_assistant/preview.png)

## 휴대폰 연결

PC에서 실행 중인 모델과 대화를 휴대폰 브라우저에서 이어서 쓸 수 있습니다. 기본은 **연결 꺼짐**입니다. PC에서 공유할 프로젝트를 먼저 선택하세요.

1. **환경 선택** · PC와 휴대폰을 같은 사설망에 연결하세요. 이미 두 기기에서 Tailscale을 사용한다면 해당 주소도 선택할 수 있습니다. 공인 주소만 보유한 PC는 [모바일 핫스팟 또는 Android USB 연결 안내](research_assistant/PHONE_NETWORK.md)를 먼저 확인하세요.
2. **PC** · 대시보드 오른쪽 위 **휴대폰 연결 → 연결 방식 → 연결 코드 만들기**를 누릅니다.
3. **휴대폰** · 3분 안에 QR을 읽거나 표시된 HTTPS 주소를 열어 연결 번호 8자리를 입력합니다. 자체 서명 인증서를 사용합니다. 인증서 경고가 나오면 휴대폰의 SHA-256 지문을 PC에 표시된 값과 대조하세요. 확인할 수 없거나 다르면 중단하세요.
4. **PC** · 두 화면의 확인 번호 6자리가 같고 본인이 보낸 요청일 때만 승인합니다.
5. **휴대폰** · 대화 목록에서 이어갈 대화를 선택하거나 새로 시작합니다. 하단 **결과**와 **브리핑**에서 측정값과 뉴스를 볼 수 있습니다. PC에서는 **AI 연구 대화 → 대화 기록**을 열면 됩니다.

한 번에 기기 한 대에 한 프로젝트를 최대 8시간 공유합니다. 해당 프로젝트의 대화·결과 열람과 문헌·기억 참조를 허용합니다. 코드 실행, 파일 편집, 기억 관리, 다른 프로젝트 조회는 허용하지 않습니다. 사용 후 PC의 **연동 관리 → 연결 종료**를 누르세요. 컴퓨터와 대시보드가 실행 중이어야 하며 방화벽을 끄거나 공유기 포트를 인터넷에 공개할 필요가 없습니다.

[휴대폰 전용 화면 미리보기](research_assistant/mobile-preview.png) · [연결 방식별 준비와 문제 해결](research_assistant/PHONE_NETWORK.md)

## 대화와 실험 활용하기

- **대화 기록**에서 제목·본문을 검색하고 자주 쓰는 대화를 별표로 고정하세요. 새 대화를 시작해도 이전 기록이 유지됩니다. **저장**으로 현재 대화를 Markdown 파일로 내려받을 수 있습니다.
- 왼쪽 아래 **모델 이름**을 누르면 이 PC의 로컬 모델을 선택하고 메모리 사용량, 문맥 길이, 이미지·도구·추론 지원 여부를 확인할 수 있습니다. 온도와 출력 길이, 추론 사용 여부는 다음 대화 요청에 적용됩니다. 추론을 사용해도 최종 답변만 표시합니다.
- **이미지 첨부**로 그래프나 오류 화면을 추가하고 질문하세요. 이미지 지원 모델에서 JPEG·PNG·WebP 한 장을 받습니다. 최대 6MiB, 2,000만 화소이며 이미지 자체는 대화 기록에 보관하지 않습니다. 답변에는 이미지에서 읽은 정보가 남을 수 있습니다.
- **라우팅 실험**의 노드 수에 `10,12`처럼 서로 다른 값을 최대 세 개까지 입력하세요. 같은 사본 수와 시드로 실험한 후 그래프의 조건을 바꿔 볼 수 있습니다. **원본과 설정 ZIP**에는 실행 목록과 설정, The ONE 원본 보고서, 비교표가 들어갑니다.

## 터미널에서 코딩하기

대시보드 없이 로컬 Codex부터 사용하려면 **`start.sh`가 있는 폴더의 Ubuntu 터미널**에서 실행합니다.

```bash
bash start.sh --cli
```

처음에 폴더를 신뢰할지 물으면 화면의 경로를 확인하세요. 일반 모드에서는 AI가 현재 폴더의 파일을 수정할 수 있습니다.

**Codex 대화창**이 열리면 아래 내용을 한 줄씩 입력해 보세요.

1. `/model`을 입력하고 `qwen3.5:4b`를 선택합니다. 모델이 하나만 설치돼 있으면 한 개만 표시됩니다.
2. `이 폴더의 README.md를 읽고 주요 기능을 세 줄로 설명해 줘. 파일은 수정하지 마.`라고 요청합니다.
3. `/exit`를 입력하면 Ubuntu 터미널로 돌아갑니다.

다른 프로젝트에서 사용하려면 Ollama가 실행 중인 상태에서 **작업할 폴더**를 열고, 탐색기 주소 표시줄에 `wsl`을 입력한 뒤 아래 명령을 실행하세요. 읽기 전용으로 시작하려면 끝에 `--read-only`를 붙입니다.

```bash
~/.local/bin/codex-local
```

## 자주 쓰는 기능

| 하고 싶은 일 | 대시보드에서 누를 곳 |
| --- | --- |
| AI·통신 뉴스와 논문 보기 | **데일리 브리핑 → 새로 수집**. [매일 자동 수집 예약](AI-통신-브리핑/README.md)은 별도 설정입니다. |
| 논문을 읽고 출처 확인하기 | **문헌 검색 → 자료 추가**에서 PDF 또는 TXT를 등록합니다. 스캔본은 먼저 문자 인식이 필요합니다. |
| PPT 표지에 이름 넣기 | **문서 도구 → 이름 넣기**에서 파일과 이름을 입력하고 사본을 내려받습니다. [일부 HWP 양식](research_assistant/CODEX_LOCAL.md)은 추가 설정이 필요합니다. |
| 두 라우팅 방식 비교하기 | **라우팅 실험 → The ONE → 시뮬레이션 실행**. [실험 조건](research_assistant/ONE.md)과 [결과표](research_assistant/examples/one/RESULT.md)를 참고하세요. |
| 링크 장애 전후 비교하기 | **라우팅 실험 → ns-3 → ns-3 실행**. [5개 노드의 경로 전환 예제](research_assistant/NS3.md)입니다. |
| 내 실험 결과 분석하기 | **라우팅 실험 → CSV 결과 가져오기**. [CSV 형식과 예제](research_assistant/METRICS.md)를 확인하세요. |
| 코드 수정과 재검증 해 보기 | **코드 검증**에서 C++·Java 예제를 선택합니다. **하네스 실험**은 수정 지침의 효과를 [별도 과제로 비교](research_assistant/README.md)합니다. |
| 프로젝트별 메모 남기기 | **프로젝트 기억 → 새 기억**에 다음 작업에서 참고할 내용을 적습니다. |

<details>
<summary>Ubuntu 터미널에서 뉴스 원문 확인하기 · PPTX 사본 만들기</summary>

전체 설치 또는 CLI 설치 후 **Ubuntu 터미널**에서 실행합니다. Codex 대화창에 있다면 먼저 `/exit`를 입력하세요.

```bash
~/.local/bin/codex-local news ai
```

문서 작업은 파일이 들어 있는 폴더에서 하세요. 아래의 `홍길동`과 `발표 자료.pptx`를 실제 이름과 파일명으로 바꾸세요. 파일명에 공백이 있으면 따옴표를 유지합니다.

```bash
~/.local/bin/codex-local set-name 홍길동
~/.local/bin/codex-local cover '발표 자료.pptx'
```

같은 폴더에 `발표 자료_홍길동.pptx` 사본이 생깁니다. 이름을 삭제하려면 `~/.local/bin/codex-local forget-name`을 사용하세요. [뉴스·문서 명령 전체 보기](research_assistant/CODEX_LOCAL.md)

</details>

## 문제 해결

| 보이는 메시지나 증상 | 확인할 내용 |
| --- | --- |
| `start.sh: No such file or directory` | Ubuntu 터미널에서 `ls`를 입력해 `start.sh`가 보이는지 확인하세요. 없다면 압축을 푼 안쪽 폴더에서 다시 엽니다. |
| PowerShell에서 `bash`를 찾지 못함 | 파일 탐색기에서 `start.sh`가 있는 폴더를 열고 주소 표시줄에 `wsl`을 입력하세요. 여러 배포판을 쓴다면 `wsl -d Ubuntu-22.04`처럼 설치한 Ubuntu 이름을 지정합니다. |
| 다운로드가 끊겼거나 일부 시뮬레이터 설치가 실패함 | 인터넷 연결과 `df -h ~`의 여유 공간을 확인한 뒤 같은 폴더에서 `bash start.sh`를 다시 실행하세요. |
| 브라우저에 연결할 수 없음 | `bash start.sh --no-browser`로 오류를 확인하고 [대시보드](http://127.0.0.1:8765/)를 다시 여세요. |
| `Ollama 연결 대기` 또는 `모델 준비 중` | `--lite`로 시작했다면 전체 설치가 필요합니다. `bash start.sh` 실행이 끝난 후 페이지를 새로 고치세요. |
| `/model`에 GPT만 표시됨 | 기존 대화창에서 나와 `bash start.sh --cli`로 새 세션을 여세요. 일반 `codex`와 로컬 실행기의 설정은 분리됩니다. |
| `codex-local: command not found` | 전체 또는 CLI 설치 후 `~/.local/bin/codex-local`로 실행하세요. |

[실제 검증 결과와 참고한 로컬 AI 도구](research_assistant/VALIDATION.md)

## 종료와 업데이트

- **종료**하려면 설치 폴더의 Ubuntu 터미널에서 `bash start.sh --stop`을 실행합니다. 이 실행기가 시작한 서비스만 종료합니다. 기존 Ollama나 별도로 등록한 서비스는 유지됩니다.
- **ZIP으로 설치**했다면 종료 후 최신 ZIP을 새 폴더에 풀고 `bash start.sh`를 실행합니다. 이전 폴더의 브리핑을 보관하세요. Windows 예약을 등록했다면 [예약 경로도 갱신](AI-통신-브리핑/README.md)하세요.
- **Git으로 설치**했다면 변경한 파일을 먼저 저장하고 설치 폴더에서 다음 명령을 실행합니다.

```bash
bash start.sh --stop && git pull --ff-only && bash start.sh
```

<details>
<summary>저장 위치와 인터넷 사용 범위</summary>

- 모델 추론은 로컬 Ollama를 사용합니다. 설치 파일 다운로드와 뉴스·논문 수집에는 인터넷이 필요합니다. 전체 실행 시 오늘의 브리핑이 없으면 공개 사이트에서 수집을 시도합니다. 한 번만 수집하려면 `bash start.sh --brief`를 실행하세요.
- 대화는 WSL의 `~/.local/state/research-assistant/conversations.sqlite3`에 저장됩니다. 기존 브라우저에만 있던 대화는 이어서 사용하거나 새 대화를 시작할 때 옮깁니다. 같은 폴더에 프로젝트 기억, 추출한 문헌 본문, 실험 및 코드 기록도 남습니다. 브리핑은 설치 폴더의 `AI-통신-브리핑/daily/`에 저장됩니다.
- 실행 파일과 Python 환경은 `~/.local/share/signal-lab/`, 시뮬레이터는 `~/.local/share/research-assistant/`에 있습니다. 실행기가 시작한 서비스의 로그는 `~/.local/state/signal-lab/`에 남습니다.
- 프로젝트 구분은 사용자 인증이나 암호화를 제공하지 않습니다. 비밀번호와 API 키를 메모에 저장하지 마세요.

</details>

<details>
<summary>개발자용 테스트 실행</summary>

전체 설치 후 저장소 루트에서 실행합니다. 일부 테스트에는 Codex CLI의 Linux 샌드박스, JDK와 g++가 필요합니다.

```bash
export PATH="$HOME/.local/share/signal-lab/bin:$HOME/.local/bin:$PATH"
source "$HOME/.local/share/signal-lab/venv/bin/activate"
(cd deploy && python -B -m unittest)
(cd research_assistant && python -B -m unittest)
(cd AI-통신-브리핑 && python -B -m unittest)
```

실제 Ollama와 공개 뉴스 피드도 검사하려면 같은 가상 환경에서 아래 명령을 실행하세요. 임시 작업 폴더에 예제 코드를 만들고, 모델이 작성한 수정안을 별도 검증합니다.

```bash
python -B scripts/verify_local.py --news --live
```

</details>

[한국어 사용 안내](Signal%20Lab%20사용법.md) · [로컬 Codex 명령](research_assistant/CODEX_LOCAL.md) · [전체 실험 조건](research_assistant/examples/one/README.md)

## 로컬 자동화와 모델 확장

대시보드 왼쪽 아래 **모델 설정**을 엽니다. 자동 선택은 설치된 모델 중 일반 대화에 Qwen3.5 4B, 코드에 Qwen3.5 9B, 연구·분석에 Gemma 4 12B를 우선합니다. 키워드와 지원 기능으로 고르므로 잘못 분류되면 자동 선택을 끄고 직접 지정하세요. Bonsai 2 9B도 목록에서 선택할 수 있습니다. 터미널의 `/model`은 재시작 시 갱신됩니다.

추가 모델은 기본 설치와 별개입니다. 설치 폴더의 WSL에서 다음 명령을 실행하면 약 17.8GB 분량을 차례로 받고, 완료된 모델별로 한국어·도구·Python 수정 검사를 실행합니다. 디스크 여유를 위해 모델 용량 외에 최소 6GB를 남깁니다. 단일 모델만 받으려면 명령 끝에 `--only qwen3.5:9b`를 붙입니다.

```bash
~/.local/share/signal-lab/venv/bin/python -B research_assistant/model_queue.py --install
```

- 다운로드 상태와 검사 결과는 모델 설정에서 보거나 위 명령에서 `--install`을 빼고 확인합니다. 실패하면 같은 설치 명령을 다시 실행하세요. [Ollama 다운로드 API](https://docs.ollama.com/api/pull)를 사용합니다.
- **선택 모델 검사**는 짧은 과제 세 개와 생성 속도, GPU 적재 비율을 측정합니다. 실제 연구 코드 정확도나 GPU 사용률과는 다릅니다. 상태 파일은 `~/.local/state/signal-lab/models/`에 있습니다.
- **라우팅 실험 → 실험 후 보고서 5종 자동 생성·검증**을 선택하고 실행하세요. 결과는 `~/.local/state/research-assistant/실험ID/exports/`에 저장합니다. 같은 작업을 아래 명령으로 반복할 수 있습니다.

```bash
~/.local/share/signal-lab/venv/bin/python -B research_assistant/auto_report.py --nodes 10,12 --seeds 2 --copies 4 --project DTN
```

[Open WebUI의 자동화](https://docs.openwebui.com/features/automations/)와 [NVIDIA의 모델 라우팅 사례](https://github.com/NVIDIA-AI-Blueprints/llm-router)를 참고했습니다. 별도 자동화 서버 없이 기존 브리핑 예약, 로컬 모델 선택, 실험·검증·파일 생성을 사용합니다.
