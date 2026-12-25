#!/bin/zsh
set -eu
cd -- "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
port=8000
if [[ ! -x .venv/bin/python || ! -f frontend/dist/index.html ]]; then
  print -u2 "The local workspace is not built. Follow the Local rehearsal steps in README.md."
  exit 1
fi
if /usr/sbin/lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1; then
  print -u2 "Port $port is already in use. If you already started Kairon Rift, open http://127.0.0.1:$port/."
  exit 1
fi
print "Kairon Rift: http://127.0.0.1:$port/ (Ctrl+C stops it)."
local_data_args=()
if [[ -d ../kairon-local-data || -d ../stl-hackathon-2026-grid-starter ]]; then
  local_data_args=(--local-data ../kairon-local-data)
  if [[ -d ../stl-hackathon-2026-grid-starter ]]; then
    local_data_args+=(--grid-starter ../stl-hackathon-2026-grid-starter)
  fi
fi
(
  for attempt in {1..60}; do
    if /usr/bin/curl --silent --max-time 1 --noproxy '*' "http://127.0.0.1:$port/health" |
        /usr/bin/grep -q '"database":"postgresql"'; then
      /usr/bin/open "http://127.0.0.1:$port/"
      exit
    fi
    sleep 1
  done
) &!
exec .venv/bin/python scripts/dev.py --port "$port" "${local_data_args[@]}"
