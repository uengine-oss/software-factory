#!/usr/bin/env python3
"""시트 주소를 출력하지 않고 이 맥의 브라우저로 연다(사람이 요청했을 때만)."""
import json
from pathlib import Path
import sys
import webbrowser

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "change-board/collector"))
from changeboard import config


def main():
    try:
        with open(config.SHEET_FILE, encoding="utf-8") as stream:
            sheet = json.load(stream)
        sid = sheet.get("spreadsheetId")
        if not sid:
            raise ValueError()
        # 저장된 임의 URL 대신 구글 시트 주소만 연다.
        from urllib.parse import quote
        url = "https://docs.google.com/spreadsheets/d/%s/edit" % quote(str(sid), safe="")
        if not webbrowser.open(url):
            print("브라우저를 열지 못했어요(주소는 출력하지 않음).", file=sys.stderr)
            return 1
    except (OSError, ValueError):
        print("시트 연결 정보가 없어요.", file=sys.stderr)
        return 1
    print("시트를 브라우저로 열었어요(주소는 출력하지 않음).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
