# nAmp 1.0 · by ny1u

[Download 1.0](https://github.com/ny1u/nAmp/releases/tag/v1.0.0) · [nBundle](https://github.com/ny1u/nBundle) · [Русский](README.ru.md) · [Changes](CHANGELOG.md)

![nAmp interface](docs/interface.png)

Shape clean tones, saturation and distortion with seven amp models.

Choose Clean, Boost, Blues, Rock, Lead, Heavy or Bass. Balance Gain and Volume, then adjust the three-band EQ and Presence. Dual processes the channels separately. Use Dry/Wet to bring the original attack back.

### Try it

- Warm up electric piano with Blues.
- Blend Bass with a clean bass track for definition.
- Put Heavy on a drum bus and pull Dry/Wet back.

An independent project inspired by Ableton Amp. No affiliation with or endorsement by Ableton or Softube. Sound and behaviour may differ.

## Install

Windows 10 or 11 x64 with a 64-bit VST3 host. Apple Silicon with a native host and macOS 12+. No Intel Mac build.

1. Quit your DAW. Back up projects and previous versions outside scan folders.
2. Choose one method. Run the EXE or PKG, or extract the manual ZIP and copy the whole .vst3 folder to C:\Program Files\Common Files\VST3 on Windows or ~/Library/Audio/Plug-Ins/VST3 on Mac.
3. For Logic use the AU from the PKG. Manual archives include AU where provided. Copy .component to ~/Library/Audio/Plug-Ins/Components. Restart the host and rescan.

Windows installers are unsigned. Mac plug-ins use ad hoc signing. Packages are unsigned and not notarized. Gatekeeper may block installation. Verify the SHA-256 checksum and keep system protections enabled.

## Known limits

Cabinet simulation is separate. Follow the amp with your own cabinet or impulse response for a miked guitar tone. Boost can sound different from the reference at high gain.

## Build from source

Use Git, CMake 3.22+ and Visual Studio 2022 with Desktop C++ on Windows. Use JUCE 9.0.7. CMake can fetch it by tag. On Apple Silicon install Xcode and use the Mac commands below.

~~~sh
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release --target nAmp_VST3 --parallel 3
~~~

~~~sh
cmake -S . -B build-mac -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64
cmake --build build-mac --target nAmp_VST3 nAmp_AU --parallel 3
~~~

Original code © ny1u · [AGPL-3.0-only](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

[Telegram](https://t.me/ny1u2007) · [GitHub](https://github.com/ny1u) · [YouTube](https://youtube.com/@ny1u) · [SoundCloud](https://soundcloud.com/ny1u)
