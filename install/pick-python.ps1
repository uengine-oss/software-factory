# install.ps1 · doctor.ps1 가 점(.)으로 읽는다(직접 돌리지 않음) — 쓸 파이썬을 골라 $Py(실행 파일) · $PyArgs(앞에 붙는 인자) · $PyCmd(안내 글)에 둔다.
# 차례: python → py -3 → python3. 3.9 이상이고 표준 모듈(json · ssl · plistlib)이 읽혀야 한다.
# (Microsoft Store 의 python 별칭은 실행하면 스토어 안내만 띄우고 실패한다 — 그래서 실제로 돌려 본다.)
$Py = $null; $PyArgs = @(); $PyCmd = $null
foreach ($cand in @('python', 'py -3', 'python3')) {
    $parts = $cand -split ' '
    $exe = $parts[0]
    $pre = @($parts | Select-Object -Skip 1)
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    try {
        & $exe @pre -c "import sys, json, ssl, plistlib; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $Py = $exe; $PyArgs = $pre; $PyCmd = $cand; break }
    } catch { }
}
# 파이썬 출력(한국어)을 깨지지 않게 — 이 창에서만
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
