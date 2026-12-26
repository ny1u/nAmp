#!/bin/bash
set -euo pipefail
out="$PWD/build/nAmp_artefacts/Release"
vst="$out/VST3/nAmp.vst3"
au="$out/AU/nAmp.component"
for i in {1..15}; do
  auval -a > report/components.txt
  if grep -Eq 'aufx[[:space:]]+NaM1[[:space:]]+Ny1u' report/components.txt; then break; fi
  sleep 2
done
auval -v aufx NaM1 Ny1u 2>&1 | tee report/auval.txt
grep -q 'VALIDATION SUCCEEDED' report/auval.txt
validator=$(find build-sdk -type f -name validator -perm -111 -print -quit)
test -n "$validator"
lipo "$validator" -verify_arch arm64
"$validator" "$vst" 2>&1 | tee report/steinberg.txt
errors=0
for format in VST3 AU; do
  target="$vst"
  if [[ "$format" == AU ]]; then target="AudioUnit:Effects/aufx,NaM1,Ny1u"; fi
  mkdir -p "report/$format"
  deps/pluginval.app/Contents/MacOS/pluginval --strictness-level 10 --timeout-ms 90000 \
      --output-dir "$PWD/report/$format" --validate "$target" > "report/pluginval-$format.txt" 2>&1 || errors=1
  tail -n 10 "report/pluginval-$format.txt"
  grep -q SUCCESS "report/pluginval-$format.txt" || errors=1
done
test "$errors" = 0
