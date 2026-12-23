#!/usr/bin/env bash
set -euo pipefail
KIT_DIR="${1:-$HOME/Desktop/mechfight-kit/mechfight-kit}"
BOT_IMAGE="${BOT_IMAGE:-mech-royale-bot:v3}"
if [[ ! -f "$KIT_DIR/check/check.py" || ! -d "$KIT_DIR/arena/v2" ]]; then
  echo "Error: official kit missing check/check.py or arena/v2 in: $KIT_DIR" >&2
  exit 2
fi
cd "$KIT_DIR"
python3 check/check.py --map-dir /arena -- \
  docker run --rm -i --platform linux/amd64 --network none --cpus 1 \
  --memory 512m --read-only --tmpfs /tmp:rw,size=64m \
  --user 65534:65534 -v "$KIT_DIR/arena:/arena:ro" "$BOT_IMAGE"
