$ErrorActionPreference = "Stop"

$arduinoCli = Join-Path $env:LOCALAPPDATA "Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
if (-not (Test-Path $arduinoCli)) {
    throw "Khong tim thay arduino-cli.exe tai: $arduinoCli"
}

$projectDir = $PSScriptRoot
$stage = Join-Path $env:TEMP "wokwi_aquaculture_sketch"
$outDir = Join-Path $projectDir "build"

if (Test-Path $stage) {
    Remove-Item $stage -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $stage | Out-Null
Copy-Item (Join-Path $projectDir "wifi-scan.ino") (Join-Path $stage "wokwi_aquaculture_sketch.ino") -Force
if (Test-Path (Join-Path $projectDir "secrets.h")) {
    Copy-Item (Join-Path $projectDir "secrets.h") (Join-Path $stage "secrets.h") -Force
}

& $arduinoCli compile --fqbn esp32:esp32:esp32 --output-dir $outDir $stage
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
Write-Host "Build thanh cong! Firmware: $outDir\wokwi_aquaculture_sketch.ino.merged.bin"
