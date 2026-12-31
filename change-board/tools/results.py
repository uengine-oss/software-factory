#!/usr/bin/env python3
"""검수 결과물 확인 — record.md 에 검수자가 열어 볼 결과물이나 없는 까닭이 적혔는지 본다 (2026-12-30 review-results-visible).

  results.py check <change 폴더>    검수 요청 관문(review-request.sh 가 부른다)
  results.py show  <change 폴더>    보드가 읽은 결과물을 그대로 보인다(JSON)

끝 코드 0 통과(알릴 것이 있으면 글로) · 4 거절(적는 법을 보인다) · 2 인자 틀림. 읽기는 수집기와 같은 changeboard/results.py 하나다.
모델 · 네트워크를 쓰지 않고, 아무것도 고치지 않는다. 드라이브 파일이 열리는지는 보지 않는다.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))
from changeboard import results, textutil  # noqa: E402
from changeboard.core import to_epoch  # noqa: E402

HOW = """검수자가 열어 볼 결과물이 record.md 에 없습니다. 「## 결과물」이나 「## 영상」 절에 있는 것만 적고 다시 부르세요.

## 결과물

- 데모: <유튜브나 드라이브 주소>
- 구현 설명: <유튜브나 드라이브 주소>
- 사진 · <무엇인지>: <드라이브 주소>
- 문서 · <무엇인지>: <드라이브 주소, 또는 `research/<보고서>.md`>

보여 줄 화면이나 문서가 원래 없는 일이면 까닭을 한 줄 적습니다. PO 승인은 필요 없고, 까닭은 카드에 그대로 보입니다.

- 결과물 없음 · <까닭>

PR 주소, 시험 기록, 작업 중에 저절로 올라간 진행 사진, 「이전 버전」으로 적은 것은 결과물로 세지 않습니다."""
FIX = "- 고친 것 · <피드백을 받고 고친 것>"


def read(cdir):
    try:
        with open(os.path.join(cdir, "record.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        text = ""
    rdir = os.path.join(cdir, "research")
    reports = sorted(n for n in os.listdir(rdir) if n.endswith(".md") and os.path.getsize(os.path.join(rdir, n))) if os.path.isdir(rdir) else []
    return text, reports


def hints(text, reports, found):
    """바로 옮겨 적을 수 있는 것 — 다른 절에 적힌 링크 · 폴더에 있는 보고서 · 이전 버전만 남은 것."""
    out = []
    if found["items"]:
        out.append("적힌 %d개가 모두 「이전 버전」입니다. 새로 만든 것을 적거나, 그것이 지금 결과물이면 「이전 버전」 표시를 지우세요." % len(found["items"]))
    head, seen = "", {i["id"] for i in found["items"]}
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)$", line)
        if m:
            head = m.group(1).strip()
        elif head and head not in ("요청", "피드백", "기존 설계 조사", "승인 요청"):
            for _, _, src, rid in results._links(line):
                if src != "report" and rid not in seen:
                    seen.add(rid)
                    out.append("「%s」 절에 링크가 있습니다. 검수자가 볼 것이면 「## 결과물」로 옮겨 적으세요: %s" % (head, " ".join(line.split())[:160]))
    out += ["보고서가 있습니다. 이 줄을 「## 결과물」에 적으면 카드에서 바로 열립니다: - 문서 · 연구 보고서: `research/%s`" % n for n in reports]
    return out[:6]


def before(cdir, text):
    """앞 검수 요청 뒤에 피드백을 받았으면 그 요청 때의 record.md, 아니면 None. git 으로 알 수 없으면 ''."""
    at = textutil.review_requested(text)
    was = textutil.request_epoch(at)
    if was is None or not any((to_epoch(t) or 0) >= was for t in textutil.parse_feedback_times(text)):
        return None
    line = textutil.REVIEW_REQUEST_PREFIX + at
    git = lambda *a: subprocess.run(["git", "-C", cdir, *a], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8").stdout
    commits = git("log", "--format=%H", "-S" + line, "--", "record.md").split()
    return git("show", commits[-1] + ":./record.md") if commits else ""


def check(cdir):
    text, reports = read(cdir)
    found = results.find(text, set(reports))
    now = results.current(found)
    if not now:
        if found["none"]:
            print("결과물 없음 — %s\n이 까닭이 카드에 보입니다." % found["none"])
            return 0
        print("\n".join([HOW] + (["", "이 기록에서 찾은 것:"] + ["- " + h for h in hints(text, reports, found)] if hints(text, reports, found) else [])))
        return 4
    print("결과물: " + results.head(found))
    old = before(cdir, text)
    if old is not None:
        ids = {i["id"] for i in results.current(results.find(old, set(reports)))} if old else set()
        if old and {i["id"] for i in now} <= ids:
            print("알림: 피드백 뒤에 새로 만든 결과물이 없습니다. 새로 만들었으면 그 줄의 주소를 바꾸고 앞의 것은 「이전 버전: <주소>」로 옮겨 주세요(검수 요청은 그대로 합니다).")
        if not found["fixed"]:
            print("알림: 무엇을 고쳤는지 카드에 보이지 않습니다. 「## 결과물」에 이 줄을 적어 주세요(검수 요청은 그대로 합니다): " + FIX)
    return 0


def main(argv):
    if len(argv) != 2 or argv[0] not in ("check", "show") or not os.path.isdir(argv[1]):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "show":
        text, reports = read(argv[1])
        print(json.dumps(results.find(text, set(reports)), ensure_ascii=False, indent=2))
        return 0
    return check(argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
