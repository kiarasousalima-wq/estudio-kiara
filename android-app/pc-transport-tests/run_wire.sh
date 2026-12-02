#!/usr/bin/env bash
set -euo pipefail
root="$RUNNER_TEMP/kiara-wire"
mkdir -p wire-report
export PYTHONPATH="$PWD/pc-contract/ESTUDIO_KIARA_3"
python3 android-app/pc-transport-tests/fixture.py "$root" >"$root/fixture.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for attempt in {1..30}; do
  if [ -s "$root/ready.json" ]; then break; fi
  if ! kill -0 "$pid" 2>/dev/null; then cat "$root/fixture.log"; exit 1; fi
  sleep 1
done
test -s "$root/ready.json"
pin="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pin"])' "$root/ready.json")"
pairing="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pairing"])' "$root/ready.json")"
adb install -r android-app/app/build/outputs/apk/debug/app-debug.apk
adb install -r android-app/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell am instrument -w -e pin "$pin" -e pairing "$pairing" br.com.kiara.online.test/br.com.kiara.online.PcWireInstrumentation | tee wire-report/instrumentation.txt
grep -q 'KIARA_PC_WIRE_PASS 11' wire-report/instrumentation.txt
python3 - "$root/observed.json" <<'PY'
import json,sys
from pathlib import Path
state=json.load(open(sys.argv[1]))
assert state=={"actions":["obs_automatico","ativar_emergencia"],"hold":True,"obs":"automatico"},state
Path("wire-report/fixture-result.json").write_text(json.dumps({"passed":True,"synthetic_backend":True,**state}))
PY
