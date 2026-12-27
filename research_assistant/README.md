# Signal Lab 로컬 연구 비서

환경 설정 후 저장소 루트의 **Signal Lab.cmd** 또는 [대시보드](http://127.0.0.1:8765/)에서 시작합니다. [빠른 사용법](../Signal%20Lab%20사용법.md) · [대시보드 미리보기](preview.png) · [로컬 Codex](CODEX_LOCAL.md) · [The ONE](ONE.md) · [ns-3](NS3.md)

## 로컬 연구 비서에서 작업 검증하기

WSL의 `research_assistant` 폴더에서 아래 명령을 실행합니다. 코드 검증에는 현재 PC의 Codex CLI 샌드박스, Python 3.10 이상, Linux의 prlimit, 각 언어의 컴파일러가 필요합니다. 코드 검증을 위해 클라우드 모델을 호출하지 않습니다.

## 1. 모델 없이 수정 루프 확인하기

```bash
python3 -B assistant.py code examples/route/task.json --candidate examples/route/fixed.cpp
python3 -B assistant.py code examples/spray/task.json --candidate examples/spray/fixed.java
```

먼저 원본을 컴파일하고 테스트합니다. 실패하면 지정한 후보를 새 작업 폴더에서 같은 검사에 넣습니다. 두 예제는 0회차 실패, 1회차 통과가 정상입니다.

| 예제 | 원본 오류 | 통과 조건 |
|---|---|---|
| [C++ 다음 홉](examples/route/task.json) | 끊긴 경로를 선택함 | 최소 비용, 링크 장애, 전체 단절, 빈 경로, 두 가지 동률 순서 등 6건 |
| [Java 사본 분배](examples/spray/task.json) | 사본 5개를 전송하면 송신자 2개, 수신자 3개로 나뉨 | 송신자 3개와 수신자 2개를 포함해 짝수, 사본 하나, 전송 취소 등 4건 |

두 예제는 독립 알고리즘 검사입니다. 실제 시뮬레이션은 대시보드의 라우팅 실험 또는 one_runner.py와 ns3_runner.py를 사용합니다. Java 예제는 [The ONE의 사본 분배 구현](https://github.com/akeranen/the-one/blob/master/src/routing/SprayAndWaitRouter.java)을 참고할 수 있습니다.

## 2. 로컬 모델이 수정안을 만들게 하기

WSL의 127.0.0.1 포트 11434에서 Ollama가 실행 중이고 지정한 모델이 설치돼 있을 때 사용합니다. 모델이 없으면 중단합니다. 자동 다운로드와 유료 모델 전환은 없습니다.

```bash
python3 -B assistant.py code examples/spray/task.json --ollama qwen3.5:4b --attempts 3 --timeout 60
```

1. **하네스**가 신뢰하는 작업 정의에서 목표, 입력 파일, 수정 대상 한 개, 검증 명령을 읽습니다.
2. 원본을 먼저 검사합니다. 통과하면 모델을 호출하지 않습니다.
3. 실패하면 **루프**가 목표, 현재 소스, 허용한 참고 파일, 실패한 명령과 마지막 출력 최대 4,000바이트를 로컬 모델로 보냅니다. 로그에 입력 파일의 일부가 포함될 수 있습니다.
4. 모델에게서 수정한 파일 전문만 받습니다. 검증 명령과 테스트 파일은 고정합니다. 다음 회차는 빈 빌드 폴더에서 시작합니다.
5. 모든 명령이 성공하면 검토용 차이를 남깁니다. 원본 파일은 그대로 둡니다. 테스트가 놓친 논리 오류나 하드코딩이 있는지 차이를 살펴보세요.

### 작업 정의와 권한

[task.json 예제](examples/route/task.json)를 복사해서 다른 소규모 코드 검증에도 사용할 수 있습니다.

| 키 | 의미 |
|---|---|
| `goal` | 모델에 알려줄 동작 요구사항과 예외 조건 |
| `target` | 바꿀 수 있는 UTF-8 소스 한 개 |
| `inputs` | 검사에 필요한 테스트, 헤더 등 읽기 전용 파일 목록 |
| `context` | 입력 중 모델에도 보여줄 파일 이름 목록. 생략하면 빈 목록 |
| `checks` | 순서대로 실행할 명령과 인자의 배열. 각 명령이 종료 코드 0을 반환해야 통과 |

경로는 작업 정의 파일 기준 상대 경로입니다. 파일당 48,000바이트, 전체 소스와 입력 10만 자 이내입니다. 숨김 경로, 상위 경로, 심볼릭 링크와 build 입력은 허용하지 않습니다. 직접 검토한 작업 정의만 사용하세요. [Codex 권한 프로필](https://learn.chatgpt.com/docs/permissions)을 임시로 생성해 검사 프로세스에 최소 런타임, 소스 사본 읽기와 build 폴더 쓰기를 허용합니다. 명령은 셸 문자열로 합치지 않습니다. 기존 Codex 설정은 수정하지 않습니다.

### 중단과 재개

기본 한도는 원본 검사 후 최대 3회 수정, 회차별 검사 60초입니다. 수정 한도는 1~10회, 검사 시간은 1~600초로 지정할 수 있습니다. Ollama 요청의 소켓 대기 시간은 별도 120초입니다.

- `passed`는 모든 검사 통과, `needs_fix`는 검증할 다음 후보가 없음을 뜻합니다.
- `limit`은 수정 횟수 소진, `repeated`는 동일 소스 재제출, `error`는 시간 초과·모델 연결 실패 등의 오류입니다.
- 실행할 때 출력하는 `~/.local/state/research-assistant/run-…` 폴더에 `result.json`, 회차별 `attempt-N.txt`, 통과한 변경이 있을 때 `change.diff`가 남습니다. 코드와 로그가 포함되므로 외부 공유에 주의하세요.
- `--resume 이전실행폴더`를 붙이면 목표, 원본, 입력, 명령이 같은지 검사하고 마지막으로 검증을 마친 소스를 새 실행에서 다시 평가합니다. 새 실행에 지정한 횟수 한도가 적용됩니다.

## 3. 문서 및 브리핑 검증

```bash
python3 -B assistant.py office '실험결과.xlsx' --require 전달률 --require 지연시간
python3 -B assistant.py office '발표.pptx' --require 위성통신
python3 -B assistant.py office '연구보고서.docx' --require 실험방법
python3 -B assistant.py brief
```

Office 검사는 주요 내부 XML, 슬라이드와 시트 연결, 본문·슬라이드·셀의 필수 문구를 확인합니다. 화면 배치, 차트 내용, 수식의 계산값과 연구 결과의 타당성은 별도 확인이 필요합니다. 검사 실패 시 문서를 자동 변경하지 않습니다.

[브리핑 수집기](../AI-통신-브리핑/README.md)는 공개 출처에 접속합니다. 일시적인 요청 실패만 한 번 재시도하고 여섯 분야, 최신성, 중복, HTTPS 링크, 발언 확인 표시를 검사합니다. 새 항목이 없거나 검증에 실패하면 기존 파일을 유지합니다. `--output 폴더`로 저장 위치를 분리하거나 `--translate`로 로컬 제목 번역을 켤 수 있습니다. 이 명령은 예약을 변경하지 않습니다.

## 4. 테스트 실행

```bash
python3 -B -m unittest -v
(cd ../AI-통신-브리핑 && python3 -B -m unittest -v)
```

코드 검사에는 실제 Java와 C++ 컴파일러를 사용합니다. 모델 응답은 테스트 대역으로 공급합니다. Office 테스트용 파일은 기존 python-docx, python-pptx, XlsxWriter로 만듭니다.

## 5. 장기 기억과 역할별 코드 검토

같은 프로젝트의 설정과 주의사항을 다음 작업에 넘기려면 프로젝트 이름을 정합니다. 아래 명령에서 DTN은 프로젝트 이름 예시입니다.

```bash
python3 -B assistant.py memory DTN --add '중계 전송이 취소되면 송신자의 사본 수를 유지한다.'
python3 -B assistant.py memory DTN --search 사본
python3 -B assistant.py code examples/spray/task.json --ollama qwen3.5:4b --multi-agent --project DTN
python3 -B assistant.py memory DTN
```

한 모델에 서로 독립된 요청을 순서대로 보냅니다. 원본 검사가 실패하면 계획 역할이 실패 원인과 확인할 예외를 정리하고, 구현 역할이 수정안을 작성합니다. 검증 명령이 먼저 통과한 수정안만 검토 역할에 전달합니다. 검토 역할에는 계획이나 프로젝트 메모를 보내지 않습니다. 반려 사유는 다음 회차의 피드백이 됩니다. 검사와 검토를 모두 통과한 수정안만 차이 파일로 남깁니다. 한 모델의 판단이 여러 역할에서 비슷할 수 있으므로 실제 테스트가 중요합니다.

프로젝트를 지정한 코드 작업은 해당 프로젝트의 최근 기록 5건을 계획·구현에 참조합니다. 수동 메모는 한 줄 1,500자까지입니다. 자동 기록에는 검증 결과와 실행 폴더 이름 같은 요약만 넣습니다. 원본 코드와 로그는 실행 폴더에 별도로 남습니다. 프로젝트를 생략하면 기억을 읽거나 저장하지 않습니다.

기억은 WSL의 `~/.local/state/research-assistant/memory.sqlite3`에 사용자 전용 권한으로 저장합니다. 암호화 기능은 없으므로 비밀번호와 API 키는 입력하지 마세요. `python3 -B assistant.py memory DTN --forget 7`은 해당 프로젝트의 기록 7번을 삭제하는 예입니다. 실행 기록과 이미 만든 보고서는 유지됩니다.

## 6. 연구 결과 자동 평가

```bash
python3 -B assistant.py evaluate examples/one/runs.csv --baseline EpidemicRouter --project DTN
python3 -B assistant.py evaluate examples/metrics/synthetic.csv --baseline Epidemic --output comparison.md
```

[The ONE 실측 예제와 재현 조건](examples/one/README.md), [집계 결과](examples/one/RESULT.md), [CSV와 보고서 형식](METRICS.md)을 참고하세요. 시나리오와 시드별로 전달률, 지연, 오버헤드의 변화량과 표준편차를 계산하고 지표 간 상충을 표시합니다. `--output` 경로에 파일이 있으면 덮어쓰지 않습니다. 모델이 없어도 실행됩니다.

## 7. 하네스 개선 실험

```bash
python3 -B assistant.py experiment --learn examples/spray/task.json \
  --holdout examples/route/task.json --ollama qwen3.5:4b --attempts 2 --project DTN
```

1. 개선용 과제의 실패한 검사 기록 최대 3건과 목표를 로컬 모델에 보내 짧은 수정 지침을 작성합니다. 원본이 이미 통과하면 실험을 중단합니다.
2. 별도 평가용 과제마다 같은 모델, 난수 설정, 원본, 테스트와 수정 한도로 기존 방식과 새 지침을 적용한 방식을 비교합니다. 평가용 과제는 `--holdout`을 여러 번 지정할 수 있습니다. 동일한 원본의 중복 사용은 거부합니다. 내용이 유사한 과제까지 자동 판별하지는 않으므로 독립적인 과제를 선택하세요.
3. 실행 폴더의 `comparison.json`에 각 조건의 통과 여부, 수정 횟수, 실행 시간과 결과 변화가 남습니다. 이전에 실패한 과제를 하나 이상 통과하고 기존 통과 과제의 퇴보가 없어야 검토 후보로 표시합니다. 모델이나 도구 오류가 나면 비교를 중단합니다.
4. 실험은 기본 설정과 모델 가중치를 바꾸지 않습니다. 제안된 `guide.txt`를 읽어 보고 사용할 때만 다음 코드 명령에 `--guide 지침파일경로`를 붙입니다. 지침은 모델에 참고 문장으로 전달되며 테스트나 실행 권한을 변경할 수 없습니다.

이 실험에서는 프로젝트 기록을 모델 입력에서 제외합니다. 프로젝트를 지정하면 마지막 비교 요약만 저장합니다. 예제 두 개는 동작 확인용입니다. 일반화 효과를 보려면 새로운 과제를 여럿 준비하고 반복해서 평가하세요.
