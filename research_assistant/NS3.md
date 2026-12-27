# ns-3 경로 전환 검증

WSL Ubuntu 22.04의 연구 비서 폴더에서 다음 명령을 실행합니다. 인터넷이나 로컬 모델이 필요하지 않습니다.

```bash
python3 -B ns3_runner.py
python3 -B ns3_runner.py | cmp - examples/ns3/result.json
```

두 번째 명령이 아무 메시지 없이 코드 0으로 종료되면 [측정 기록](examples/ns3/result.json)과 동일합니다. [C++ 예제](examples/ns3/failover.cc)를 이 PC에서 컴파일한 뒤 Codex 샌드박스로 두 번 실행해 기록이 같은지 확인했습니다. 입력 난수를 쓰지 않는 결정적 검사입니다.

## 무엇을 측정했나

노드 5개, 점대점 링크 5개가 있으며 각 링크 속도는 10 Mbps입니다. IPv4 전역 라우팅으로 최저 비용 경로를 선택합니다. 주 경로의 링크당 비용은 1이고 전파 지연은 2 ms입니다. 우회 경로의 0–2와 2–3 링크는 각각 비용 4와 지연 6 ms를 적용했습니다. 두 경로는 마지막 3–4 링크를 공유합니다.

1. 시뮬레이션 1.05초부터 0.1초 간격으로 256바이트 UDP 데이터그램을 30개 보냅니다.
2. 2초에 1–3 링크의 양쪽 IPv4 인터페이스를 내리고, 3초에 다시 올립니다. 각 시점에 Ipv4GlobalRoutingHelper로 경로를 즉시 다시 계산합니다.
3. 각 구간의 전송 경로를 다섯 장치의 PhyTxBegin 이벤트 수로 확인합니다. 수신 지연은 송신 시각부터 목적지 UDP 소켓 수신 시각까지 측정합니다. 실제 Windows나 Linux 네트워크에 UDP 포트를 열지 않습니다.

| 구간 | 경로 | 수신/송신 | 평균 지연 |
|---|---|---:|---:|
| 장애 전 | 0→1→3→4 | 10/10 | 6.6864 ms |
| 1–3 장애 | 0→2→3→4 | 10/10 | 14.6864 ms |
| 복구 후 | 0→1→3→4 | 10/10 | 6.6864 ms |

전체 패킷 전달률은 100%, 평균 지연은 9.353067 ms입니다. 링크 두 개에서 각각 4 ms가 추가돼 장애 구간 지연이 8 ms 늘어났습니다. 송신은 경로 변경 50 ms 뒤에 재개되므로 실제 라우팅 프로토콜의 수렴 시간이나 손실률을 추정할 수 없습니다. 경로별 전송 수와 수신 수가 예상과 다르면 성공 결과를 내지 않습니다. The ONE에서 집계한 메시지 단위 지연(초)과 이 결과의 패킷 단위 지연(ms)은 구분해 해석하세요.

## 실행 환경과 재컴파일

Ubuntu Jammy amd64의 ns-3 3.35 및 런타임 파일을 WSL 사용자 전용 `~/.local/share/research-assistant/ns3/`에 풀었습니다. 패키지 관리자의 설치 상태와 시스템 라이브러리는 변경하지 않았습니다. 이 폴더의 `packages/`에는 APT에 등록된 SHA-256과 대조한 libns3-3v5, libns3-dev, libgsl27, libgslcblas0, libopenmpi3, libopenmpi-dev, libhwloc15, libevent-pthreads-2.1-7 패키지가 있습니다. 실행용 라이브러리 경로는 이 시뮬레이터 프로세스에만 지정합니다. 추가 개발용 모듈 전체가 구성된 환경은 아닙니다.

`ns3_runner.py`는 소스와 실행 파일의 해시를 검사합니다. 대시보드에서 지정 코드를 입력하거나 다른 실행 파일을 선택할 수 없습니다. 다른 알고리즘을 개발할 때는 별도 작업 폴더에서 복사본으로 실험하세요. 이 예제의 컴파일 방법은 다음과 같습니다. 아래 명령은 별도의 임시 작업 디렉터리에만 새 실행 파일을 만듭니다.

```bash
set -eu
base="$HOME/.local/share/research-assistant/ns3"
lib="$base/root/usr/lib/x86_64-linux-gnu"
work="$(mktemp -d)"
cp examples/ns3/failover.cc "$work/"
(
    cd "$work"
    g++ -std=c++17 -O1 -I"$base/root/usr/include/ns3.35" -I"$lib/openmpi/include" \
        failover.cc -L"$lib" -Wl,-rpath-link,"$lib" -lns3.35-point-to-point \
        -lns3.35-internet -lns3.35-network -lns3.35-core -o failover
    sha256sum failover
)
```

컴파일러 버전이 다르면 바이너리 해시가 바뀔 수 있습니다. 예제 자체의 동작 검증에는 첫 번째 명령 블록을 사용하세요.
