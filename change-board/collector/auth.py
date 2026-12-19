#!/usr/bin/env python3
"""change 보드 수집기의 구글 연결(OAuth 설치형 앱) — 시트 쓰기 · 첨부 올리기에 쓰는 토큰을 만든다.

  python3 change-board/collector/auth.py login --client-json <내려받은 client_secret_….json> [--login-hint <계정>] [--no-browser]
  python3 change-board/collector/auth.py status        토큰이 있는지 · 범위 · 계정(값은 출력하지 않음)

- 사람이 할 일: Google Cloud 콘솔에서 Sheets API · Drive API 를 켜고, OAuth 클라이언트(유형 「데스크톱 앱」)를 만들어 JSON 을
  내려받는다. login 을 돌리면 브라우저가 열리고, 사람이 회사 계정으로 로그인해 「허용」을 누른다(Claude 가 대신하지 않는다).
- 받는 범위: drive.file(이 앱이 만든 파일만) · spreadsheets. 토큰은 CONFIG_DIR/token.json(0600), 클라이언트 JSON 은
  CONFIG_DIR/client_secret.json(0600)에 복사한다. 토큰 · 비밀 값은 화면에 찍지 않는다.
- 127.0.0.1 의 빈 포트로 리디렉트를 받는다(PKCE S256). 다시 돌려도 된다(새 토큰으로 바꿈).
"""
import argparse
import base64
import hashlib
import json
import os
import secrets
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from changeboard import config  # noqa: E402
from changeboard.sheet import SCOPES, save_json, load_json  # noqa: E402

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def _b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def read_client_json(path):
    with open(os.path.expanduser(path), encoding="utf-8") as f:
        d = json.load(f)
    c = d.get("installed") or d.get("web") or d
    cid, sec = str(c.get("client_id") or "").strip(), str(c.get("client_secret") or "").strip()
    if not cid or not sec:
        raise SystemExit("클라이언트 JSON 에 client_id · client_secret 이 없어요(유형 「데스크톱 앱」으로 만든 JSON 인지 확인)")
    return cid, sec


def token_request(body):
    req = urllib.request.Request(TOKEN_URL, data=urllib.parse.urlencode(body).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit("토큰 받기 실패(HTTP %s)" % e.code)


def run_flow(cid, sec, login_hint=None, open_browser=True, timeout=300):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    verifier = _b64url(os.urandom(48))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = secrets.token_urlsafe(24)
    got, done = {}, threading.Event()

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if "code" not in q and "error" not in q:
                self.send_response(404); self.end_headers(); return
            ok = q.get("state", [""])[0] == state
            if ok and "code" in q:
                got["code"] = q["code"][0]
            else:
                got["error"] = (q.get("error") or ["state 가 맞지 않음"])[0]
            msg = "허용됐어요. 이 창을 닫고 터미널로 돌아가세요." if "code" in got else "허용되지 않았어요. 터미널에서 다시 하세요."
            body = ("<!doctype html><meta charset=utf-8><p style='font:16px sans-serif;margin:40px'>%s</p>" % msg).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            done.set()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    redirect = "http://127.0.0.1:%d/" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        params = {"client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
                  "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
                  "access_type": "offline", "prompt": "consent"}
        if login_hint:
            params["login_hint"] = login_hint
        url = AUTH_URL + "?" + urllib.parse.urlencode(params)
        print("브라우저에서 회사 구글 계정으로 로그인해 「허용」을 눌러 주세요. 창이 안 열리면 이 주소를 직접 여세요:")
        print(url, flush=True)
        if open_browser:
            import webbrowser
            try:
                webbrowser.open(url)
            except Exception:
                pass
        if not done.wait(timeout):
            raise SystemExit("%d초 안에 허용되지 않았어요 — 다시 하세요" % timeout)
    finally:
        srv.shutdown()
        srv.server_close()
    if "error" in got:
        raise SystemExit("허용되지 않았어요(%s)" % got["error"][:60])
    r = token_request({"grant_type": "authorization_code", "code": got["code"], "client_id": cid, "client_secret": sec,
                       "redirect_uri": redirect, "code_verifier": verifier})
    if not r.get("refresh_token"):
        raise SystemExit("갱신 토큰을 받지 못했어요 — 구글 계정 「타사 앱 연결」에서 이 앱을 지우고 다시 하세요")
    granted = set(str(r.get("scope") or "").split())
    missing = [s for s in SCOPES.split() if granted and s not in granted]
    if missing:
        raise SystemExit("필요한 권한이 다 허용되지 않았어요: %s — 다시 하면서 모두 체크하세요" % ", ".join(
            m.rsplit("/", 1)[-1] for m in missing))
    return {"client_id": cid, "client_secret": sec, "refresh_token": r["refresh_token"],
            "access_token": r["access_token"], "expires_at": time.time() + int(r.get("expires_in") or 3600),
            "scope": " ".join(sorted(granted)) or SCOPES, "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}


def account_of(access_token):
    req = urllib.request.Request("https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)",
                                 headers={"Authorization": "Bearer " + access_token})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return (json.loads(r.read().decode("utf-8")).get("user") or {}).get("emailAddress") or ""
    except (urllib.error.URLError, OSError, ValueError):
        return ""


def cmd_login(a):
    cid, sec = read_client_json(a.client_json)
    config.ensure_dirs()
    tok = run_flow(cid, sec, a.login_hint, not a.no_browser, a.timeout)
    acct = account_of(tok["access_token"])
    if acct:
        tok["account"] = acct
    save_json(config.TOKEN_FILE, tok)
    dst = os.path.join(config.CONFIG_DIR, "client_secret.json")
    if os.path.realpath(os.path.expanduser(a.client_json)) != os.path.realpath(dst):
        shutil.copyfile(os.path.expanduser(a.client_json), dst)
        os.chmod(dst, 0o600)
    print("연결됨%s · 토큰 저장 %s (0600, 값은 출력하지 않음)" % ((" — " + acct) if acct else "", config.TOKEN_FILE))
    print("다음: python3 %s --gh-now --print   (첫 회차에 시트를 만든다)" % os.path.join(config.COLLECTOR_DIR, "collect.py"))
    return 0


def cmd_status(_a):
    for label, path in (("토큰(CONFIG_DIR)", config.TOKEN_FILE),
                        ("토큰 원본(SOURCE_CRED_DIR)", os.path.join(config.SOURCE_CRED_DIR, "token.json"))):
        tok = load_json(path, None)
        if tok is None:
            print("%s: 없음 — %s" % (label, path))
            continue
        scopes = set(str(tok.get("scope") or "").split())
        need = [s.rsplit("/", 1)[-1] for s in SCOPES.split() if scopes and s not in scopes]
        print("%s: 있음 · 갱신 토큰 %s · 범위 %s%s" % (
            label, "있음" if tok.get("refresh_token") else "없음",
            "확인 못 함" if not scopes else "맞음" if not need else "모자람(%s)" % ", ".join(need),
            " · 계정 있음" if tok.get("account") else ""))
        if path == config.TOKEN_FILE or config.SOURCE_CRED_DIR == config.CONFIG_DIR:
            break
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="auth.py", description="change 보드 구글 연결")
    sub = ap.add_subparsers(dest="cmd")
    lg = sub.add_parser("login")
    lg.add_argument("--client-json", required=True)
    lg.add_argument("--login-hint")
    lg.add_argument("--no-browser", action="store_true")
    lg.add_argument("--timeout", type=int, default=300)
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "login":
        return cmd_login(a)
    if a.cmd == "status":
        return cmd_status(a)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
