param(
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DistDir = Join-Path $PSScriptRoot "output"
$WorkDir = Join-Path $PSScriptRoot "work"
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$PyInstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"

if (-not (Test-Path -LiteralPath $Python)) {
    throw "找不到虚拟环境：$Python"
}
if (-not (Test-Path -LiteralPath $PyInstaller)) {
    throw "找不到 PyInstaller，请先运行：.venv\Scripts\pip.exe install pyinstaller"
}

if ($Clean) {
    Remove-Item -LiteralPath (Join-Path $DistDir "GaoKaoCountdown") -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
}

New-Item -ItemType Directory -Path $DistDir -Force | Out-Null

Push-Location $ProjectRoot
try {
    & $PyInstaller --noconfirm --clean --distpath $DistDir --workpath $WorkDir (Join-Path $PSScriptRoot "app.spec")
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller 构建失败，退出码：$LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

$ExePath = Join-Path $DistDir "GaoKaoCountdown\GaoKaoCountdown.exe"
if (-not (Test-Path -LiteralPath $ExePath)) {
    throw "未生成可执行文件：$ExePath"
}
Write-Host "EXE 构建完成：$ExePath" -ForegroundColor Green
