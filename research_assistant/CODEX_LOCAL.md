# WSL에서 Codex와 로컬 모델 사용하기

다운로드한 저장소의 최상위 폴더에서 아래 명령을 실행합니다. 필요한 Codex CLI와 Ollama를 준비하고 로컬 모델을 내려받은 뒤 터미널을 엽니다.

```bash
bash start.sh --cli
```

## 모델 선택

- 세션에 `/model`을 입력하고 **qwen3.5:4b**를 선택하세요. 추론 단계를 지원하면 바로 응답 또는 높은 추론 단계를 선택할 수 있습니다.
- 실행할 때마다 Ollama의 로컬 설치 목록과 모델별 도구 지원 여부를 확인합니다. 도구 호출을 지원하지 않는 모델과 클라우드 모델은 메뉴에서 제외합니다. 한 개만 설치했다면 그 한 개만 보입니다.
- `codex` 명령은 기존 OpenAI 설정을 따릅니다. 로컬 세션은 `codex-local` 또는 `bash start.sh --cli`로 열어야 합니다. 이전에 열린 세션은 종료하고 다시 시작하세요.
- 초기 모델은 Qwen3.5 4B입니다. 설치한 다른 로컬 모델로 시작하려면 아래의 `--model` 예시를 참고하세요. 새 모델을 설치하거나 삭제했을 때도 터미널을 다시 시작하면 목록이 갱신됩니다.

## 다른 프로젝트에서 코딩하기

Ollama가 실행 중이라면 WSL에서 수정할 프로젝트로 이동한 다음 실행합니다. 첫 실행에서 폴더 신뢰 여부를 물으면 해당 프로젝트와 설정을 확인하세요.

```bash
codex-local
```

`codex-local`이 명령으로 인식되지 않으면 `~/.local/bin/codex-local`을 사용하거나 `research_assistant` 폴더에서 `./codex-local`을 실행하세요.

### 한 번만 질문하기

```bash
codex-local exec --read-only '한 줄로 LOCAL_OK만 출력해.'
```

### 예제 코드 검토하기

`research_assistant`에서 다음 명령을 실행합니다.

```bash
cd examples/spray
codex-local exec --read-only 'Spray.java와 Check.java를 읽고 홀수 사본을 중계할 때 생기는 오류를 설명해.'
```

수정이 필요하면 소스의 복사본이나 별도 작업 브랜치에서 실행하세요. 기본 `workspace-write` 모드에서는 파일을 직접 바꿀 수 있습니다. `exec`는 대화식 승인이 필요한 명령을 거부합니다. 연구 비서의 `assistant.py code`는 검증용 복사본으로 작업하고 통과한 수정안을 별도 파일로 남깁니다.

### 다른 로컬 모델 선택

```bash
~/.local/share/signal-lab/bin/ollama list
codex-local --model qwen3.5:9b --read-only
```

기존 Ollama를 재사용하는 환경에서는 첫 명령 대신 `ollama list`를 쓰세요. 두 번째 명령은 해당 모델이 이미 설치된 경우에만 동작합니다. 명령마다 모델을 지정할 수 있으며, 대화 길이 설정은 모델의 최대 길이와 65,536 토큰 중 작은 값입니다. 실제 수용량은 서버의 모델 설정과 사용 가능한 메모리에 달려 있습니다.

## 실행 범위

- 기존 파일이 없으면 `~/.local/bin/codex-local`에 실행기를 연결합니다. 기존 `codex` 명령과 사용자 설정은 그대로 유지합니다.
- 실행기의 별도 홈은 `~/.local/state/research-assistant/codex-local`입니다. 기존 인증 환경변수, 사용자 설정, 플러그인과 공유 데몬을 사용하지 않습니다. 대화식 기록은 별도 홈에 남을 수 있습니다. 사용자 홈에 설치한 Python 패키지나 셸 별칭이 도구에서 보이지 않을 수 있습니다.
- 요청을 보내기 전에 설치 목록에서 모델 이름을 검사합니다. 클라우드 이름과 원격 모델 표시가 있는 항목을 거부합니다. 요청 주소는 `http://127.0.0.1:11434/v1`으로 고정하며, 연결이 끊겨도 유료 서비스로 바꾸지 않습니다. 별도 서버가 요청을 어떻게 처리할지는 그 서버의 설정에 달려 있습니다.
- 웹 검색과 기본 셸 네트워크 접근은 비활성화합니다. 일반 Codex 샌드박스에서 작업 경로 외부의 일부 파일을 읽을 수 있으므로 민감한 파일과 무관한 작은 프로젝트 폴더에서 실행하세요.
- Codex CLI 버전에 따라 모델 메타데이터가 없거나 내장 bubblewrap을 사용한다는 경고가 나타날 수 있습니다. 실제로 도구가 호출됐는지는 출력과 파일 변경을 확인하세요.

[Ollama의 Codex 연결 안내](https://docs.ollama.com/integrations/codex) 및 [Codex의 사용자 지정 모델 제공자 설정](https://learn.chatgpt.com/docs/config-file/config-advanced#custom-model-providers)을 참고할 수 있습니다.
