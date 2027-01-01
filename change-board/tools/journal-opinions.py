#!/usr/bin/env python3
"""(change 보드 v1.47) 저널의 반응 · 의견을 켜고 끈다 — 시트에 탭 둘(「저널 의견」 · 「저널 의견 쓰기」)을 만들지.

  journal-opinions.py status     켜져 있는지 · 자리 수 · 의견 수(읽기만)
  journal-opinions.py on         켬 — 다음 회차(1분 안)에 수집기가 두 탭과 보호를 만든다
  journal-opinions.py off        끔 — 다음 회차에 마지막으로 받은 뒤 두 탭을 지운다. 장부(opinions.json)와 승인 요청은 남는다

이 도구는 시트를 직접 고치지 않는다. CONFIG_DIR/sheet.json 의 `journal_opinions` 만 바꾸고, 하는 일은 수집기가 한다.
사람들이 자기 칸에 쓰려면 회사 계정에 시트 편집이 열려 있어야 한다(`domain_edit` — 이 도구는 바꾸지 않고 알려 주기만 한다).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "collector"))
from changeboard import config, filelock, opinions, queues, roles, seats  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402


def main(argv=None):
    cmd = (list(sys.argv[1:] if argv is None else argv) or [""])[0]
    if cmd not in ("on", "off", "status"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    info = load_json(config.SHEET_FILE, None)
    if not info or not info.get("spreadsheetId"):
        print("시트가 아직 없음(%s) — 수집기를 먼저 한 번 돌리세요" % config.SHEET_FILE, file=sys.stderr)
        return 1
    if cmd == "status":
        st = (load_json(config.SHEET_STATE_FILE, {}) or {}).get("seats") or {}
        print("%s · 자리 %d · 의견 %d · 회사 편집 %s" % ("켜짐" if seats.on(info) else "꺼짐", len(st.get("cols") or {}), len(opinions.load()["items"]), "열림" if roles.domain_edit_on(info) else "닫힘"))
        return 0
    want = cmd == "on"
    if want and not roles.domain_edit_on(info):
        print("주의: 회사 편집(domain_edit)이 닫혀 있어, 시트 편집 권한이 없는 사람은 반응을 남기지 못합니다.")
    with filelock.held(config.LOCK_FILE):            # 도는 회차가 끝에 sheet.json 을 되쓴다 — 끝난 뒤에 고친다
        info = load_json(config.SHEET_FILE, None) or info
        if seats.on(info) != want:
            info["journal_opinions"] = want
            save_json(config.SHEET_FILE, info)
    print("저널 의견 %s — 1분 안에 수집기가 %s" % (("켬", "두 탭을 만듭니다") if want else ("끔", "두 탭을 지웁니다(장부는 남음)")))
    print(queues.kickstart()[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
