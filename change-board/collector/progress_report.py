#!/usr/bin/env python3
"""(v1.28) 진행 보고 — 구현 에이전트가 계획 · 방향 바꿈 · 막힘 · 물을 것을 한 줄로 보드에 남기는 명령.

    cd <change 작업 트리> && python3 <change-board>/collector/progress_report.py plan     "무엇을 어떤 차례로 하는지"
    python3 …/progress_report.py change   "무엇을 어떻게 바꿨는지" --why "바꾼 까닭"   [--change <약칭>/<이름>]
    python3 …/progress_report.py blocked  "막힌 일"             --why "막은 것"
    python3 …/progress_report.py question "PO 가 정해야 할 것"  --why "왜 묻는지" --reversible \\
        --option "안 이름 | 장점 | 단점" --option "다른 안 | 장점 | 단점" --recommend 1 [--doc "design.md#5"]
        (결정이 여럿이면 --choices 파일.json · 되돌리기 어려우면 --irreversible --effect "고르면 일어나는 일")
    python3 …/progress_report.py tried    "될지 몰라 해 본 것과 그 결과" --end 됨|안됨|모름 [--why "된 까닭 · 안 된 까닭"]

카드에는 가장 늦은 plan 이 「계획」으로, 그 뒤의 가장 늦은 change · blocked · question 이 그 아래 줄로 보인다. 그래서 change 에는 달라진 것만 쓰고,
계획을 통째로 다시 세웠거나 막힘이 풀렸으면 plan 을 다시 보낸다(--why 를 붙일 수 있음) — 새 plan 이 앞의 막힘 · 물을 것을 카드에서 내린다.

(v1.31) question 은 「승인 요청」에도 올라가 PO 가 카드 · 자세히 보기 · 승인 요청에서 바로 고른다. 번호(A-MMDD-NN)를 찍어 준다. 같은 물음이 이미
기다리면 새로 만들지 않고, 오케스트레이터가 손으로 올린 것이 있으면 --ask 로 잇는다. 추천안이 있고 --reversible 이면 1시간(설정값) 뒤 추천안으로 진행한다.

(design-recall) tried 는 카드에 보이지 않는다 — 끝난 뒤 「왜 이렇게 만들었나 · 몇 번째에 됐나」를 물을 때 찾는 까닭 기록(tools/recall.py take)으로 옮겨진다.
될지 몰라 해 본 것만 남긴다. 늘 되는 일이나 명령을 잘못 친 것은 남기지 않는다.

훅과 같은 진행 파일(<상태 폴더>/progress/<약칭>__<이름>.jsonl)에 한 줄을 덧붙인다(파일 잠금). 갈래는 첫 인자로만 정한다 —
글을 읽어 짐작하지 않는다. 글 · 까닭은 훅의 설명 글과 같은 가림(비밀값 꼴 · 메일 · 전화 · 홈 경로)을 거친 뒤 160자까지만 남고, 남은 글을 그대로
찍어 준다. 어느 change 인지는 수집기가 쓴 색인(index.json)으로만 안다 — 지금 폴더의 작업 트리, 또는 --change.
끝 코드: 0 남김 · 2 남기지 못함(까닭을 표준 오류에).
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from changeboard import config, progress_event as pe  # noqa: E402

LABEL = {"plan": "계획", "change": "방향 바꿈", "blocked": "막힘", "question": "물을 것", "tried": "해 봄"}
ENDS = {"됨": "됨", "안됨": "안 됨", "안 됨": "안 됨", "모름": "모름"}      # 까닭 기록(changeboard/recall.py ENDS)의 글자
WHY_NEEDED = ("change", "blocked")


def find_change(index, key, cwd):
    """(진행 파일 이름, key) 또는 (None, 까닭)."""
    wts = index.get("worktrees") or []
    if key:
        for wt in wts:
            for c in wt.get("changes") or ():
                if c.get("key") == key:
                    return c.get("file") or pe.file_name(key), key
        return None, "보드가 아는 구현 중 change 가 아니에요: %s (작업 트리를 방금 만들었으면 1분 뒤 다시)" % key
    wt, _ = pe.match(index, cwd)
    chs = (wt or {}).get("changes") or []
    if not chs:
        return None, "이 폴더는 보드가 아는 change 작업 트리가 아니에요 — 작업 트리로 cd 하거나 --change <약칭>/<이름> (작업 트리를 방금 만들었으면 1분 뒤 다시)"
    if len(chs) > 1:
        return None, "이 작업 트리에는 change 가 여럿이에요 — --change 로 고르세요: %s" % " · ".join(c.get("key") or "" for c in chs)
    return chs[0].get("file") or pe.file_name(chs[0]["key"]), chs[0]["key"]


def raise_ask(a, key, text, why, index, now, home):
    """물음을 승인 요청에 올린다 → (번호, 찍어 줄 글)."""
    from changeboard import questions, queues
    role = queues.role_key(a.role)
    if not role:
        raise questions.Bad("--role 은 PO · UI/UX · 아키텍트")
    if a.ask and (a.option or a.choices or a.recommend is not None or a.effect or a.touches or a.reversible or a.irreversible or a.doc or a.body_file):
        raise questions.Bad("--ask 는 이미 올린 요청에 잇기만 함 — 안 · 표시와 함께 쓰지 않음")
    if a.ask:
        with queues.locked():
            item = queues.load(queues.ASKS)["items"].get(a.ask)
        if not item or item.get("change") not in ("", key):
            raise questions.Bad("이 change 의 승인 요청이 아님: %s" % a.ask)
        return a.ask, "승인 요청 %s 에 이음" % a.ask
    wt = next((w for w in index["worktrees"] if any(c.get("key") == key for c in w.get("changes") or ())), {})
    extra = questions.fields(a, a.ask_kind, os.path.join(wt.get("path") or "", "openspec", "changes", key.partition("/")[2]), text)
    body = "왜 묻나: " + why if why else ""
    if a.body_file:
        with open(os.path.expanduser(a.body_file), encoding="utf-8") as f:
            body = (body + "\n\n" + f.read()).strip()
        refused = queues.refuse_sensitive(body)
        if refused or len(body) > queues.BODY_MAX:
            raise questions.Bad(refused or "--body-file 이 너무 김")
    with queues.locked():
        data = queues.load(queues.ASKS)
        item, made = questions.post(data, text, body, key, extra, kind=a.ask_kind, role=role, now=now)
        queues.save(queues.ASKS, data)
    if made:
        queues.kickstart()
    block, sec = questions.auto_block(item), config.auto_answer_sec()
    if not item.get("choices"):
        tip = "고를 안이 없어 글로만 답할 수 있어요 — 안 · 장단점 · 추천을 --option 으로 함께 올려 주세요"
    elif block:
        tip = "자동으로 진행하지 않아요(%s)" % {"hard": "되돌리기 어려운 물음", "none": "추천이 없는 결정이 있음", "unmarked": "--reversible 표시가 없음",
                                    "off": "꺼 둠", "held": "PO 가 기다려 달라고 함"}.get(block, "대상이 아님")
    else:
        tip = "답이 없으면 %d분 뒤 추천안으로 진행해요" % (sec // 60)
    return item["id"], "승인 요청 %s%s · %s" % (item["id"], "" if made else "(이미 기다리는 같은 물음)", tip)


def main(argv=None, env=None, now=None, cwd=None):
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(prog="progress_report.py", description="진행 보고 한 줄을 change 보드 카드에 남긴다")
    ap.add_argument("kind", choices=pe.REPORT_KINDS, help="plan 계획 · change 방향 바꿈(달라진 것) · blocked 막힘 · question PO 에게 물을 것 · tried 해 본 것과 결과")
    ap.add_argument("text", help="한 문장(160자까지 — 80자 안팎이 카드에서 잘 보임)")
    ap.add_argument("--why", help="까닭 한 문장(change · blocked 는 꼭)")
    ap.add_argument("--change", help="<약칭>/<이름> — 안 주면 지금 폴더의 작업 트리로 앎")
    ap.add_argument("--end", choices=sorted(ENDS), help="tried 의 결과(꼭)")
    if "question" in (sys.argv[1:] if argv is None else argv)[:1]:
        from changeboard import questions, queues
        questions.add_args(ap)
        ap.add_argument("--body-file", help="더 읽을 글(마크다운) — 펼쳐 볼 수 있게 싣는다")
        ap.add_argument("--kind", dest="ask_kind", default="decide", choices=queues.ASK_KINDS, help="물음의 종류(기본 decide 결정)")
        ap.add_argument("--role", default="PO", help="답할 역할: PO(기본) · UI/UX · 아키텍트")
        ap.add_argument("--ask", help="이미 올린 승인 요청 번호(A-MMDD-NN) — 새로 만들지 않고 잇는다")
    a = ap.parse_args(argv)

    def fail(m):
        print("남기지 못함: " + m, file=sys.stderr)
        return 2

    home = env.get("HOME") or os.path.expanduser("~")
    text, why = pe.short_text(a.text, home, pe.REPORT_MAX), pe.short_text(a.why, home, pe.REPORT_MAX)
    if not text:
        return fail("글이 비었어요")
    if a.kind in WHY_NEEDED and not why:
        return fail("%s 은 --why 로 까닭을 함께 적어요" % LABEL[a.kind])
    if (a.kind == "tried") != bool(a.end):
        return fail("--end 됨 · 안됨 · 모름 은 tried 에만, 꼭 적어요")
    d = pe.progress_dir(env)
    index = pe.load_index(d)
    if not index:
        return fail("보드 색인이 없어요(수집기가 이 맥에서 돌지 않음): %s" % os.path.join(d, pe.INDEX))
    fname, key = find_change(index, a.change, cwd or os.getcwd())
    if not fname:
        return fail(key)
    now = time.time() if now is None else now
    ev = dict(pe.stamp(now), tool=pe.REPORT, kind=a.kind, text=text)
    if why:
        ev["why"] = why
    if a.end:
        ev["end"] = ENDS[a.end]
    note = ""
    if a.kind == "question":
        try:
            ev["ask"], note = raise_ask(a, key, text, why, index, now, home)
        except (questions.Bad, OSError) as e:
            return fail(str(e))
    try:
        pe.append(os.path.join(d, fname), ev)
    except OSError as e:
        return fail("쓰기 실패 — %s" % e)
    print("남김 · %s · %s — %s%s%s" % (key, LABEL[a.kind], text, " → " + ev["end"] if a.end else "", (" (까닭: %s)" % why) if why else ""))
    if note:
        print(note)
    if any(t and t.endswith("…") for t in (text, why)):
        print("160자를 넘어 잘렸을 수 있어요 — 더 짧게 다시 보내면 새 보고가 앞에 보여요")
    return 0


if __name__ == "__main__":
    sys.exit(main())
