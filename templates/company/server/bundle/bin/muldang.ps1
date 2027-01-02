# 윈도 서버에서 물당번 기업용을 앞에서 켠다: powershell -File bin\muldang.ps1
# 컴퓨터가 켜질 때 함께 켜려면 작업 스케줄러에 이 명령을 등록한다. 멈추려면 이 창에서 Ctrl+C 를 누른다.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $PSScriptRoot
$config = if ($env:MULDANG_CONFIG) { $env:MULDANG_CONFIG } else { Join-Path $here 'config\application.properties' }
$data = if ($env:MULDANG_DATA) { $env:MULDANG_DATA } else { Join-Path $here 'data' }
$java = if ($env:JAVA_HOME) { Join-Path $env:JAVA_HOME 'bin\java.exe' } else { 'java' }

function StopWith($words) { Write-Host "오류: $words"; exit 1 }

if (-not (Get-Command $java -ErrorAction SilentlyContinue)) {
  StopWith '자바 실행 파일을 찾을 수 없습니다. 자바 17 이상(21 이나 25 권장)을 설치하거나 JAVA_HOME 에 자바 설치 경로를 지정해 주세요.'
}
# 실행 파일에 적힌 버전. 17.0.12 는 17, 1.8 은 8 이다
$version = (Get-Command $java).Version.Major
if ($version -lt 17) { StopWith "자바 17 이상이 필요합니다. 현재 버전은 $version 입니다. 자바 버전을 올린 뒤 다시 실행해 주세요." }
if (-not (Test-Path $config)) {
  StopWith "설정 파일이 없습니다: $config`n  config\application.properties.example 을 복사해 데이터베이스 주소와 비밀번호를 입력해 주세요."
}
$options = if ($env:JAVA_OPTS) { $env:JAVA_OPTS -split ' ' } else { @() }
$location = 'file:///' + ($config -replace '\\', '/')
& $java @options -jar (Join-Path $here 'lib\muldang-server.jar') "--spring.config.additional-location=$location" "--muldang.data-dir=$data"
exit $LASTEXITCODE
