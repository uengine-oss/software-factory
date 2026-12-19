---
name: video-cleanup
description: 영상 도구가 만든 로컬 미디어(녹화 · 편집 조각 · 나레이션 음성 · 완성 영상 · 프레임 그림)를 구글 드라이브 「영상 원본/<단위 이름>/」에 올리고, 드라이브에 올라간 사본을 크기 · MD5로 확인한 파일만 로컬에서 지운다. 일주일(기본 7일) 넘게 수정하지 않은 영상만 다루고, git이 추적하는 파일 · 텍스트 · 화면 기록 · 다운로드 같은 폴더는 건드리지 않는다. "영상 지워 줘", "비디오 정리", "영상 원본 정리", "디스크 정리 영상", "영상 파일 드라이브로", "로컬 미디어 지워", "/video-cleanup" 같은 요청에 쓴다. 다시 편집하려고 "영상 원본 되받아", "나레이션 다시 받아"라고 할 때는 pull을, "드라이브 어디 있어"에는 where를 쓴다.
---

# 영상 원본 정리(video-cleanup)

영상 도구가 만든 미디어를 구글 드라이브로 옮기고 로컬에서는 지운다. 대본 · 녹화 스크립트 · JSON · 자막 같은 텍스트는 git 저장소에 그대로 둔다(옮기지도 지우지도 않는다).

```
V="$CLAUDE_PROJECT_DIR/.claude/skills/video-cleanup/scripts/vidstore.py"
```

## 처음 한 번 — 설정과 연결

1. `cp scripts/config.example.json scripts/config.json`(이 스킬 폴더 기준)을 실행한 뒤 `<…>` 자리표시를 채운다.
   - `remote`: rclone 원격 이름 `<YOUR_DRIVE_REMOTE>:`(구글 드라이브).
   - `roots`: 영상 도구가 미디어를 만드는 폴더 — 회사 저장소를 모아 둔 `<YOUR_WORKSPACE>`(접두어 없음)와 그 밖의 저장소 폴더(접두어 = 짧은 폴더 이름).
   - 자리표시가 하나라도 남아 있으면 도구가 실행을 거부한다(종료 코드 2). `config.json`은 사람마다 다르므로 git에 넣지 않는다(스킬 폴더의 `.gitignore`).
2. rclone 원격을 만든다: `rclone config` → 새 원격 `<YOUR_DRIVE_REMOTE>`, 형식 `drive`, 브라우저에서 회사 구글 계정으로 허용한다.
3. `python3 $V scan`으로 읽기만 해 보고, 최상위 폴더 주소(`where`)를 팀 메모리에 적어 둔다.

## 사용자가 「영상 지워 줘」라고 하면

1. `python3 $V scan` — 읽기만 한다. 단위 수, 대상 크기, 건너뛴 이유(최근 · git · 없음)를 확인한다.
2. `python3 $V clean --older 7` — 대상 단위마다 업로드 → 확인 → 확인된 파일만 삭제한다.
   - 처음이거나 단위가 많으면 `--media av`로 영상 · 소리부터 처리한다. 그림(프레임 · 캡처)은 파일 수가 아주 많아 드라이브에 올리는 데 오래 걸린다(아래 「함정」).
   - 시험 삼아 한두 단위만: `--limit-units 1` 또는 `--unit <단위 이름>`. 미리 보기만: `--dry-run`.
3. 결과를 보고한다: 삭제한 파일의 총크기, 디스크 여유 공간의 전 → 후 변화, 건너뛴 단위(이유별 수), 확인하지 못해 남긴 파일. 로그 경로도 알려 준다.

종료 코드: 0 정상 · 2 잘못된 인자 · 3 다른 실행이 잠금을 보유 중 · 4 일부 파일을 확인하지 못해 남김(다시 실행하면 이어서 처리한다).

## 무엇을 옮기나

- **영상 단위**: 영상 도구의 표지 파일이 있는 폴더 — `sections.json` · `cut.json` · `narration.json` · `youtube.json`, 또는 `build.py`와 `scripts/`가 함께 있는 장 빌드 폴더.
  - 표지가 도구 하위 폴더 안에 있으면(`narration/narration.json`, `out/youtube.json`) 그 위 폴더가 단위다.
  - 다른 단위의 도구 하위 폴더 안에 있는 표지(`chapters/narration/<장>/narration.json`)는 새 단위가 아니라 바깥 단위에 속한다.
  - 그 밖에 단위 안에 또 단위가 있으면, 파일은 가장 가까운 단위에 속한다.
- **찾는 곳**(`config.json`의 `roots`): 예) `<YOUR_WORKSPACE>`, 그 밖에 영상 도구를 돌리는 저장소 폴더. `node_modules` · `.git` · `.venv*` · `venv` · `__pycache__` · `dist` · `site-packages`와 점(.)으로 시작하는 폴더에는 들어가지 않고, 링크는 따라가지 않는다.
- **옮기는 파일**: 단위 안 어디에 있든 영상 · 소리(`.mp4 .mov .webm .mkv .wav .mp3 .m4a .aac .y4m .raw .flac .ogg`). 그림(`.jpg .jpeg .png .webp .gif`)은 도구가 만드는 하위 폴더(`rec*` · `ed` · `out*` · `frames` · `capture*` · `cam` · `narration*` · `wav*` · `voices`) 안에 있을 때만 옮긴다.

## 절대 건드리지 않는 것

- `~/Downloads` · `~/Movies` · `~/Desktop` · `~/Documents` · `~/Library` · `~/.claude` · `/private/tmp` (`config.json`의 `never`).
- 이름이 「화면 기록」 · 「Screen Recording」으로 시작하는 파일.
- git이 추적하는 파일 — 그 파일이 속한 모든 저장소의 `git ls-files` 기준(스테이징만 한 파일도 포함). git이 저장소를 읽지 못하면(깨진 `.git` 등) 그 안의 파일은 모두 남긴다.
- **최근 바뀐 단위**: 단위 안 파일의 가장 최근 변경 시각(mtime과 ctime 중 늦은 쪽)이 7일 이내이면 단위 전체를 건너뛴다. 작업 중인 영상이 손상되지 않도록 하기 위해서다.
  - ctime도 보므로, 드라이브에서 되받은 파일(옛 mtime)이나 최근에 연 파일도 「최근」으로 간주한다. `pull` 한 단위도 그때부터 7일 동안 제외한다.
  - 안쪽 단위가 최근이면 바깥 단위도 건너뛴다(공용 파일을 쓰는 중일 수 있음). 바깥이 장 빌드 폴더(`build.py`+`scripts/`)이고 최근이면 안쪽 단위들도 건너뛴다. 단순한 묶음 폴더(`demo/product/`처럼 위에 `youtube.json`이 하나 놓인 폴더)는 자기 파일만 보호한다.
- 이름이 겹치는 단위(서로 다른 폴더가 같은 단위 이름이 됨), `drive.json`이 다른 형식이거나 다른 원격 경로를 가리키는 단위(폴더를 옮긴 경우 — `drive.json`을 확인해 고친 뒤 다시 실행한다).
- `--older`는 1일 미만으로 지정할 수 없다.

## 지우는 순서(확인된 것만)

단위마다: 잠금(`~/.claude/video-cleanup/lock`, 한 번에 하나) → 재확인(최근 · git을 현재 기준으로) → 로컬 MD5 계산 → `rclone copy --files-from-raw … --checksum`(경로 그대로) → `rclone check --one-way`(크기 · MD5) → `rclone lsjson --hash`로 원격 크기 · MD5를 로컬 MD5와 한 번 더 대조 → `drive.json`을 먼저 쓴다 → 지우기 직전에 크기 · mtime · git · never를 다시 확인 → 삭제 → `drive.json`에 지운 시각을 적는다.

두 확인 결과 중 하나라도 일치하지 않거나, 원격 목록을 받지 못하거나, 확인 뒤 로컬 파일이 바뀌었으면 지우지 않고 보고한다. 빈 폴더는 남긴다.

- `drive.json`(단위 폴더): `remote`, `folder_url`(`https://drive.google.com/drive/folders/<ID>`), 파일마다 `{path, remote_path, size, md5, uploaded_at, deleted_at}`, 실행 기록 `runs`, `last_pull`. 이미 있으면 합친다. git에 넣을지는 사용자가 정한다(드라이브 폴더는 비공개라 주소가 드러나도 열리지 않는다).
- 로그: `~/.claude/video-cleanup/log/<시각>.log` — 지운 파일 목록(크기 · MD5)과 남긴 파일 · 이유. 비밀값 · 토큰은 쓰지 않는다.

## 드라이브 이름 규칙

`영상 원본/<단위 이름>/<단위 안 상대 경로>` — 영상마다 폴더 하나.

- 단위 이름 = 찾는 곳의 접두어 + 그 아래 경로를 `__`로 연결한 것. 접두어를 비운 찾는 곳(보통 `<YOUR_WORKSPACE>`)은 접두어가 없고, 나머지는 설정한 접두어가 붙는다.
  - `<YOUR_WORKSPACE>/my-app/demo/product/intro-ko` → `my-app__demo__product__intro-ko`
  - `~/docs-site/demo/chapters`(접두어 `docs-site`) → `docs-site__demo__chapters`
- 파일 이름 · 경로의 한글은 그대로 둔다(단위 이름은 NFC로 맞춘다).
- 맨 위 폴더: `python3 $V where <단위 이름>` 이 알려 주는 주소의 부모 폴더. 처음 만든 뒤 주소를 팀 메모리에 남긴다.

## 다시 편집할 때 — pull · where

```
python3 $V where <단위 이름 | 폴더 경로>                 # 드라이브 폴더 주소
python3 $V pull  <단위 이름 | 폴더 경로>                 # drive.json 대로 전부 되받기
python3 $V pull  <단위 이름 | 폴더 경로> --only narration   # 나레이션만(유료라 다시 만들지 말고 받는다)
```

- 경로는 단위 안 아무 하위 폴더여도 된다(`…/intro-ko/narration` → `my-app__demo__product__intro-ko`).
- `pull`은 로컬에 이미 있는 파일을 덮어쓰지 않고(`--ignore-existing`), 받은 파일은 MD5로 확인하며, `last_pull`을 적어 그 단위를 7일 동안 `clean`에서 제외한다.

## 연결(rclone)

- 원격 `<YOUR_DRIVE_REMOTE>:` = 구글 드라이브, scope `drive.file`(rclone이 만든 파일만 보인다). 원격 이름 · 맨 위 폴더는 `config.json`의 `remote` · `top_folder`.
- 확인: `rclone lsjson --dirs-only <YOUR_DRIVE_REMOTE>:`에 `영상 원본`이 보이면 된다. 사용량: `rclone about <YOUR_DRIVE_REMOTE>:`.
- 토큰이 만료돼 `couldn't fetch token` · `invalid_grant` 같은 오류가 나면 다시 로그인한다: `rclone config reconnect <YOUR_DRIVE_REMOTE>:` (브라우저가 열리면 같은 구글 계정으로 허용).
- **rclone 공용 client_id는 2026년 안에 지원이 중단된다**(실행할 때마다 NOTICE가 뜬다). 인증 오류로 업로드가 실패하기 시작하면 자신의 client_id로 바꾼다.
  1. Google Cloud Console → 프로젝트 → Google Drive API 사용 설정 → OAuth 동의 화면(조직 내부) → 사용자 인증 정보 → OAuth 클라이언트 ID(유형: 데스크톱 앱).
  2. `rclone config update <YOUR_DRIVE_REMOTE> client_id <클라이언트 ID> client_secret <클라이언트 보안 비밀> scope drive`
  3. `rclone config reconnect <YOUR_DRIVE_REMOTE>:`
  - **scope를 `drive`로 바꾸는 까닭**: `drive.file`은 「그 앱(client_id)이 만든 파일」만 보여 준다. client_id를 바꾸고 `drive.file`로 두면 이미 올린 `영상 원본`과 그 안의 파일이 새 앱에 보이지 않아 `pull` · `where`가 실패하고, 다음 `clean`이 `영상 원본`을 하나 더 만든다. 바꾼 뒤에는 `rclone lsjson --dirs-only <YOUR_DRIVE_REMOTE>:`로 원래 `영상 원본`(팀 메모리에 적어 둔 폴더 ID)이 보이는지 확인한다.
  - client_id · 보안 비밀 · 토큰은 대화나 로그에 옮겨 적지 않는다(`rclone config show` 출력도 붙이지 않는다).

## 함정

- **드라이브는 파일 수가 많을수록 느리다**: 새 파일은 초당 2~3개 정도만 만든다. 한 실측 예로 대상 파일 104,808개 가운데 그림이 92,859개(14.8 GB), 영상 · 소리가 11,949개(50.8 GB)였다. 처음에는 `--media av`로 공간을 먼저 확보하고, 그림은 `--media image --limit-units N`으로 나눠 실행한다.
- 지운 뒤에도 남은 공간이 바로 늘지 않을 수 있다(APFS 로컬 스냅숏 · Time Machine). `tmutil listlocalsnapshots /`로 확인한다.
- 묶음 폴더 위에 표지 파일(`youtube.json` 등)이 하나 놓여 있으면 그 폴더도 단위가 된다. 그 폴더 자체의 파일만 보호하고, 안쪽 영상들은 각자 판정한다.
- 이름이 겹친다고 나오면(`<YOUR_WORKSPACE>/tools/…`와 접두어 `tools`인 `~/tools/…`처럼) 둘 다 건너뛴다. `config.json`의 접두어를 바꾸거나 폴더 이름을 정리한 뒤 다시 실행한다.
- 도구가 보는 현재 시각을 옮기는 `VIDSTORE_TEST_NOW`는 `test_mode`가 있는 시험 설정에서만 적용된다. 실제 `config.json`에는 `test_mode`를 넣지 않는다.

## 시험

```
cd "$CLAUDE_PROJECT_DIR/.claude/skills/video-cleanup/scripts" && python3 -m unittest -v test_vidstore
```

임시 폴더에 시험용 단위들을 만들고, rclone 로컬 원격(`RCLONE_CONFIG`를 빈 파일로 바꾸고 `vidtest:` = local)으로만 `clean` · `pull`을 실행한다. `config.json` 없이도 돈다(`config.example.json` 을 바탕으로 임시 설정을 만든다). 실제 드라이브와 실제 파일은 건드리지 않는다. 확인 실패(원격 파일을 일부러 망가뜨림 · check 결과 속이기 · 확인 뒤 로컬이 바뀜), git 추적 · 스테이징, 화면 기록, never 폴더, 최근 단위, 중첩 · 흡수 단위, 링크, 이름 겹침, 잠금, 되받기, 이름 규칙을 확인한다.
