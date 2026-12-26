#!/bin/bash
set -euo pipefail
out="$PWD/build/nAmp_artefacts/Release"
vst="$out/VST3/nAmp.vst3"
au="$out/AU/nAmp.component"
for bundle in "$vst" "$au"; do
  mkdir -p "$bundle/Contents/Resources"
  cp assets/OFL.txt LICENSE COPYING.txt THIRD_PARTY_NOTICES.md JUCE-LICENSE.txt VST3-SDK-LICENSE.txt "$bundle/Contents/Resources/"
  binary="$bundle/Contents/MacOS/nAmp"
  if [[ -n "${APP_SIGN_ID:-}" ]]; then
    codesign --force --options runtime --timestamp --sign "$APP_SIGN_ID" "$bundle"
  else
    codesign --force --sign - "$bundle"
  fi
  {
    plutil -lint "$bundle/Contents/Info.plist"
    file "$binary"
    lipo -archs "$binary"
    otool -L "$binary"
    python3 mac/inspect_bundle.py "$bundle"
    codesign --verify --strict --verbose=2 "$bundle"
    codesign -dv --verbose=2 "$bundle"
  } 2>&1 | tee -a report/binaries.txt
done
