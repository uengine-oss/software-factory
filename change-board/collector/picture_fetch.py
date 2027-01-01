#!/usr/bin/env python3
"""드라이브 그림 한 장 받기 — 음성 앞단(voice/voicefront/pictures.py)이 「그림 보기」의 그림을 찾을 때만 띄우는 짧은 일꾼.

    python3 collector/picture_fetch.py <드라이브 파일 ID> <받을 폴더>

받는 차례: 드라이브 원본(첨부를 올린 연결 — previews.drive_fetch) → 시트 「미리보기」의 작은 사본. 앞단에는 구글 권한을 두지 않으려고 따로 띄운다.
받은 파일은 부른 쪽이 읽고 바로 지운다. 마지막 줄 JSON: {"path", "via": "drive" | "sheet"} · 끝 코드 1 이면 둘 다 없음({"why"}).
"""
import base64
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from changeboard import config, previews  # noqa: E402
from changeboard.sheet import _q, load_json, make_client  # noqa: E402

FILE_ID = re.compile(r"[A-Za-z0-9_-]{10,100}")


def sheet_copy(client, sid, fid):
    """시트에 둔 작은 사본의 바이트, 없으면 None."""
    col = client.values_get(sid, "%s!A1:A%d" % (_q(previews.TAB), previews.MAX + 1))
    row = next((n for n, r in enumerate(col, 1) if r and str(r[0]).strip() == fid), None)
    cell = client.values_get(sid, "%s!C%d" % (_q(previews.TAB), row)) if row else None
    return base64.b64decode(cell[0][0], validate=True) if cell and cell[0] else None


def main(argv, fetch=None, client=None):
    fid, out = argv
    if not FILE_ID.fullmatch(fid):
        print(json.dumps({"why": "bad-id"}))
        return 1
    dest, whys = os.path.join(out, "src"), []
    try:
        (fetch or previews.drive_fetch)(fid, dest)
        print(json.dumps({"path": dest, "via": "drive"}))
        return 0
    except Exception as e:  # 연결 없음 · 다른 사람이 올린 첨부 · 지워짐 — 작은 사본으로
        whys.append(type(e).__name__)
    try:
        sid = (load_json(config.SHEET_FILE, {}) or {}).get("spreadsheetId")
        data = sheet_copy(client or make_client(), sid, fid) if sid else None
        if data:
            with open(dest, "wb") as f:
                f.write(data)
            print(json.dumps({"path": dest, "via": "sheet"}))
            return 0
    except Exception as e:
        whys.append(type(e).__name__)
    print(json.dumps({"why": " ".join(whys)}))
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
