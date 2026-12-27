#!/bin/bash
set -eu
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
systemctl --user start research-ollama.service signal-lab.service
for attempt in {1..40}; do
    if curl --noproxy '*' --max-time 2 -fsS http://127.0.0.1:8765/api/start >/dev/null 2>&1; then
        echo 'Signal Lab   http://127.0.0.1:8765'
        exit 0
    fi
    sleep 0.5
done
systemctl --user status research-ollama.service signal-lab.service --no-pager
exit 1
