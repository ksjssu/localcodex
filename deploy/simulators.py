"""Prepare the pinned simulator examples in the WSL user's home, without system package changes."""

import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

APP = Path(__file__).resolve().parents[1] / "research_assistant"
DATA = Path(".local/share/research-assistant")
ONE_URL = "https://codeload.github.com/akeranen/the-one/tar.gz/c973bfb892ee3d624549a0142018f4d1dedf17d7"
ONE_SHA = "4d7704f0d9113c828f0618520dbc12aaee131a143756617da27ac5d9477a3f33"
# Ubuntu 22.04 amd64 package pool, SHA-256 from signed Jammy APT metadata.
UBUNTU = "https://archive.ubuntu.com/ubuntu/pool/"
PACKAGES = {
    "universe/n/ns3/libns3-dev_3.35+dfsg-1ubuntu1_amd64.deb":
        "dd89264004fe28f16acb2442dd33b173fc73064d60e01b32052e2e60b8b33edc",
    "universe/n/ns3/libns3-3v5_3.35+dfsg-1ubuntu1_amd64.deb":
        "83516d19b0293b79da9b06a479945f9369ad4f4b2b458db2a1af98023bb93fb3",
    "universe/h/hwloc/libhwloc15_2.7.0-2ubuntu1_amd64.deb":
        "6749a98e4a12f6f380ee334113cbdc3384a1d8d8af6add254f6557c9a9f9bc28",
    "universe/o/openmpi/libopenmpi3_4.1.2-2ubuntu1_amd64.deb":
        "25fc67e365e70abd06146962e97fbb0aead26403f36ba59b41f63954c768d352",
    "main/libe/libevent/libevent-core-2.1-7_2.1.12-stable-1ubuntu0.3_amd64.deb":
        "41385ae4cfd7d68b9f67d4cf8065afe6bdbf935f0571e783551e52459bfdebed",
    "main/libe/libevent/libevent-pthreads-2.1-7_2.1.12-stable-1ubuntu0.3_amd64.deb":
        "9ad8713516cf2d06e4f49369d91d58d2479c2fe4fcc79b98b31fd2fe2f23dfda",
}


def run(*args, home=None):
    env = {**os.environ, "HOME": str(home)} if home else None
    result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=200, check=False)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or str(args[0])).strip()[-500:])


def download(url, expected, archive):
    run("curl", "-q", "--proto", "=https", "--proto-redir", "=https", "-fsSL",
        "--connect-timeout", "12", "--max-time", "85", "--retry", "1", "-o", archive, url)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError(f"다운로드한 파일의 SHA-256이 일치하지 않습니다 · {url}")


def install_one(home, dest):
    archive = home / "one.tar.gz"
    download(ONE_URL, ONE_SHA, archive)
    source = dest / "source"
    source.mkdir()
    run("tar", "-xzf", archive, "--strip-components=1", "--no-same-owner", "-C", source)
    run(sys.executable, "-B", APP / "one_runner.py", "--prepare", home=home)


def install_ns3(home, dest):
    if platform.machine() != "x86_64":
        raise RuntimeError("이 ns-3 예제는 x86_64용입니다.")
    for name, digest in PACKAGES.items():
        archive = home / Path(name).name
        download(UBUNTU + name, digest, archive)
        run("dpkg-deb", "-x", archive, dest / "root")


def check(name, home, output, fresh):
    if name == "the-one":
        run(sys.executable, "-B", APP / "one_runner.py", output, "--nodes", "10", "--seeds", "1", home=home)
    else:
        args = ["--prepare"] if fresh else []
        run(sys.executable, "-B", APP / "ns3_runner.py", *args, home=home)


def prepare(name, install):
    home = Path.home().resolve()
    base = home / DATA
    base.mkdir(parents=True, mode=0o700, exist_ok=True)
    destination = base / name
    if destination.is_symlink():
        raise ValueError(f"설치 경로가 심볼릭 링크입니다 · {destination}")
    with TemporaryDirectory(prefix="sim-setup-", dir=base) as scratch:
        stage = Path(scratch)
        if destination.exists():
            # Do not overwrite partial installations or a user's customized simulator.
            check(name, home, stage / "trial", False)
            return "기존 설치 확인"
        target = stage / DATA / name
        target.mkdir(parents=True)
        install(stage, target)
        check(name, stage, stage / "trial", True)
        target.rename(destination)
    return "설치 및 실행 확인"


def main():
    failed = False
    for label, name, install in (("The ONE", "the-one", install_one), ("ns-3", "ns3", install_ns3)):
        print(f"[{label}] 준비 중…", flush=True)
        try:
            print(f"[{label}] {prepare(name, install)}", flush=True)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            print(f"[{label}] 준비 실패 · {exc}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
