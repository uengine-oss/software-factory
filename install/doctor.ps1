<#
.SYNOPSIS
  작업 공간 점검(Windows PowerShell) — install/doctor.py 를 부른다. 아무것도 바꾸지 않고 값은 출력하지 않는다.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File install\doctor.ps1 --quick
#>
$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'pick-python.ps1')
if (-not $Py) {
    Write-Host '[실패] 파이썬 — 3.9 이상이 없음(python · py -3 · python3 모두 안 됨)'
    Write-Host '        → winget install Python.Python.3.12 (설치 창에서 「Add python.exe to PATH」)'
    exit 1
}
& $Py @PyArgs (Join-Path $PSScriptRoot 'doctor.py') @args
exit $LASTEXITCODE
