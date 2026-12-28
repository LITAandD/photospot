#!/usr/bin/env bash
# Run Lighthouse N times per target. Usage: lh-batch.sh <outDir> <runs> [--port 9222] <label|url|mobile|desktop> ...
# mobile = Lighthouse default (Moto G Power, 4x CPU, slow 4G). desktop = preset desktop at 1280x800.
set -u
OUT="$1"; RUNS="$2"; shift 2
PORT_FLAG=""
if [ "${1:-}" = "--port" ]; then PORT_FLAG="--port=$2 --disable-storage-reset"; shift 2; fi
mkdir -p "$OUT"
cd /c/Users/user/AppData/Local/Temp/claude/s/101800204901/scratchpad/lh
for spec in "$@"; do
  IFS='|' read -r label url form <<< "$spec"
  for i in $(seq 1 "$RUNS"); do
    extra=""
    if [ "$form" = "desktop" ]; then extra="--preset=desktop --screenEmulation.width=1280 --screenEmulation.height=800"; fi
    echo "[$(date +%H:%M:%S)] $label-$form run$i $url"
    npx -y lighthouse@13.8.0 "$url" --output=json --output=html --output-path="$OUT/$label-$form-run$i" \
      --chrome-flags="--headless=new --no-sandbox" --only-categories=performance --quiet $extra $PORT_FLAG 2>&1 | grep -v "^$" | tail -2
  done
done
echo DONE
