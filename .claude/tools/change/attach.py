#!/usr/bin/env python3
"""change 의 첨부(녹화 · 그림)를 구글 드라이브 「<첨부 루트>/<change 이름> · <제목>」 폴더에 올린다.

요청 1건 = change 1건이라, 첨부 폴더도 change 이름으로 만든다. 채팅에 붙인 파일은 한 사람의 컴퓨터에만 남으므로
드라이브에 올려 proposal 「첨부」 줄 · 대시보드에서 주소로 열게 한다.

    attach.py --change <이름> [--title "<한 줄 제목>"] <파일>...

- 자격 증명: change 보드 수집기와 같은 토큰(수집기 config 의 CONFIG_DIR/token.json — collector/auth.py 가 만든다).
  범위 drive.file 이라 이 도구가 만든 폴더 · 파일만 보고 쓴다.
- 첨부 루트: 내 드라이브의 「작업 요청 첨부」(CHANGE_ATTACH_ROOT 로 이름을 바꿀 수 있음). 처음 한 번 만들고, 회사 도메인
  (CHANGEBOARD_DOMAIN)이 있으면 그 도메인에 보기(찾기 안 됨)로 연다. 도메인이 없으면 공유하지 않는다(올린 사람만 봄).
- 같은 내용(MD5)이 이미 그 폴더에 있으면 다시 올리지 않는다.

마지막 줄에 JSON 한 줄: {"folder": <폴더 주소>, "files": [{"path", "name", "url"}...]}. 토큰 값은 출력하지 않는다.
"""
import argparse
import hashlib
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.dirname(os.path.abspath(
    os.environ.get("CHANGEBOARD_COLLECT") or os.path.join(WS, "change-board", "collector", "collect.py"))))
from changeboard import config  # noqa: E402  (작업 공간 .env 의 CHANGEBOARD_* 를 읽는다)
from changeboard.sheet import TokenStore  # noqa: E402

DRIVE = os.environ.get("CHANGEBOARD_DRIVE_API") or "https://www.googleapis.com/drive/v3"
UPLOAD = os.environ.get("CHANGEBOARD_DRIVE_UPLOAD") or "https://www.googleapis.com/upload/drive/v3"
FOLDER_MIME = "application/vnd.google-apps.folder"
ROOT_NAME = os.environ.get("CHANGE_ATTACH_ROOT") or "작업 요청 첨부"
KEY = "changeboard"
CHUNK = 8 * 1024 * 1024


class Drive:
    def __init__(self):
        self.tokens = TokenStore()

    def call(self, method, url, body=None, headers=None, raw=None):
        h = {"Authorization": "Bearer " + self.tokens.access_token()}
        data = raw
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json; charset=utf-8"
        h.update(headers or {})
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                txt = r.read().decode("utf-8")
                return (json.loads(txt) if txt else {}), r.headers
        except urllib.error.HTTPError as e:
            raise SystemExit("드라이브 %s 실패(HTTP %s)" % (method, e.code))

    def list(self, q):
        out, token = [], None
        while True:
            params = {"q": q, "fields": "nextPageToken,files(id,name,mimeType,md5Checksum,appProperties)",
                      "pageSize": "200", "spaces": "drive"}
            if token:
                params["pageToken"] = token
            d, _ = self.call("GET", DRIVE + "/files?" + urllib.parse.urlencode(params))
            out += d.get("files") or []
            token = d.get("nextPageToken")
            if not token:
                return out

    def folder(self, name, parent, props):
        meta = {"name": name, "mimeType": FOLDER_MIME, "appProperties": props}
        if parent:
            meta["parents"] = [parent]
        d, _ = self.call("POST", DRIVE + "/files?fields=id,name", meta)
        return d

    def share_domain(self, fid, domain):
        self.call("POST", DRIVE + "/files/%s/permissions?sendNotificationEmail=false&fields=id" % fid,
                  {"type": "domain", "role": "reader", "domain": domain, "allowFileDiscovery": False})

    def upload(self, path, parent, name, mime, props):
        size = os.path.getsize(path)
        meta = {"name": name, "parents": [parent], "appProperties": props}
        _, h = self.call("POST", UPLOAD + "/files?uploadType=resumable&fields=id,name",
                         meta, headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)})
        loc = h.get("Location")
        if not loc:
            raise SystemExit("드라이브 올리기 실패(이어 올리기 주소 없음)")
        d = {}
        with open(path, "rb") as f:
            start = 0
            while start < size or size == 0:
                chunk = f.read(CHUNK)
                end = start + len(chunk) - 1
                rng = "bytes %d-%d/%d" % (start, end, size) if size else "bytes */0"
                req = urllib.request.Request(loc, data=chunk, method="PUT",
                                             headers={"Content-Range": rng, "Content-Length": str(len(chunk))})
                try:
                    with urllib.request.urlopen(req, timeout=600) as r:
                        txt = r.read().decode("utf-8")
                        d = json.loads(txt) if txt else {}
                except urllib.error.HTTPError as e:
                    if e.code != 308:
                        raise SystemExit("드라이브 올리기 실패(HTTP %s)" % e.code)
                start = end + 1
                if size == 0:
                    break
        return d


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def root_folder(drive):
    found = [f for f in drive.list("appProperties has { key='%s' and value='root' } and trashed=false" % KEY)
             if f.get("mimeType") == FOLDER_MIME]
    if found:
        return found[0]
    f = drive.folder(ROOT_NAME, None, {KEY: "root"})
    if config.DOMAIN:
        drive.share_domain(f["id"], config.DOMAIN)
    return f


def change_folder(drive, name, title):
    found = [f for f in drive.list("appProperties has { key='change' and value='%s' } and trashed=false" % name)
             if f.get("mimeType") == FOLDER_MIME]
    if found:
        return found[0]
    root = root_folder(drive)
    label = " ".join((title or "").split())[:60]
    return drive.folder("%s · %s" % (name, label) if label else name, root["id"], {KEY: "change", "change": name})


def main(argv=None):
    ap = argparse.ArgumentParser(prog="attach.py", description="change 첨부를 드라이브에 올린다")
    ap.add_argument("--change", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    name = a.change
    if not name or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):
        print("change 이름은 kebab(영문 소문자 · 숫자 · -): %r" % name, file=sys.stderr)
        return 2
    files = [os.path.abspath(os.path.expanduser(p)) for p in a.paths]
    missing = [p for p in files if not os.path.isfile(p)]
    for p in missing:
        print("없음(건너뜀): %s" % p, file=sys.stderr)
    files = [p for p in files if os.path.isfile(p)]
    if not files:
        return 2
    try:
        drive = Drive()
        folder = change_folder(drive, name, a.title)
    except RuntimeError as e:      # 토큰 없음 · 갱신 실패
        print("드라이브에 연결하지 못함(%s) — change-board/collector/auth.py login 을 먼저" % e, file=sys.stderr)
        return 3
    have = {}
    for f in drive.list("'%s' in parents and trashed = false" % folder["id"]):
        for k in (f.get("md5Checksum"), (f.get("appProperties") or {}).get("src_md5")):
            if k:
                have.setdefault(k, f)
    out = []
    for p in files:
        h = md5(p)
        f = have.get(h)
        how = "이미 있음"
        if not f:
            mime = mimetypes.guess_type(p)[0] or "application/octet-stream"
            f = drive.upload(p, folder["id"], os.path.basename(p), mime, {KEY: "file", "change": name, "src_md5": h})
            have[h] = f
            how = "올림"
        url = "https://drive.google.com/file/d/%s/view" % f["id"]
        print("%s: %s → %s" % (how, os.path.basename(p), url), file=sys.stderr)
        out.append({"path": p, "name": f.get("name") or os.path.basename(p), "url": url})
    print(json.dumps({"folder": "https://drive.google.com/drive/folders/%s" % folder["id"], "files": out},
                     ensure_ascii=False))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
