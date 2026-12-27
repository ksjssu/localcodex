#!/usr/bin/env bash
# Preserve the old entry point while sharing the WSL bootstrap.
set -eu
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/../start.sh" "$@"
