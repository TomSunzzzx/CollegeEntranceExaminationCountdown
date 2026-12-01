$ErrorActionPreference = "Stop"

& (Join-Path $PSScriptRoot "build_exe.ps1") -Clean
& (Join-Path $PSScriptRoot "build_installer.ps1") -SkipExe
Write-Host "EXE 与安装包均已生成，输出目录：$(Join-Path $PSScriptRoot 'output')" -ForegroundColor Green
