"""Reuse supported runtimes or install pinned Linux packages in Signal Lab's private prefix."""
import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory


@dataclass(frozen=True)
class Release:
    name: str
    version: str
    minimum: tuple[int, int, int]
    url: str
    size: int
    sha256: str


# GitHub release asset digests, pinned with the tested versions instead of following "latest".
RELEASES = {
    "codex": Release(
        "codex", "0.179.0", (0, 179, 0),
        "https://github.com/openai/codex/releases/download/rust-v0.179.0/"
        "codex-package-x86_64-unknown-linux-musl.tar.gz",
        197932681, "415bdd1152999b6d54c36986fb8f0b6fcf0ed6dfd1fdeab6f3137273cf1eb3cf",
    ),
    "ollama": Release(
        "ollama", "0.40.26", (0, 30, 0),
        "https://github.com/ollama/ollama/releases/download/v0.40.26/ollama-linux-amd64.tar.zst",
        1757318934, "af4d3fd9162092b20626fcf1c28903d45fffe4b32a58a10343121467122a802d",
    ),
}


def compatible(binary: Path, release: Release) -> bool:
    """Probe without using the user's Codex configuration or a remote Ollama server."""
    if not binary.is_file() or not os.access(binary, os.X_OK):
        return False
    with TemporaryDirectory() as scratch:
        env = {**os.environ, "HOME": scratch, "CODEX_HOME": scratch, "OLLAMA_HOST": "127.0.0.1:1"}

        def check(*args):
            return subprocess.run([binary, *args], env=env, cwd=scratch, check=False, timeout=15,
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")

        try:
            result = check("--version")
            version = re.search(r"\b(?:codex-cli|(?:client |ollama )?version is) v?(\d+)\.(\d+)\.(\d+)",
                                result.stdout + result.stderr)
            if result.returncode or not version or tuple(map(int, version.groups())) < release.minimum:
                return False
            if release.name == "codex":
                # Older CLIs silently ignore unknown settings. A recognized path rejects an integer.
                result = check("-c", "model_catalog_json=5", "features", "list")
                return result.returncode != 0 and "model_catalog_json" in result.stderr
            return True
        except (OSError, subprocess.TimeoutExpired):
            return False


def _verify(path: Path, release: Release) -> bool:
    if path.stat().st_size != release.size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest() == release.sha256


def download(release: Release, partial: Path) -> None:
    if partial.is_symlink() or (partial.exists() and not partial.is_file()):
        raise RuntimeError(f"다운로드 임시 경로를 확인하세요 · {partial}")
    for retry in range(2):
        size = partial.stat().st_size if partial.exists() else 0
        if size < release.size:
            print(f"{release.name} {release.version} 다운로드 · {size // 1_000_000}/{release.size // 1_000_000} MB", flush=True)
            proc = subprocess.run([
                "curl", "-q", "--fail", "--location", "--proto", "=https", "--proto-redir", "=https",
                "--connect-timeout", "20", "--speed-limit", "1024", "--speed-time", "90", "--retry", "4",
                "--progress-bar" if sys.stderr.isatty() else "-sS", "--continue-at", "-",
                "--output", str(partial), release.url,
            ], check=False)
            if proc.returncode:
                if size and not retry and proc.returncode in (33, 36):
                    partial.unlink(missing_ok=True)
                    continue
                raise RuntimeError(f"{release.name} 다운로드 실패. 연결을 확인하고 같은 명령을 다시 실행하세요.")
        if _verify(partial, release):
            return
        partial.unlink(missing_ok=True)
        if not size or retry:
            raise RuntimeError(f"{release.name} 다운로드 파일의 크기 또는 SHA-256이 일치하지 않습니다.")


def ensure(release: Release) -> Path:
    prefix = Path.home() / ".local/share/signal-lab"
    link = prefix / "bin" / release.name
    if compatible(link, release):
        return link
    found = shutil.which(release.name)
    if found and compatible(Path(found).absolute(), release):
        return Path(found).absolute()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("자동 런타임 설치는 x86_64 Linux 환경을 지원합니다.")
    if link.exists() or link.is_symlink():
        raise RuntimeError(f"기존 파일을 덮어쓸 수 없습니다. 경로를 확인하세요 · {link}")
    destination = prefix / f"{release.name}-{release.version}"
    binary = destination / "bin" / release.name
    if destination.is_symlink() or (destination.exists() and not compatible(binary, release)):
        raise RuntimeError(f"기존 설치 폴더를 확인하세요 · {destination}")
    if not destination.exists():
        prefix.mkdir(mode=0o700, parents=True, exist_ok=True)
        partial = prefix / f"{destination.name}.tar.part"
        download(release, partial)
        with TemporaryDirectory(dir=prefix) as folder:
            unpacked = Path(folder) / "package"
            unpacked.mkdir()
            subprocess.run(["tar", "--no-same-owner", "--no-same-permissions", "-xf", partial, "-C", unpacked],
                           check=True)
            if not compatible(unpacked / "bin" / release.name, release):
                raise RuntimeError(f"{release.name} 실행 파일의 호환성 검사가 실패했습니다.")
            unpacked.rename(destination)
        partial.unlink()
    link.parent.mkdir(mode=0o700, exist_ok=True)
    link.symlink_to(binary)
    return link


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component", choices=[*RELEASES, "both"], nargs="?", default="both")
    args = parser.parse_args()
    names = list(RELEASES) if args.component == "both" else [args.component]
    for name in names:
        print(f"{name} 준비 완료 · {ensure(RELEASES[name])}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"런타임 준비 실패 · {error}")
