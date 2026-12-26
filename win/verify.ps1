# Compile a payload-only test installer. Never register or replace a system install.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..").Path
$work=(Resolve-Path "$root\build\windows-installer").Path
$compiler=@("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "C:\Program Files (x86)\Inno Setup 6\ISCC.exe") | Where-Object {Test-Path -LiteralPath $_} | Select-Object -First 1
if(!$compiler){throw 'Inno Setup 6 required'}
$qa=Join-Path $work ("test-"+[guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $qa |Out-Null
& $compiler /Q /DPayloadTest "/O$qa" /FTestPayload "$PSScriptRoot\nAmp.iss"
if($LASTEXITCODE){throw 'QA installer compilation failed'}
$source=(Resolve-Path "$root\dist\nAmp.vst3").Path
$expected=@(Get-ChildItem -LiteralPath $source -File -Recurse)
if($expected.Count -ne 8){throw 'Unexpected bundle contents'}
foreach($lang in 'ru','en'){
    $dest=Join-Path $qa "VST3 $lang"
    New-Item -ItemType Directory -Path $dest |Out-Null
    $argsList=@('/CURRENTUSER','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LANG=$lang",('/DIR="'+$dest+'"'),('/LOG="'+$qa+'\'+$lang+'.log"'))
    $p=Start-Process -FilePath "$qa\TestPayload.exe" -WindowStyle Hidden -ArgumentList $argsList -Wait -PassThru
    if($p.ExitCode){throw "Setup $lang failed with code $($p.ExitCode)"}
    $installed=@(Get-ChildItem -LiteralPath $dest -Recurse -File)
    if($installed.Count -ne $expected.Count){throw "Wrong file count $lang"}
    foreach($part in $expected){
        $file=Join-Path "$dest\nAmp.vst3" $part.FullName.Substring($source.Length+1)
        if((Get-FileHash -LiteralPath $part.FullName).Hash -ne (Get-FileHash -LiteralPath $file).Hash){throw "Mismatch $file"}
    }
    Write-Output "$lang payload verified, $($installed.Count) identical files"
}
