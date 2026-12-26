# nAmp 1.0.0 · Windows x64

Quit all audio hosts. Choose one installation method. When upgrading, back up your previous version outside the plug-in scan paths. The plug-in and parameter IDs are unchanged from 0.5.0. Keep only one copy in scanned folders.

## Installer

1. Run **nAmp-Windows-x64-Setup.exe** and select English or Russian. This installer is unsigned. Use a trusted source.
2. Keep `C:\Program Files\Common Files\VST3` or browse to your host’s VST3 folder. The system location requires administrator privileges.
3. Click Install, then Finish. To uninstall, use Installed apps in Windows.

## Manual installation

Extract **nAmp-Windows-x64-Manual.zip**. Copy the entire `nAmp.vst3` folder into your VST3 directory, including Contents. To uninstall, remove only the copied nAmp.vst3 folder.

## First use

Rescan plug-ins and look for **ny1u → nAmp** under audio effects. In Live, open Settings → Plug-Ins → Rescan. In FL Studio, open Options → Manage plugins → Find installed plugins.

The default model is Blues with Mono output. Switch to Dual to process stereo channels independently. Start with a low Volume setting and allow headroom. Add a separate cabinet effect after nAmp if needed.
