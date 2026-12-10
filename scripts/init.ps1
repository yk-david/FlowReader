# FlowReader init 점검 (Windows PowerShell 5.1+). 읽기 전용: 아무것도 삭제·수정하지 않는다.
# 사용: powershell -ExecutionPolicy Bypass -File scripts/init.ps1 [-Parser] [-WriteBaseline]
param([switch]$Parser, [switch]$WriteBaseline)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { Write-Host "backend\.venv 없음 — 시스템 python으로 기본 점검만 실행" -ForegroundColor Yellow; $py = 'python' }
$a = @('scripts/init_check.py')
if ($Parser) { $a += '--parser' }
if ($WriteBaseline) { $a += '--write-baseline' }
& $py @a
exit $LASTEXITCODE
