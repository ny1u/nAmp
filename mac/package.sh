#!/bin/bash
set -euo pipefail
out="$PWD/build/nAmp_artefacts/Release"
stage=$(mktemp -d)
root="$stage/root"
prefix="$PWD/dist/nAmp-macOS-arm64"
mkdir -p dist "$root/Library/Audio/Plug-Ins/"{Components,VST3}
for spec in VST3:vst3:VST3 AU:component:Components; do
  IFS=: read -r format extension dest <<< "$spec"
  name="nAmp.$extension"
  bundle="$out/$format/$name"
  archive="$prefix-$format.zip"
  ditto "$bundle" "$root/Library/Audio/Plug-Ins/$dest/$name"
  ditto -c -k --keepParent --sequesterRsrc "$bundle" "$archive"
  ditto -x -k "$archive" "$stage/check"
  codesign --verify --strict "$stage/check/$name"
  cmp "$bundle/Contents/MacOS/nAmp" "$stage/check/$name/Contents/MacOS/nAmp"
done
# Distribute the two intact bundles together, without installer resources.
manual="$stage/nAmp"
mkdir "$manual"
for name in nAmp.vst3 nAmp.component; do
  ditto "$stage/check/$name" "$manual/$name"
done
ditto -c -k --keepParent --sequesterRsrc "$manual" "$prefix-Manual.zip"
ditto -x -k "$prefix-Manual.zip" "$stage/manual-check"
for name in nAmp.vst3 nAmp.component; do
  codesign --verify --strict "$stage/manual-check/nAmp/$name"
  diff -r "$stage/check/$name" "$stage/manual-check/nAmp/$name"
done

# One payload per format so Installer can change the two destinations independently.
for dest in VST3 Components; do
  location="/Library/Audio/Plug-Ins/$dest"
  plist="$stage/$dest.plist"
  name=nAmp.vst3
  if [[ "$dest" == Components ]]; then name=nAmp.component; fi
  python3 - "$plist" "$name" <<'PY'
import plistlib,sys
with open(sys.argv[1],"wb") as file:
    plistlib.dump([dict(RootRelativeBundlePath=sys.argv[2], BundleIsRelocatable=False,
        BundleIsVersionChecked=False, BundleHasStrictIdentifier=True,
        BundleOverwriteAction="upgrade")],file)
PY
  pkgbuild --root "$root$location" --install-location "$location" --ownership recommended \
      --identifier "audio.ny1u.namp.pkg.$dest" --version 1.0.0 \
      --component-plist "$plist" "$stage/$dest.pkg"
done
sign=()
if [[ -n "${INSTALL_SIGN_ID:-}" ]]; then sign=(--sign "$INSTALL_SIGN_ID" --timestamp); fi
mkdir "$stage/resources"
xcrun swift mac/installer/art.swift "$stage/resources"
python3 mac/installer/pages.py "$stage/resources"
productbuild --distribution mac/installer/distribution.xml --resources "$stage/resources" \
    --package-path "$stage" ${sign[@]+"${sign[@]}"} "$prefix.pkg"
if [[ -n "${NOTARY_PROFILE:-}" ]]; then
  : "${APP_SIGN_ID:?}" "${INSTALL_SIGN_ID:?}"
  xcrun notarytool submit "$prefix.pkg" --keychain-profile "$NOTARY_PROFILE" --wait
  xcrun stapler staple "$prefix.pkg"
  spctl --assess --type install -v "$prefix.pkg"
fi
pkgutil --expand-full "$prefix.pkg" "$stage/expanded"
for rel in VST3/nAmp.vst3 Components/nAmp.component; do
  check="$stage/expanded/${rel%%/*}.pkg/Payload/${rel#*/}"
  codesign --verify --strict "$check"
  cmp "$check/Contents/MacOS/nAmp" "$root/Library/Audio/Plug-Ins/$rel/Contents/MacOS/nAmp"
done
for dest in VST3 Components; do
  echo "/Library/Audio/Plug-Ins/$dest"
  pkgutil --payload-files "$stage/$dest.pkg"
done > report/payload.txt
cp mac/INSTALL.md mac/Установка.md dist/
(cd dist && shasum -a 256 *.zip *.pkg > SHA256SUMS && wc -c *.zip *.pkg && cat SHA256SUMS) | tee report/packages.txt
