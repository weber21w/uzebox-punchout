param(
    [string]$Python = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe",
    [string]$AvrBin = "$env:LOCALAPPDATA\Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin",
    [string]$Rom = ''
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if (-not $Rom) { $Rom = Join-Path $root 'assets\punchout.nes' }
if (-not (Test-Path -LiteralPath $Python)) { $Python = 'python' }
& $Python -B (Join-Path $PSScriptRoot 'build_animation_demo.py') $Rom
if ($LASTEXITCODE) { throw 'Animation asset generation failed' }
& (Join-Path $PSScriptRoot 'compile_animation_demo.ps1') -AvrBin $AvrBin
& $Python -B (Join-Path $PSScriptRoot 'package_animation_demo.py')
if ($LASTEXITCODE) { throw 'UZE packaging failed' }
