<#
.SYNOPSIS
  유엔진 소프트웨어 공장 — Windows PowerShell 에서 바로 설치(Git Bash 나 WSL 없이 시작할 때). 여러 번 돌려도 된다.
.DESCRIPTION
  install/install.sh 와 같은 여섯 단계를 PowerShell 로 한다:
    1. 준비물 점검(없으면 무엇을 못 쓰는지만 알림)   2. 메모리 씨앗 → Claude Code 자동 메모리 폴더(C--Users-… 꼴, install/claude_paths.py)
    3. (Windows 는 실행 권한 없음 — 건너뜀)          4. 영상 도구 npm 패키지   5. .env(없을 때만)   6. .change-board\{state,config} · repos.json
  권하는 길은 WSL2(Ubuntu) 안에서 bash install/install.sh 다(docs/windows.md). 이 스크립트는 「되는 데까지」의 길 —
  수집기 · 대시보드 · 점검은 되고, change 도구(.sh) · 감시 · 훅은 Git for Windows(Git Bash)가 있어야 돈다.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File install\install.ps1
  powershell -ExecutionPolicy Bypass -File install\install.ps1 -NoVideo -Force
#>
param(
    [switch]$Force,     # 메모리 씨앗을 덮어쓴다
    [switch]$User,      # 스킬을 사용자 범위(%USERPROFILE%\.claude\skills)에도 연결(디렉터리 정션 — 관리자 권한 없이)
    [switch]$NoVideo    # 영상 도구(.claude\tools\video)의 npm 패키지를 받지 않는다
)
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'pick-python.ps1')

function Row($name, $state, $what) { Write-Host ('  {0,-12} {1,-6} {2}' -f $name, $state, $what) }
function Check($cmd, $ok, $miss) { if (Get-Command $cmd -ErrorAction SilentlyContinue) { Row $cmd '있음' $ok } else { Row $cmd '없음' $miss } }

Write-Host '== 1. 준비물'
Check 'claude'   'Claude Code'                         '필수 — irm https://claude.ai/install.ps1 | iex'
Check 'git'      '저장소 · 작업 트리'                   '필수(2.38 이상) — winget install Git.Git'
Check 'node'     '시험 · 녹화(Playwright) · 도구'        '필수(20 이상) — winget install OpenJS.NodeJS.LTS'
if ($Py) { Row 'python' '있음' ("$PyCmd — change 보드 · 영상 · 받아쓰기 도구") }
else { Row 'python' '없음' '필수(3.9 이상) — winget install Python.Python.3.12 (설치 창에서 「Add python.exe to PATH」)' }
Check 'openspec' 'change 만들기 · archive'              '필수 — npm i -g @fission-ai/openspec'
Check 'gh'       'PR · CI 확인'                         '원격 저장소를 쓰면 필수 — winget install GitHub.cli'
Check 'ffmpeg'   '영상 · 녹화 받아쓰기'                 '영상을 만들려면 필요 — winget install Gyan.FFmpeg'
$gitBash = $null
$gitCmd = Get-Command git -ErrorAction SilentlyContinue
if ($env:CLAUDE_CODE_GIT_BASH_PATH -and (Test-Path $env:CLAUDE_CODE_GIT_BASH_PATH)) { $gitBash = $env:CLAUDE_CODE_GIT_BASH_PATH }
elseif ($gitCmd) {
    $top = Split-Path -Parent (Split-Path -Parent $gitCmd.Source)
    foreach ($c in @((Join-Path $top 'bin\bash.exe'), (Join-Path $top 'usr\bin\bash.exe'))) { if (Test-Path $c) { $gitBash = $c; break } }
}
if ($gitBash) { Row 'Git Bash' '있음' "$gitBash — change 도구(.sh) · 훅 · Claude Code 의 Bash 도구" }
else { Row 'Git Bash' '없음' 'change 도구(.sh) · 감시 · 훅이 안 돈다 — Git for Windows 를 설치하거나 WSL2 로(docs/windows.md)' }
if (Get-Command node -ErrorAction SilentlyContinue) {
    $v = (& node -p 'process.versions.node.split(".")[0]' 2>$null)
    if ([int]("0$v") -lt 20) { Write-Host "  ! node 20 이상이 필요해요(지금 $v)" }
}
if ($gitCmd) {
    $gv = (& git --version 2>$null)
    if ($gv -match '(\d+)\.(\d+)') { if ([int]$Matches[1] -lt 2 -or ([int]$Matches[1] -eq 2 -and [int]$Matches[2] -lt 38)) { Write-Host "  ! git 2.38 이상이 필요해요(지금 $gv)" } }
    $crlf = (& git -C $Root config core.autocrlf 2>$null)
    $bad = @(Get-ChildItem -Path (Join-Path $Root 'install'), (Join-Path $Root '.claude\tools\change') -Filter *.sh -File -ErrorAction SilentlyContinue |
             Where-Object { ([System.IO.File]::ReadAllText($_.FullName)).Contains("`r`n") })
    if ($bad.Count -gt 0) { Write-Host "  ! .sh 파일 $($bad.Count)개가 CRLF(core.autocrlf=$crlf) — git rm -r --cached -q . ; git reset --hard 로 다시 받는다(docs/tutorial/13)" }
}

Write-Host '== 2. 메모리 씨앗'
if ($Py) {
    $seedArgs = @((Join-Path $Root 'install\claude_paths.py'), 'seed')
    if ($Force) { $seedArgs += '--force' }
    & $Py @PyArgs @seedArgs
} else { Write-Host '  ! 파이썬이 없어 건너뜀 — 파이썬을 설치한 뒤 install.ps1 을 다시' }

Write-Host '== 3. 실행 권한'
Write-Host '  Windows 는 실행 권한이 없음 — 건너뜀(.sh 는 bash 로 부른다)'

if ($User) {
    Write-Host '== 3b. 사용자 범위 스킬 연결(%USERPROFILE%\.claude\skills — 디렉터리 정션)'
    $us = Join-Path $env:USERPROFILE '.claude\skills'
    New-Item -ItemType Directory -Force -Path $us | Out-Null
    foreach ($d in Get-ChildItem -Directory (Join-Path $Root '.claude\skills')) {
        $t = Join-Path $us $d.Name
        if (Test-Path $t) { Write-Host "  $($d.Name) — 이미 있음(그대로)" }
        else { New-Item -ItemType Junction -Path $t -Target $d.FullName | Out-Null; Write-Host "  $($d.Name) — 연결" }
    }
}

Write-Host '== 4. 영상 도구'
$vd = Join-Path $Root '.claude\tools\video'
if ($NoVideo) { Write-Host '  건너뜀(-NoVideo)' }
elseif (Test-Path (Join-Path $vd 'node_modules\playwright')) { Write-Host '  이미 있음' }
elseif (Get-Command npm -ErrorAction SilentlyContinue) {
    Push-Location $vd
    & npm i --no-audit --no-fund --no-update-notifier --loglevel=error | Out-Null
    $ok = ($LASTEXITCODE -eq 0)
    Pop-Location
    if ($ok) { Write-Host '  playwright · pg 받음 — 브라우저가 없으면: cd .claude\tools\video ; npx playwright install chromium' }
    else { Write-Host '  ! npm i 실패 — 나중에 cd .claude\tools\video ; npm i 를 다시 돌린다' }
} else { Write-Host '  npm 이 없어 건너뜀 — 영상을 만들려면 Node 를 설치한 뒤 cd .claude\tools\video ; npm i' }

Write-Host '== 5. .env'
$envFile = Join-Path $Root '.env'
if (Test-Path $envFile) { Write-Host '  .env 가 이미 있어요(그대로)' }
else {
    Copy-Item (Join-Path $Root 'install\env.example') $envFile
    Write-Host '  .env 를 만들었어요 — 값을 채워 넣으세요(커밋하지 않음 · 사용자 폴더 권한으로 지킴)'
}

Write-Host '== 6. change 보드'
foreach ($d in @('.change-board\state', '.change-board\config')) { New-Item -ItemType Directory -Force -Path (Join-Path $Root $d) | Out-Null }
Write-Host '  .change-board\{state,config} (git 이 무시) — .env 의 CHANGEBOARD_STATE_DIR · CHANGEBOARD_CONFIG_DIR 로 다른 곳을 줄 수 있어요'
$rj = $env:CHANGEBOARD_REPOS
if (-not $rj -and (Test-Path $envFile)) {
    $line = Select-String -Path $envFile -Pattern '^CHANGEBOARD_REPOS=(.*)$' | Select-Object -Last 1
    if ($line) { $rj = $line.Matches[0].Groups[1].Value.Trim('"', "'") }
}
if ($rj -and $rj.StartsWith('~')) { $rj = $env:USERPROFILE + $rj.Substring(1) }
if (-not $rj) { $rj = Join-Path $Root 'change-board\collector\repos.json' }
if (Test-Path $rj) { Write-Host '  repos.json 이 이미 있어요(그대로)' }
else {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $rj) | Out-Null
    Copy-Item (Join-Path $Root 'change-board\collector\repos.example.json') $rj
    Write-Host "  repos.json 을 견본에서 만들었어요($rj) — 지켜볼 저장소로 고치세요(커밋하지 않음)"
}

$pc = $PyCmd; if (-not $pc) { $pc = 'python' }
Write-Host ''
Write-Host '다음 단계 — 이 폴더에서 claude 를 열고 「소프트웨어 공장 설치해 줘」(설치 스킬 software-factory 이 사람 몫과 Claude 몫을 나눠 진행)'
Write-Host '  점검만: powershell -ExecutionPolicy Bypass -File install\doctor.ps1 --quick   (몇 번이든 — 아무것도 바꾸지 않음)'
Write-Host '  1. 자리표시자(<YOUR_…>) → install\checklist.md · fill-placeholders.py        (docs/tutorial/03)'
Write-Host '  2. 지켜볼 저장소 → change-board\collector\repos.json                          (docs/tutorial/04)'
Write-Host "  3. 구글 연결(사람이 「허용」) → $pc change-board\collector\auth.py login --client-json <JSON>"
Write-Host "  4. 시트 · 1분마다 → $pc change-board\collector\collect.py --gh-now · $pc change-board\collector\schedule.py install   (작업 스케줄러)"
Write-Host '  5. 첫 요청을 채팅으로 → change 가 생기고 대시보드에 보임                  (docs/tutorial/05)'
