param(
    [switch]$SkipExe
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$OutputDir = Join-Path $PSScriptRoot "output"
$AppDir = Join-Path $OutputDir "GaoKaoCountdown"
$ExePath = Join-Path $AppDir "GaoKaoCountdown.exe"
$SetupPath = Join-Path $OutputDir "GaoKaoCountdown-Setup-2.1.0.exe"
$BundledIscc = Join-Path $PSScriptRoot "tools\InnoSetup\ISCC.exe"

if (-not $SkipExe) {
    & (Join-Path $PSScriptRoot "build_exe.ps1") -Clean
    if ($LASTEXITCODE -ne 0) {
        throw "EXE 构建失败"
    }
}

if (-not (Test-Path -LiteralPath $ExePath)) {
    throw "找不到可执行文件：$ExePath"
}

$Iscc = $BundledIscc
if (-not (Test-Path -LiteralPath $Iscc)) {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    )
    $Iscc = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $Iscc) {
    throw "找不到 Inno Setup 编译器 ISCC.exe；请把 Inno Setup 安装到 build\tools\InnoSetup 或本机默认位置"
}

Remove-Item -LiteralPath (Join-Path $OutputDir "GaoKaoCountdown-Setup.exe") -Force -ErrorAction SilentlyContinue

Push-Location $PSScriptRoot
try {
    & $Iscc "installer.iss"
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup 构建失败，退出码：$LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path -LiteralPath $SetupPath)) {
    throw "未生成安装包：$SetupPath"
}
$sizeMb = [Math]::Round((Get-Item -LiteralPath $SetupPath).Length / 1MB, 1)
Write-Host "安装包构建完成：$SetupPath ($sizeMb MB)" -ForegroundColor Green

