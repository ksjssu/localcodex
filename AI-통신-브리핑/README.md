# AI·통신 연구 브리핑

매일 만든 Markdown 파일은 이 폴더의 `daily/`에 저장됩니다. 개인별 수집 결과는 Git에서 제외합니다.

## 동작 방식

- [전자신문](https://www.etnews.com/rss/)의 AI 및 통신 피드에서 제목을 걸러내고, 짧은 기사 첫 문장이 있으면 함께 표시합니다.
- [Hugging Face](https://huggingface.co/papers) 일일 목록에서 최근 공개된 AI 논문을 추천 수로 정렬합니다. 새 버전이나 정식 게재 여부는 논문 페이지에서 확인하세요.
- [arXiv cs.NI](https://arxiv.org/list/cs.NI/recent) 첫 페이지에서 라우팅, DTN, 핸드오버, 위성통신, 무선망, 시뮬레이션, AI 관련 논문을 찾습니다. 제목과 일치하는 주제 수, 연구 관심사, 주제별 출현 빈도를 반영합니다. 편수는 인용 수와 별개입니다.
- [Show HN](https://news.ycombinator.com/show)에서 반응이 좋은 AI 도구를 추리고 [Product Hunt](https://www.producthunt.com/)에서 신규 소개 한 건을 함께 싣습니다. 소개일과 출시일은 다를 수 있습니다.
- [특이점이 온다 추천글](https://gall.dcinside.com/mgallery/board/lists/?id=thesingularity&exception_mode=recommend)에서 주요 인물 발언 후보를 최대 3건 찾습니다. 커뮤니티 제목은 본인 발언의 증거가 아닙니다. 원본 게시물, 영상이나 인터뷰와 날짜·맥락을 대조한 후 인용하세요.

한국 시간 기준으로 뉴스·발언은 오늘 포함 3일, 논문·서비스는 7일을 봅니다. 분야당 최대 3건을 싣고 직전 7일에 실린 같은 제목 또는 URL을 제외합니다. 웹페이지 형태가 달라지거나 접근이 제한되면 일부 결과가 누락될 수 있습니다.

## 이 PC에서 실행

저장소 루트에서 `bash start.sh --brief`를 실행하면 Python 환경을 준비하고 브리핑을 수집합니다. 수동 실행은 가상 환경을 활성화하고 이 폴더에서 아래 명령을 사용하세요. 기존 Python 3.10, Beautiful Soup, lxml을 사용합니다. 공용 피드와 게시물을 읽으려면 인터넷이 필요합니다. 생성물은 `daily/YYYY-MM-DD.md`에 저장됩니다. 같은 날 성공적으로 재실행하면 자동 목록이 갱신되므로 개인 메모는 별도 파일에 두세요.

```bash
python3 -B digest.py
python3 -B -m unittest -v
```

이 PC의 로컬 Ollama와 `qwen3.5:4b`를 사용해 `python3 -B digest.py --translate`로 논문·서비스 제목을 한국어로 번역할 수 있습니다. 이 옵션은 공개 제목만 127.0.0.1에 보냅니다. 번역 결과는 원문과 대조하세요. 번역이 실패하면 영문을 유지합니다. 기본 실행과 예약에는 AI 호출이 없습니다.

## Windows 예약 관리

Windows 기본 WSL 배포판에서 먼저 `bash start.sh`를 실행합니다. Windows 명령 프롬프트에서 이 폴더로 이동한 뒤 아래 명령으로 예약을 관리합니다. `preview`는 작업 정의만 확인합니다. `install`은 현재 Windows 계정의 작업 스케줄러에 매일 실행할 작업 한 건을 등록합니다. 시각은 Windows 현지 시간이며 이 PC는 한국 시간입니다. 아래 08시는 예시입니다.

```bat
schedule.cmd preview 08:00
schedule.cmd install 08:00
schedule.cmd remove
```

작업 이름은 `AI-Telecom-ResearchDigest`입니다. 등록 후 이 폴더를 옮기거나 실행 시각을 바꾸려면 기존 예약을 해제한 다음 다시 등록하세요. Windows 로그인 및 인터넷 연결이 필요합니다. 전원이 꺼진 동안에는 실행할 수 없고, 놓친 작업은 이후 실행 가능한 때에 시작하도록 설정했습니다. 보고서는 PC에만 저장됩니다.

## 수집 실패와 재시도

[로컬 연구 비서](../research_assistant/README.md)와 같은 수집기를 씁니다. 시간 초과나 일부 서버 오류가 난 요청만 한 번 더 보냅니다. 날짜, 중복, HTTPS, 커뮤니티 출처 표시를 저장 전에 검사합니다. 유효한 새 항목이 전혀 없거나 검사가 실패하면 기존 파일을 유지합니다. 일부 출처가 실패한 날에 이미 보고서가 있으면 덮어쓰지 않습니다.
