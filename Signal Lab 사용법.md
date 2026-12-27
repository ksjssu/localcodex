# Signal Lab 시작하기

[실행 환경](README.md)을 준비한 뒤 폴더의 **Signal Lab.cmd**를 두 번 클릭하면 WSL 서비스가 시작되고 [대시보드](http://127.0.0.1:8765/)가 열립니다. 이 PC에서 이미 실행 중이면 링크를 바로 열어도 됩니다. 휴대폰이나 다른 PC에 공개하지 않습니다.

## 먼저 해 볼 일

1. **연구 개요 → 실험 결과 해석**을 누르면 The ONE의 실제 보고서를 첨부한 뒤 로컬 Qwen에 질문합니다. 수치와 단위는 라우팅 실험 표와 대조하세요.
2. **라우팅 실험 → The ONE**에서 사본 수를 바꿔 같은 노드 수와 시드로 재실행하세요. 오른쪽 위에서 최근 실험을 다시 선택할 수 있습니다. **ns-3** 탭은 링크 장애 전후의 실제 패킷 경로를 보여줍니다.
3. **문서 도구**에서 현재 선택한 The ONE 또는 CSV 결과를 Word, Excel, PowerPoint, Markdown으로 저장합니다. 업로드한 Office 파일은 내부 구조와 필수 문구를 검사합니다. 화면 배치와 수식 재계산은 별도 확인이 필요합니다.
4. **문헌 검색**에 PDF나 UTF-8 TXT를 직접 추가하고, 검색 결과에서 AI 대화로 전환하세요. 프로젝트 안의 관련 본문과 쪽 번호를 이용합니다. 키워드 검색 방식이며 스캔 PDF는 OCR이 필요합니다.
5. **코드 검증**은 고정된 C++·Java 예제에 대해 샌드박스에서 원본 검사, 수정, 검토를 실행합니다. 예제 수정안 비교는 준비한 파일로 검사하고 AI 자동 수정은 실제 모델을 사용합니다. **하네스 실험**은 다른 과제에서 지침을 비교합니다. 통과를 보장하거나 모델 가중치와 기본 설정을 자동 변경하지 않습니다.
6. **데일리 브리핑**은 예약 등록 후 Windows 로그인 상태에서 매일 오전 8시에 공개 사이트를 읽고 이 폴더 아래에 보고서를 만듭니다. 기본 자동 수집에는 AI API를 쓰지 않습니다. 필요할 때 브리핑 요약이나 제목 번역을 실행할 수 있습니다. 커뮤니티 발언은 해당 인물의 원문을 확인하고 인용하세요.

### 내 폴더에서 코딩하기

WSL 터미널에서 수정하려는 프로젝트 폴더로 이동한 후 아래 명령을 쓰세요. 로컬 실행기는 별도 홈을 사용합니다. 일반 모드는 현재 프로젝트에 파일을 쓸 수 있습니다. 읽기만 하려면 --read-only를 붙이세요.

```bash
~/.local/bin/codex-local
~/.local/bin/codex-local --read-only
```

코드와 실험 결과를 먼저 백업하거나 별도 브랜치에서 검토하는 것이 좋습니다. 로컬 모델도 명령이나 코드를 잘못 작성할 수 있습니다. [로컬 코딩 명령 안내](research_assistant/CODEX_LOCAL.md)

## 데이터와 설정

- 검증 환경은 WSL Ubuntu 22.04, Ollama와 Qwen3.5 4B Q4_K_M입니다. Ollama는 127.0.0.1의 11434 포트, Signal Lab은 8765 포트를 사용합니다. 클라우드 모델과 유료 API 대체 호출은 비활성화했습니다. 인터넷 연결은 공개 뉴스 수집과 사용자가 여는 외부 링크에 필요합니다.
- 대화는 해당 브라우저의 로컬 저장소에 보관합니다. 새 대화를 시작하면 이전 대화가 지워집니다. 프로젝트 기억과 추출 문헌, 실험·코드 결과는 WSL의 `~/.local/state/research-assistant` 아래에 있습니다. 프로젝트 간 분리는 편의 기능입니다. 별도 사용자 인증이나 디스크 암호화를 제공하지 않으므로 공용 PC에서는 민감한 자료를 넣지 마세요.
- 일정은 Windows 작업 스케줄러의 `AI-Telecom-ResearchDigest`입니다. PC가 꺼지면 그동안 실행되지 않습니다. 작업은 놓친 시각 이후 실행 가능한 때에 시작하게 설정했습니다. [예약 변경 안내](AI-통신-브리핑/README.md)
- [The ONE](research_assistant/ONE.md)과 [ns-3](research_assistant/NS3.md)는 WSL의 `~/.local/share/research-assistant`에 있습니다. 대시보드는 이 폴더의 research_assistant와 AI-통신-브리핑 경로를 사용하므로 이동하면 서비스와 예약의 경로도 갱신해야 합니다.
- WSL에서 모델을 잠시 내려 GPU 메모리를 비우려면 `ollama stop qwen3.5:4b`를 실행합니다. 기본 유휴 해제 시간은 10분입니다.

### WSL 서비스 관리

```bash
systemctl --user status signal-lab research-ollama
systemctl --user stop signal-lab research-ollama
~/.local/bin/signal-lab
```

[CLI 기능 설명](research_assistant/README.md) · [실험 결과 평가 형식](research_assistant/METRICS.md) · [The ONE 기본 보고서](research_assistant/examples/one/RESULT.md)
