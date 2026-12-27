# WSL에서 Codex와 로컬 모델 사용하기

현재 작업 폴더에서 `codex-local`을 실행하면 Codex CLI가 WSL의 Ollama로 요청을 보냅니다. 기본 모델은 `qwen3.5:4b`입니다. 먼저 해당 모델과 127.0.0.1 포트 11434의 로컬 서버가 준비되어 있어야 합니다. 실행기는 서버를 시작하거나 모델을 다운로드하지 않습니다.

## 처음 실행

WSL 터미널에서 수정할 프로젝트로 이동한 다음 실행합니다. 첫 실행에서 폴더 신뢰 여부를 물으면 해당 프로젝트와 설정을 확인하세요.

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
ollama list
codex-local --model qwen3.5:9b --read-only
```

위 두 번째 명령은 해당 모델이 이미 설치된 경우에만 동작합니다. 명령마다 모델을 지정할 수 있으며, 대화 길이 설정은 65,536 토큰입니다. 실제 수용량은 서버의 모델 설정과 사용 가능한 메모리에 달려 있습니다.

## 실행 범위

- 이 PC에서는 `~/.local/bin/codex-local`이 이 폴더의 실행기를 가리킵니다. 기존 `codex` 명령과 사용자 설정은 그대로 유지합니다.
- 실행기의 별도 홈은 `~/.local/state/research-assistant/codex-local`입니다. 기존 인증 환경변수, 사용자 설정, 플러그인과 공유 데몬을 사용하지 않습니다. 대화식 기록은 별도 홈에 남을 수 있습니다. 사용자 홈에 설치한 Python 패키지나 셸 별칭이 도구에서 보이지 않을 수 있습니다.
- 요청을 보내기 전에 설치 목록에서 모델 이름을 검사합니다. 클라우드 이름과 원격 모델 표시가 있는 항목을 거부합니다. 요청 주소는 `http://127.0.0.1:11434/v1`으로 고정하며, 연결이 끊겨도 유료 서비스로 바꾸지 않습니다. 별도 서버가 요청을 어떻게 처리할지는 그 서버의 설정에 달려 있습니다.
- 웹 검색과 기본 셸 네트워크 접근은 비활성화합니다. 일반 Codex 샌드박스에서 작업 경로 외부의 일부 파일을 읽을 수 있으므로 민감한 파일과 무관한 작은 프로젝트 폴더에서 실행하세요.
- Codex CLI 버전에 따라 모델 메타데이터가 없거나 내장 bubblewrap을 사용한다는 경고가 나타날 수 있습니다. 실제로 도구가 호출됐는지는 출력과 파일 변경을 확인하세요.

[Ollama의 Codex 연결 안내](https://docs.ollama.com/integrations/codex) 및 [Codex의 사용자 지정 모델 제공자 설정](https://learn.chatgpt.com/docs/config-file/config-advanced#custom-model-providers)을 참고할 수 있습니다.
