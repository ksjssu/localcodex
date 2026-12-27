# 로컬 연구 비서 검증 기록

2026년 12월 27일에 WSL2 Ubuntu 22.04, Python 3.10, OpenJDK 17, RTX 3080 Ti, Ollama의 Qwen3.5 4B를 사용해 확인했습니다. 확인용 자료는 임시 작업 폴더에 만들었습니다. 설치 환경과 모델이 다르면 결과도 달라질 수 있습니다.

## 실제 작업 결과

| 확인한 동작 | 확인 방법과 관찰 결과 |
|---|---|
| 코딩 도구 | 로컬 Codex가 예제 Python 파일을 고친 후 샌드박스에서 별도로 검사했습니다. C++ 다음 홉과 Java 사본 분배 과제도 계획·구현·검토를 거쳐 통과했습니다. |
| 하네스 개선 | 고정된 개선용 과제와 다른 평가용 과제에서 기존 지침과 새 지침을 비교했습니다. 두 조건 모두 통과해 성능 개선을 확인하지 못했고 기본 지침을 유지했습니다. |
| 시뮬레이션 | The ONE의 기본 보고서 6개와 집계표를 재현했습니다. ns-3는 30/30 패킷 전달, 평균 지연 6.6864 → 14.6864 → 6.6864ms로 검증 파일과 일치했습니다. |
| 일괄 실험 | 노드 10개·12개, 이동 시드 2개, 프로토콜 2개로 보고서 8개를 생성했습니다. 조건별 그래프를 전환하고 ZIP에서 다시 집계한 표와 내려받은 표를 대조했습니다. |
| 문서 | DOCX·PPTX·XLSX의 내부 구조와 두 조건의 이름을 확인했습니다. 로컬 모델이 호출한 PPTX 도구로 사본을 만들고 표지 이외의 구성 요소도 비교했습니다. 한컴과 MS Office 원본 프로그램에서 화면 배치를 검증하지는 않았습니다. |
| 뉴스 | AI·통신 공개 피드에서 원문 URL과 시각을 확인했습니다. 실제 기사 내용의 정확성은 원문을 대조해야 합니다. |
| 이미지와 기록 | 테스트용 그림에서 로컬 모델이 색과 모양을 식별했습니다. 원본 이미지를 보관하지 않고 대화 저장·검색·고정·Markdown 내보내기와 프로젝트 분리를 점검했습니다. |
| 연결·회수 | 독립 브라우저 두 개에서 PC 화면의 QR을 판독하고, 임시 인증서 지문을 대조한 뒤 승인했습니다. PC에서 전한 실험 이름을 모바일 대화에서 다시 질문하고, 그 응답을 PC에서 확인했습니다. 연결을 끊었을 때 모바일 화면에서 자료가 사라졌습니다. |

기본 검증에서 설치기 18개, 연구 비서 137개, 브리핑 13개 테스트가 통과했습니다. Windows 전달기 테스트도 로컬 주소에서 실행했습니다. 만료된 코드와 재사용한 티켓, 잘못된 인증·출처, 프로젝트 변경, 휴대폰에서의 PC 관리 요청을 거부하는지 확인했습니다. 휴대폰 카메라와 실제 Wi-Fi, USB 케이블, Tailscale 망은 시험하지 않았습니다. 네트워크 정책과 인증서 확인 방법은 [휴대폰 안내](PHONE_NETWORK.md)를 참고하세요.

## 내 PC에서 다시 확인하기

전체 설치를 마친 뒤 저장소 루트에서 아래 명령을 실행합니다. 기본 검사는 모델을 호출하거나 인터넷에 접속할 필요가 없습니다.

```bash
~/.local/share/signal-lab/venv/bin/python -B scripts/verify_local.py
```

실제 Qwen 코드 수정과 Office 작업을 포함하려면 `--live`, 언론사 RSS 조회를 포함하려면 `--news`를 붙입니다. 모델이 테스트를 통과하지 못하면 해당 단계를 실패로 보고합니다. 검증에는 임시 폴더와 생성한 예제를 사용합니다.

```bash
~/.local/share/signal-lab/venv/bin/python -B scripts/verify_local.py --live --news
```

[전체 테스트 명령](../README.md)과 [Windows 로컬 전달기 검사](PHONE_NETWORK.md)도 사용할 수 있습니다.

## 참고한 로컬 활용 사례

- [Open WebUI의 대화 내보내기](https://docs.openwebui.com/features/chat/chat-export-format/)와 [문헌 관리](https://docs.openwebui.com/features/knowledge/)에서 기록을 다시 쓰는 흐름을 참고했습니다. Signal Lab은 로컬 SQLite와 Markdown을 사용합니다.
- [LM Studio의 문서 대화](https://lmstudio.ai/docs/app/basics/rag)를 참고해 질문에 관련된 발췌문과 출처를 확인할 수 있게 했습니다. 현재 검색은 키워드 중심입니다.
- [Aider의 자동 검사](https://aider.chat/docs/usage/lint-test.html)를 참고해 실제로 수정된 파일을 다시 검사하는 절차를 실행 검증에 포함했습니다.
- [LocalLLaMA의 휴대폰 접속 사례](https://www.reddit.com/r/LocalLLaMA/comments/1ikbyc9)와 [WSL 네트워크 안내](https://learn.microsoft.com/en-us/windows/wsl/networking)를 참고해 사설 주소, Tailscale, USB를 구분했습니다. [OWASP 세션 관리 지침](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)을 바탕으로 HTTPS, 세션 쿠키, 만료와 명시적 종료를 적용했습니다.
