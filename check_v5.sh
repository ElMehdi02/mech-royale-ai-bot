#!/usr/bin/env bash
set -euo pipefail
ROOT="${1:-$HOME/Desktop/mechfight-kit/mechfight-kit}"
IMAGE='mech-royale-bot:v5'
if [[ ! -f "$ROOT/check/check.py" || ! -d "$ROOT/arena" ]]; then
  echo "Starter kit not found: $ROOT (needs check/check.py and arena/)" >&2
  exit 2
fi
cd "$(dirname "$0")"
python3 -m unittest discover -s tests -v
docker build --platform linux/amd64 -t "$IMAGE" .
(cd "$ROOT" && python3 check/check.py --map-dir /arena -- \
    docker run --rm -i --platform linux/amd64 --network none --cpus 1 \
    --memory 512m --read-only --tmpfs /tmp:rw,size=64m \
    --user 65534:65534 -v "$ROOT/arena:/arena:ro" "$IMAGE")
