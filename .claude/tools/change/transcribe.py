#!/usr/bin/env python3
"""음성 요청 받아쓰기 — change 보드 대시보드 「새 요청」의 음성(드라이브 파일)을 내려받아 로컬 whisper 로 한국어 글로.

    transcribe.py <드라이브 주소 | 파일 ID | 로컬 파일> [--out <폴더>] [--model medium] [--language ko] [--json]

- 드라이브: 수집기와 같은 OAuth 토큰(설정 폴더 CHANGEBOARD_CONFIG_DIR 의 token.json, 없으면 CHANGEBOARD_SOURCE_CRED_DIR 의
  token.json — 기본은 둘 다 <작업 공간>/.change-board/config)을 읽기만 한다 — 만료됐으면 메모리에서만 갱신하고 파일에는 쓰지 않는다(수집기 TokenStore 를 들여오지 않고 필요한 만큼만 옮김:
  TokenStore 는 갱신한 토큰을 파일에 다시 쓰기 때문). 폴더 위치만 수집기 config 에서 읽는다(작업 공간 .env 의 CHANGEBOARD_* 포함).
  주의 — 토큰 범위가 drive.file 이라, 대시보드(다른 OAuth 클라이언트)가 올린 파일은 회사 읽기 권한이 있어도 API 로는 안 보일 수 있다
  (HTTP 404 · 403). 그때는 종료 코드 3 과 함께 다른 길을 알린다: Claude 의 Google Drive 커넥터(download_file_content)나 브라우저로
  내려받은 뒤 그 로컬 파일로 다시 부른다.
- 변환: ffmpeg 로 16kHz 모노 wav(webm/opus · mp4/m4a · 그 밖에 ffmpeg 가 읽는 것) — 중간 파일은 지운다.
- 받아쓰기: openai-whisper(기본 medium · ko, 모델은 ~/.cache/whisper). 키 · 네트워크가 필요 없다.
- 출력: --out 폴더(기본: 임시 폴더 change-transcribe-…)에 음성 파일(드라이브 이름 그대로) · transcript.txt(구간마다 한 줄) ·
  transcript.json(구간 · 길이 · 모델). 화면(stdout)에는 받아쓴 글, --json 이면 한 줄 JSON
  {"source","audio","transcript","text","seconds","model","language","out"}.

종료 코드: 0 성공 · 2 인자 · 3 드라이브에서 못 읽음(권한 · 없음) · 4 그 밖의 내려받기 실패 · 5 ffmpeg · 6 받아쓴 글이 비었음
(6 이면 오케스트레이터는 `collect.py link-request --fp <fp> --fail "요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요"`).

시험용 환경 변수: CHANGEBOARD_CONFIG_DIR · CHANGEBOARD_SOURCE_CRED_DIR(토큰 자리) · CHANGEBOARD_DRIVE_API(드라이브 API 주소) ·
CHANGEBOARD_TOKEN_URI(토큰 갱신 주소) · WHISPER_CACHE(모델 폴더).
"""
import argparse
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
if sys.platform == "win32":  # Windows: 파이프 출력이 cp1252 · cp949 여도 한국어가 죽지 않게(changeboard/textio.py 와 같은 뜻)
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")

HOME = os.path.expanduser("~")
DRIVE_API = os.environ.get("CHANGEBOARD_DRIVE_API") or "https://www.googleapis.com/drive/v3"
TOKEN_URI = "https://oauth2.googleapis.com/token"
AUDIO_EXT = {"audio/webm": ".webm", "video/webm": ".webm", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "video/mp4": ".mp4",
             "audio/ogg": ".ogg", "audio/mpeg": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/aiff": ".aiff"}
NO_ACCESS_HELP = (
    "수집기 토큰은 drive.file 범위라, 대시보드가 올린 파일은 회사 읽기 권한이 있어도 API 로 안 보일 수 있어요.\n"
    "다른 길: Claude 의 Google Drive 커넥터 download_file_content(파일 ID %s)나 브라우저로 내려받은 뒤\n"
    "  transcribe.py <내려받은 파일 경로> [--out <폴더>]")


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def _env_dir(name, default):
    v = os.environ.get(name)
    return os.path.abspath(os.path.expanduser(v)) if v else default


def file_id_of(src):
    """드라이브 주소 · 파일 ID → 파일 ID(아니면 None)."""
    s = (src or "").strip()
    m = re.search(r"/(?:file|document|spreadsheets|presentation)/d/([A-Za-z0-9_-]{10,})", s)
    if m:
        return m.group(1)
    if s.startswith("http"):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(s).query)
        if q.get("id") and re.match(r"^[A-Za-z0-9_-]{10,}$", q["id"][0]):
            return q["id"][0]
        return None
    return s if re.match(r"^[A-Za-z0-9_-]{20,}$", s) else None


# ---- 토큰(읽기만) ------------------------------------------------------------------------------------

def _board_dirs():
    """수집기 config 의 설정 폴더 · 토큰 원본 폴더(작업 공간 .env 를 따름). 수집기를 찾지 못하면 환경 변수 · 기본 자리."""
    here = os.path.dirname(os.path.abspath(__file__))
    ws = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    collect = os.environ.get("CHANGEBOARD_COLLECT") or os.path.join(ws, "change-board", "collector", "collect.py")
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(collect)))
        from changeboard import config  # noqa: E402
        return config.CONFIG_DIR, config.SOURCE_CRED_DIR
    except ImportError:
        cfg = _env_dir("CHANGEBOARD_CONFIG_DIR", os.path.join(ws, ".change-board", "config"))
        return cfg, _env_dir("CHANGEBOARD_SOURCE_CRED_DIR", cfg)


def _token_paths():
    cfg, src = _board_dirs()
    paths = [os.path.join(cfg, "token.json")]
    if os.path.realpath(src) != os.path.realpath(cfg):
        paths.append(os.path.join(src, "token.json"))
    return paths, src


def access_token(opener=None):
    """수집기 토큰 파일을 읽기만 한다. 만료됐으면 refresh_token 으로 메모리에서만 갱신(파일에 쓰지 않음)."""
    paths, src_dir = _token_paths()
    path = next((p for p in paths if os.path.isfile(p)), None)
    if not path:
        raise Fail(3, "드라이브 토큰이 없어요(%s) — 로컬 파일 경로로 부르세요" % " · ".join(paths))
    with open(path, encoding="utf-8") as f:
        tok = json.load(f)
    if tok.get("access_token") and float(tok.get("expires_at") or 0) - 120 > time.time():
        return tok["access_token"]
    cid, secret = tok.get("client_id"), tok.get("client_secret")
    token_uri = os.environ.get("CHANGEBOARD_TOKEN_URI") or TOKEN_URI
    cs = os.path.join(src_dir, "client_secret.json")
    if (not cid or not secret) and os.path.isfile(cs):
        with open(cs, encoding="utf-8") as f:
            c = json.load(f)
        c = c.get("installed") or c.get("web") or {}
        cid, secret = cid or c.get("client_id"), secret or c.get("client_secret")
    if not tok.get("refresh_token") or not cid:
        raise Fail(3, "드라이브 토큰이 만료됐고 갱신할 정보가 없어요(%s)" % path)
    body = urllib.parse.urlencode({"client_id": cid, "client_secret": secret or "", "refresh_token": tok["refresh_token"],
                                   "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request(token_uri, data=body, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))["access_token"]
    except urllib.error.HTTPError as e:
        raise Fail(3, "드라이브 토큰 갱신 실패(HTTP %s)" % e.code)
    except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
        raise Fail(4, "드라이브 토큰 갱신 실패(%s)" % e)


# ---- 드라이브에서 내려받기 ----------------------------------------------------------------------------

def _get(url, token, timeout=60):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    return urllib.request.urlopen(req, timeout=timeout)


def safe_name(name, mime):
    name = os.path.basename((name or "").replace("\\", "/")).strip() or "voice"
    name = re.sub(r"[\x00-\x1f]", "", name)
    if not os.path.splitext(name)[1]:
        name += AUDIO_EXT.get((mime or "").split(";")[0].strip().lower()) or mimetypes.guess_extension(mime or "") or ".bin"
    return name


def download(file_id, out_dir):
    """드라이브 파일 → out_dir/<드라이브 이름>. → (경로, mimeType)."""
    token = access_token()
    base = DRIVE_API.rstrip("/") + "/files/" + urllib.parse.quote(file_id)
    try:
        with _get(base + "?fields=id,name,mimeType,size&supportsAllDrives=true", token) as r:
            meta = json.loads(r.read().decode("utf-8"))
        dest = os.path.join(out_dir, safe_name(meta.get("name"), meta.get("mimeType")))
        tmp = dest + ".part"
        with _get(base + "?alt=media&supportsAllDrives=true", token, timeout=300) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        os.replace(tmp, dest)
        return dest, meta.get("mimeType") or ""
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404):
            raise Fail(3, "드라이브에서 이 파일을 읽지 못했어요(HTTP %s).\n%s" % (e.code, NO_ACCESS_HELP % file_id))
        raise Fail(4, "드라이브 내려받기 실패(HTTP %s)" % e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise Fail(4, "드라이브 내려받기 실패(%s)" % e)


# ---- 변환 · 받아쓰기 ---------------------------------------------------------------------------------

def to_wav(src, dest):
    if not shutil.which("ffmpeg"):
        raise Fail(5, "ffmpeg 가 없어요(brew install ffmpeg)")
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src, "-vn", "-ar", "16000", "-ac", "1", dest],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0 or not os.path.isfile(dest):
        raise Fail(5, "ffmpeg 가 이 파일을 읽지 못했어요: %s" % (p.stderr.strip().splitlines() or ["?"])[-1])


def wav_seconds(path):
    import wave
    with wave.open(path, "rb") as w:
        return round(w.getnframes() / float(w.getframerate() or 16000), 1)


def transcribe(wav, model_name, language):
    import whisper  # 늦게 — 인자 · 내려받기 오류는 whisper 없이도 알린다
    root = _env_dir("WHISPER_CACHE", os.path.join(HOME, ".cache", "whisper"))
    model = whisper.load_model(model_name, download_root=root)
    r = model.transcribe(wav, language=language, fp16=False, verbose=None)
    segs = [{"start": round(s["start"], 1), "end": round(s["end"], 1), "text": s["text"].strip()}
            for s in r.get("segments") or [] if s.get("text", "").strip()]
    return segs


def run(src, out_dir=None, model="medium", language="ko"):
    out_dir = os.path.abspath(os.path.expanduser(out_dir)) if out_dir else tempfile.mkdtemp(prefix="change-transcribe-")
    os.makedirs(out_dir, exist_ok=True)
    if os.path.isfile(src):
        audio = os.path.join(out_dir, os.path.basename(src))
        if os.path.abspath(src) != audio:
            shutil.copyfile(src, audio)
    else:
        fid = file_id_of(src)
        if not fid:
            raise Fail(2, "드라이브 주소 · 파일 ID · 로컬 파일 가운데 하나를 주세요: %s" % src)
        print("드라이브에서 내려받는 중: %s" % fid, file=sys.stderr)
        audio, _ = download(fid, out_dir)
    work = tempfile.mkdtemp(prefix="change-transcribe-wav-")
    try:
        wav = os.path.join(work, "audio.16k.wav")
        to_wav(audio, wav)
        seconds = wav_seconds(wav)
        print("받아쓰는 중(whisper %s · %s · %.1f초)" % (model, language, seconds), file=sys.stderr)
        segs = transcribe(wav, model, language)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    text = "\n".join(s["text"] for s in segs)
    tpath = os.path.join(out_dir, "transcript.txt")
    with open(tpath, "w", encoding="utf-8") as f:
        f.write(text + ("\n" if text else ""))
    result = {"source": src, "audio": audio, "transcript": tpath, "text": text, "seconds": seconds,
              "model": model, "language": language, "out": out_dir}
    with open(os.path.join(out_dir, "transcript.json"), "w", encoding="utf-8") as f:
        json.dump(dict(result, segments=segs), f, ensure_ascii=False, indent=1)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(prog="transcribe.py", description="음성 요청(드라이브 · 로컬 파일)을 whisper 로 받아쓴다")
    ap.add_argument("source", help="드라이브 주소(https://drive.google.com/file/d/<ID>/view) · 파일 ID · 로컬 파일")
    ap.add_argument("--out", help="음성 · transcript.txt 를 둘 폴더(기본: 임시 폴더)")
    ap.add_argument("--model", default=os.environ.get("CHANGE_TRANSCRIBE_MODEL") or "medium")
    ap.add_argument("--language", default="ko")
    ap.add_argument("--json", action="store_true", help="받아쓴 글 대신 한 줄 JSON")
    a = ap.parse_args(argv)
    try:
        r = run(a.source, a.out, a.model, a.language)
    except Fail as e:
        print(str(e), file=sys.stderr)
        return e.code
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    elif r["text"]:
        print(r["text"])
    print("음성: %s\n받아쓴 글: %s" % (r["audio"], r["transcript"]), file=sys.stderr)
    if not r["text"]:
        print("받아쓴 글이 비었어요 — 소리가 없거나 너무 짧아요. 만들지 않으려면: collect.py link-request --fp <fp> "
              "--fail \"요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요\"", file=sys.stderr)
        return 6
    return 0


if __name__ == "__main__":
    sys.exit(main())
