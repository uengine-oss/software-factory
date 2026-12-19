#!/usr/bin/env python3
"""tech-spike 의 기계 꼴 글 다루기 — new_spike.sh · finish_spike.sh 가 부른다(사람 말의 뜻은 읽지 않는다).

  spike_record.py design-state <change 폴더>
      → 「승인됨 …」 · 「승인 전」 · 「design.md 없음」 한 줄. 승인 여부는 record.md 「## 승인」 절의 승인 줄
        (`- <시각> · design · <그룹> · <이름>` — 네 마디, 수집기 change-board collector/changeboard/textutil.py parse_approvals 와 같은 규칙)로만 본다.
        거절 줄(여섯 마디 이상)은 승인이 아니다.
  spike_record.py add <record.md> <change 이름> <줄>
      → 「## 연구」 절 끝에 줄을 넣는다(절이 없으면 글 끝에 만든다 · record.md 가 없으면 「# 기록 — <이름>」 머리와 함께).
        다른 절(「## 승인」 등)은 건드리지 않는다.
  spike_record.py finish <record.md> <짧은 이름> <보고서 상대 경로> <결론> <시각>
      → 「## 연구」 절에서 그 이름 · 보고서의 줄(진행 중)을 `- 연구 · <시각> · <이름> · <결론> · <보고서>` 로 바꾼다. 없으면 더한다.
  spike_record.py fill <견본> <출력> KEY=파일:<경로> | KEY=<값> …
      → 견본의 {{KEY}} 를 바꿔 출력에 쓴다(값이 「파일:」로 시작하면 그 파일 내용).
  spike_record.py check-report <보고서> <결론>
      → 「‹채움」 이 남았거나 「- 결론: <결론>」 줄이 없으면 종료 코드 4 와 까닭.
"""
import os
import sys

SEP = " · "
LINE_HEAD = "- 연구"
SECTION = "## 연구"
APPROVAL_HEAD = "## 승인"
FILL_MARK = "‹채움"


def _span(lines, head):
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if start is None:
            if s == head:
                start = i
        elif s.startswith("## ") or s.startswith("# "):
            return start, i
    return (start, len(lines)) if start is not None else None


def design_state(cdir):
    if not os.path.isfile(os.path.join(cdir, "design.md")):
        return "design.md 없음"
    rec = os.path.join(cdir, "record.md")
    if os.path.isfile(rec):
        lines = open(rec, encoding="utf-8").read().splitlines()
        sp = _span(lines, APPROVAL_HEAD)
        if sp:
            for line in lines[sp[0] + 1:sp[1]]:
                s = line.strip()
                if not s.startswith("- "):
                    continue
                parts = s[2:].split(SEP)
                if len(parts) == 4 and parts[1].strip() == "design":
                    return "승인됨(%s · %s)" % (parts[0].strip(), parts[2].strip())
    return "승인 전"


def add_line(text, line):
    lines = text.splitlines()
    sp = _span(lines, SECTION)
    if not sp:
        body = text.rstrip("\n")
        return (body + "\n\n" if body else "") + SECTION + "\n\n" + line + "\n"
    end = sp[1]
    while end > sp[0] + 1 and not lines[end - 1].strip():
        end -= 1
    ins = [line]
    if end == sp[0] + 1:
        ins = [""] + ins
    if end == sp[1] and end < len(lines):
        ins = ins + [""]
    return "\n".join(lines[:end] + ins + lines[end:]) + "\n"


def research_line(at, name, result, report):
    return SEP.join([LINE_HEAD, at, name, result, report])


def finish(text, name, report, result, at):
    lines = text.splitlines()
    sp = _span(lines, SECTION)
    new = research_line(at, name, result, report)
    if sp:
        for i in range(sp[0] + 1, sp[1]):
            parts = lines[i].strip().split(SEP)
            if len(parts) == 5 and parts[0] == LINE_HEAD and parts[2] == name and parts[4] == report:
                lines[i] = new
                return "\n".join(lines) + "\n", True
    return add_line(text, new), False


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    cmd = a[0]
    if cmd == "design-state" and len(a) == 2:
        print(design_state(a[1]))
        return 0
    if cmd == "add" and len(a) == 4:
        path, cname, line = a[1], a[2], a[3]
        text = open(path, encoding="utf-8").read() if os.path.isfile(path) else "# 기록 — %s\n" % cname
        open(path, "w", encoding="utf-8").write(add_line(text, line))
        return 0
    if cmd == "finish" and len(a) == 6:
        path = a[1]
        text = open(path, encoding="utf-8").read() if os.path.isfile(path) else "# 기록\n"
        out, replaced = finish(text, a[2], a[3], a[4], a[5])
        open(path, "w", encoding="utf-8").write(out)
        print("바꿈" if replaced else "더함")
        return 0
    if cmd == "fill" and len(a) >= 3:
        tpl = open(a[1], encoding="utf-8").read()
        for kv in a[3:]:
            k, v = kv.split("=", 1)
            if v.startswith("파일:"):
                v = open(v[3:], encoding="utf-8").read().strip()
            tpl = tpl.replace("{{%s}}" % k, v)
        open(a[2], "w", encoding="utf-8").write(tpl)
        return 0
    if cmd == "check-report" and len(a) == 3:
        text = open(a[1], encoding="utf-8").read()
        left = [i + 1 for i, l in enumerate(text.splitlines()) if FILL_MARK in l]
        bad = []
        if left and a[2] != "중단":
            bad.append("채우지 않은 자리 %d곳(줄 %s)" % (len(left), ", ".join(map(str, left[:12]))))
        if not any(l.strip().startswith("- 결론: " + a[2]) for l in text.splitlines()):
            bad.append("「- 결론: %s」 줄이 없음" % a[2])
        if bad:
            print("; ".join(bad), file=sys.stderr)
            return 4
        return 0
    print("모르는 명령 · 인자: %s" % " ".join(a), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
