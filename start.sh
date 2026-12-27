#!/usr/bin/env bash
# One command from a clone or an extracted ZIP. No systemd user session required.
set -euo pipefail
umask 077
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
prefix="$HOME/.local/share/signal-lab"
export PATH="$prefix/bin:$HOME/.local/bin:$PATH"
# Windows launchers skip the shell profile that normally initializes NVM.
if ! command -v codex >/dev/null; then
    nvm_codex=$(printf '%s\n' "$HOME"/.nvm/versions/node/*/bin/codex | sort -V | tail -1)
    if [[ -x $nvm_codex ]]; then export PATH="${nvm_codex%/*}:$PATH"; fi
fi
export OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1
unset PYTHONHOME PYTHONPATH
mode=full
browser=yes
usage() {
    cat <<'EOF'
bash start.sh                전체 설치 또는 재실행 후 대시보드 열기
bash start.sh --cli          로컬 Codex 터미널 실행 (현재 폴더)
bash start.sh --lite         Python 대시보드만 시작
bash start.sh --no-browser   브라우저를 자동으로 열지 않음
bash start.sh --brief        데일리 브리핑 한 번 수집
bash start.sh --stop         이 실행기로 시작한 서비스만 종료
EOF
}
fail() { printf '\nSignal Lab · %s\n' "$*" >&2; exit 1; }
for opt in "$@"; do
    case "$opt" in
        --cli|--lite|--brief|--stop)
            [[ $mode == full ]] || fail '실행 모드를 하나만 선택하세요.'
            mode=${opt#--} ;;
        --no-browser) browser=no ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done
sys=/usr/bin/python3
if [[ $mode == stop ]]; then
    [[ -x $sys ]] || fail 'Python 3를 찾을 수 없습니다.'
    exec "$sys" -B "$root/deploy/services.py" stop
fi
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || fail 'WSL2의 Ubuntu x86_64에서 실행하세요.'
[[ -r "$root/research_assistant/dashboard.py" && -f "$root/deploy/runtime.py" ]] ||
    fail '저장소 전체를 압축 해제한 뒤 start.sh를 실행하세요.'

printf 'Signal Lab · %s\n' "$mode"
packages=()
command -v curl >/dev/null || packages+=(curl)
[[ -s /etc/ssl/certs/ca-certificates.crt ]] || packages+=(ca-certificates)
command -v flock >/dev/null || packages+=(util-linux)
if [[ $mode != cli && ! -r /usr/share/zoneinfo/Asia/Seoul ]]; then packages+=(tzdata); fi
if [[ ! -x $sys ]]; then packages+=(python3); fi
if ! "$sys" -I -c 'import venv, ensurepip' 2>/dev/null; then
    packages+=(python3-venv)
fi
if [[ $mode == full || $mode == cli ]]; then
    command -v tar >/dev/null || packages+=(tar)
    command -v gzip >/dev/null || packages+=(gzip)
    command -v git >/dev/null || packages+=(git)
    if ! command -v zstd >/dev/null && ! (cd "$root/deploy" && "$sys" -B -c '
import runtime, shutil
from pathlib import Path
binary = shutil.which("ollama")
raise SystemExit(0 if binary and runtime.compatible(Path(binary), runtime.RELEASES["ollama"]) else 1)
' 2>/dev/null); then
        packages+=(zstd)
    fi
fi
if [[ $mode == full ]]; then
    command -v openssl >/dev/null || packages+=(openssl)
    command -v ip >/dev/null || packages+=(iproute2)
    command -v g++ >/dev/null || packages+=(g++)
    if ! command -v java >/dev/null || ! command -v javac >/dev/null; then
        packages+=(openjdk-17-jdk-headless)
    fi
fi
if ((${#packages[@]})); then
    printf '필요한 Ubuntu 패키지 설치 · %s\n' "${packages[*]}"
    command -v apt-get >/dev/null || fail 'Ubuntu 22.04 이상의 WSL2가 필요합니다.'
    admin=()
    if ((EUID != 0)); then
        command -v sudo >/dev/null || fail "관리자에게 다음 패키지 설치를 요청하세요 · ${packages[*]}"
        admin=(sudo)
    fi
    "${admin[@]}" apt-get update
    "${admin[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y "${packages[@]}"
fi
"$sys" -I -c 'import sys; sys.exit(sys.version_info < (3,10))' || fail 'Python 3.10 이상이 필요합니다.'
mkdir -p "$prefix" "$HOME/.local/bin"
exec 9>"$prefix/setup.lock"
flock -n 9 || fail '설치가 이미 진행 중입니다. 완료된 후 다시 실행하세요.'
trap 'printf "\n준비가 중단됐습니다. 위 메시지를 확인하고 같은 명령을 다시 실행하세요.\n" >&2' ERR
fingerprint=$("$sys" -I -c 'import hashlib, sys; print("py%d%d-" % sys.version_info[:2]+hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:12])' "$root/requirements.txt")
venv="$prefix/venvs/$fingerprint"
python="$venv/bin/python"
if [[ ! -x $python || ! -f $venv/.ready ]] || ! "$python" -I -c 'import bs4, lxml, fitz, docx, pptx, xlsxwriter' 2>/dev/null; then
    printf '연구 도구용 Python 환경 설치 중…\n'
    "$sys" -I -m venv "$venv"
    "$python" -I -m pip install --disable-pip-version-check -r "$root/requirements.txt"
    "$python" -I -m pip check
    "$python" -I -c 'import bs4, lxml, fitz, docx, pptx, xlsxwriter'
    touch "$venv/.ready"
fi
if [[ ! -e "$prefix/venv" || $(readlink "$prefix/venv" || true) == venvs/py* ]]; then
    ln -sfn "venvs/$fingerprint" "$prefix/venv"
fi
printf 'Python 환경 준비 완료\n'
if [[ $mode == brief ]]; then
    exec 9>&-
    exec "$python" -B "$root/AI-통신-브리핑/digest.py"
fi
if [[ $mode == full || $mode == cli ]]; then
    "$python" -B "$root/deploy/runtime.py" both
    "$python" -B "$root/deploy/services.py" ollama
    "$sys" -I "$root/research_assistant/local_catalog.py" --prepare-default
    # A ZIP extracted on Windows may lose executable bits or live on a noexec volume.
    install -d -m 700 "$prefix/cli"
    install -m 600 "$root/research_assistant/"{local_catalog,cli_tools,live_news,cover,hangul,office}.py "$prefix/cli/"
    install -m 700 "$root/research_assistant/codex-local" "$prefix/cli/"
    link="$HOME/.local/bin/codex-local"
    if [[ ! -e $link && ! -L $link ]]; then
        ln -s "$prefix/cli/codex-local" "$link"
    elif [[ -L $link && $(readlink "$link") == "$root/research_assistant/codex-local" ]]; then
        ln -sfn "$prefix/cli/codex-local" "$link"
    fi
fi
if [[ $mode == cli ]]; then
    exec 9>&-
    exec "$prefix/cli/codex-local"
fi
sim_ok=yes
if [[ $mode == full ]]; then
    "$python" -B "$root/deploy/simulators.py" || sim_ok=no
    daily="$root/AI-통신-브리핑/daily/$(TZ=Asia/Seoul date +%F).md"
    if [[ ! -s $daily && -w "$root/AI-통신-브리핑" ]]; then
        printf '오늘의 브리핑을 공개 사이트에서 수집 중…\n'
        timeout 25s "$python" -B "$root/AI-통신-브리핑/digest.py" ||
            printf '브리핑을 수집하지 못했습니다. 대시보드에서 다시 시도할 수 있습니다.\n' >&2
    fi
fi
"$python" -B "$root/deploy/services.py" dashboard
exec 9>&-
url=http://127.0.0.1:8765/
printf '\nSignal Lab 열기 · %s\n' "$url"
if [[ $browser == yes ]] && command -v powershell.exe >/dev/null; then
    powershell.exe -NoProfile -NonInteractive -Command "Start-Process '$url'" </dev/null ||
        printf '브라우저에서 위 주소를 여세요.\n'
fi
if [[ $mode == full ]]; then
    printf '로컬 코딩 · bash start.sh --cli\n'
else
    printf '대시보드만 시작했습니다. 전체 설치는 bash start.sh를 사용하세요.\n'
fi
if [[ $sim_ok != yes ]]; then
    printf '일부 시뮬레이터가 준비되지 않았습니다. 위 오류를 확인한 뒤 다시 실행하세요.\n' >&2
    exit 1
fi
