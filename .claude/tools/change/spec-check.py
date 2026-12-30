#!/usr/bin/env python3
"""spec-check — OpenSpec change 하나를 구현자와 따로(헤드리스 Claude, 읽기 전용) 검증한다.

    spec-check.sh <change 폴더> [--stage spec|all] [--model opus] [--timeout-min 25] [--dry]

- 단계 spec(A): 요구 사이 모순 · 기능 요소 · 비기능 요소 · 기존 스펙과 충돌 · 열린 다른 change 와 겹침.
- 단계 all(A+B): 위 + 설계의 재사용 · 충돌 · 아키텍처 원칙(헌법) · 설계와 요구의 일치. design.md 가 있으면 기본 all.
- 결과: <change>/verify.md (덮어씀) + record.md 에 「- 검증 · <시각> · <단계> · 통과|고칠 것 N · 물을 것 M」 한 줄.
- 계획 검토 표시 줄은 요청 때 「스펙 · 설계 먼저」를 체크한 change 에만 있다(new-change.sh --review-plan). 이 도구는 표시 줄을 스스로 넣지 않는다(--hold 일 때만).
  기본 change 는 구현 → 스펙 델타 · design 을 실제에 맞춰 씀 → 이 검증 → 검수 · Accept. 고칠 것은 구현자가 고치고, 물을 것은 오케스트레이터가 사람에게 묻는다.
- 끝 코드: 0 통과 · 3 고칠 것 · 물을 것 있음(멈춤) · 1 실행 실패 · 2 잘못된 인자.
- review-request.sh 는 verify.md 가 proposal · specs · design 보다 새것이고 마지막 줄이 「판정: 통과」일 때만 검수 요청을 받는다
  (`--skip-verify "<까닭>"` 은 record.md 에 까닭을 남기고 건너뜀 — 스펙 없는 문서 · 데모 change).
- (change 보드 v1.35) 컨스티튜션이 있는 저장소는 원칙마다 「지킴 · 어긋남 · 해당 없음」을 판정한다. 확정한 원칙에 까닭 없이 어긋나면 통과하지 않고,
  초안 원칙은 알리기만 한다. 원칙은 보드의 tools/constitution.py 가 찾아 준다(없는 저장소 · 보드 도구가 없는 맥은 지금처럼 지나간다).
- (v1.35) Spec Kit 꼴 스펙은 모델을 부르기 전에 tools/spec.py check 로 꼴을 보고, Edge Cases 여섯 가지와 Assumptions 를 확인하게 한다.
- 검증자는 파일을 고치지 않는다(도구: Read · Grep · Glob, --restricted 로 저장소 작업 트리 밖은 못 봄).
"""
import argparse, datetime, json, os, re, shutil, subprocess, sys, time

ADDED_PRINCIPLES = """- 사람 말 · 에이전트 답 · 알림 제목 · 오류 문구의 「뜻」을 코드(정규식 · 키워드 · 낱말 목록 · includes)로 정하지 않는다. 뜻은 모델 판정이나 스킬(이름 · 설명을 읽은 모델)이 정한다. 파일 이름 · 형식 · 바이트처럼 구조로 알 수 있는 것은 규칙으로 봐도 된다.
- 여러 사용자 · 여러 회사(테넌트) · 여러 대(앱 서버 · 작업 파드)에서 문제가 없어야 한다 — 상태는 DB · 저장소 · 캐시에, 무거운 일은 작업 파드에, 소유는 임대로, 사람별 · 회사별 상한(저장소에 openspec/config.yaml 설계 원칙이 있으면 그것이 기준).
- 새 기능을 만들기 전에 이미 있는 구현(이 저장소, 그리고 함께 쓰는 다른 저장소)을 먼저 찾아 다시 쓴다. 같은 일을 하는 두 번째 구현을 만들지 않는다.
- 공개 저장소에는 실제 고객 · 사람 이름 · 이메일 · 비밀값 · 운영 보안 빈틈을 쓰지 않는다.
- 새 설정 값(환경 변수)은 기본값과 함께 설명서(.env.example · 설치 문서)에 적는다.
- 권한은 화면에서 감추는 것만으로 끝내지 않는다 — 서버가 확인한다."""

PROMPT = """너는 이 저장소의 OpenSpec change 하나를 **독립적으로 검증하는 검토자**다. 구현자가 아니다. 파일을 고치지 말고 읽기만 한다(Read · Grep · Glob).
작업 폴더는 저장소 작업 트리의 맨 위다.

대상 change: `{cdir}/` — proposal.md, specs/**/spec.md(델타), design.md(있으면), tasks.md(있으면).
기존 스펙: `openspec/specs/*/spec.md` ({nspecs}개). 열린 다른 change: `openspec/changes/*`(archive 제외) — {others}.
아키텍처 원칙: {constitution_src}`openspec/config.yaml` 의 context · rules, `openspec/schemas/*/schema.yaml`, 저장소의 `CLAUDE.md` · `AGENTS.md`(있으면), 그리고 아래 「사람이 정한 원칙」.

사람이 정한 원칙:
{principles}
{constitution}
검증할 것 — 단계 {stage_name}:

A. 요구사항(specify)
- A1 논리 모순: 요구끼리 부딪치는 것, 같은 상황에 다른 결과, 지킬 수 없는 조건, proposal 과 스펙 델타가 다른 말을 하는 것.
- A2 기능 요소: 요구마다 관찰 가능한 결과와 시나리오가 있는가. 빠진 흐름(취소 · 실패 · 빈 상태 · 권한 없음 · 같은 일을 두 번 · 동시에) 중 이 기능에 해당하는 것.
- A3 비기능 요소: 권한 · 보안 · 개인정보, 성능 · 한도 · 시간 제한, 여러 사용자 · 여러 대, 저장 공간 · 정리, 운영 설정 · 문서, 실패 · 복구, 다국어 · 휴대폰 · 접근성 — **이 기능에 해당하는데 빠진 것만** 적는다.
- A4 기존 스펙과의 충돌 · 모순 · 중복: 관련된 `openspec/specs/*/spec.md` 를 직접 찾아 읽고(Grep 으로 낱말 · 화면 이름 · API 경로를 찾는다), 부딪치거나 같은 것을 다르게 정한 요구를 「스펙 이름 · 요구 제목」으로 인용한다. MODIFIED 델타가 원래 요구를 빠짐없이 옮겼는지도 본다.
- A5 열린 다른 change 와 겹침: 같은 스펙 · 같은 화면 · 같은 API 를 바꾸는 change.
{stories}{stage_b}
판정 기준:
- ✅ 문제 없음 · ⚠️ 주의(고치면 좋음, 또는 문서에 「위임 판단」으로 까닭이 적혀 있음) · ❌ 모순 · 충돌 · 꼭 필요한데 빠짐 · 원칙 위반.
- 근거 없는 추측은 쓰지 않는다. 파일을 읽고 경로 · 요구 제목을 인용한다. 모르면 「확인 못 함」(⚠️).
- proposal · design 에 「위임 판단」 · 「범위 밖」으로 까닭과 함께 적힌 것은 ❌ 가 아니라 ⚠️ 다.
- 표는 항목마다 한 줄, 짧게. 같은 지적을 되풀이하지 않는다.

출력은 아래 꼴의 마크다운 **하나만** 낸다(앞뒤 설명 없이):

# 검증 — {name} ({date} · 단계 {stage_name})

## 요약
(두세 줄: 무엇을 봤고 가장 중요한 지적)

## A. 요구사항
| # | 항목 | 근거(파일 · 요구) | 판정 | 조치 제안 |
|---|---|---|---|---|
(A1~A5 에서 찾은 것. 문제가 없는 항목도 A1~A5 마다 최소 한 줄로 ✅ 와 근거를 남긴다)
{stage_b_table}{constitution_table}
## 고칠 것
(❌ 만 번호와 함께. 없으면 「없음」)

## 사람에게 물을 것
(문서만으로는 정할 수 없고 사람(PO · 비즈니스 · 아키텍트)이 정해야 하는 것만 — 서로 다른 두 길이 다 그럴듯하고 사업 · 권한 · 비용 판단이
필요한 것. 구현자가 합리적으로 정해 「위임 판단」으로 적으면 되는 것은 여기 넣지 않는다. 물을 때마다 고를 수 있는 안을 짧게. 없으면 「없음」)

판정: 통과   ← ❌ 0 개이고 물을 것 0 개일 때. 아니면 「판정: 고칠 것 N · 물을 것 M」 (N = ❌ 개수, M = 물을 것 개수). 이 줄은 맨 마지막 줄이다.
"""

CONSTITUTION = """
이 저장소의 컨스티튜션(모든 변경이 지키는 원칙 — [확정]은 지켜야 하고, [초안]은 아직 PO 가 확정하지 않아 알리기만 한다):
{text}
"""
CONSTITUTION_TABLE = """
## C. 컨스티튜션
| 원칙 | 판정 | 근거(파일 · 요구) | 어긋난 까닭이 적힌 곳 |
|---|---|---|---|
({ids} 를 하나도 빼지 않고 한 줄씩, 첫 칸에는 번호만. 판정은 「지킴」 「어긋남」 「해당 없음」 가운데 하나. 「확인」에 적힌 방법으로 문서와 바뀐 코드를 실제로 보고
정한다. 이 change 와 상관없는 원칙은 「해당 없음」과 짧은 까닭. 어긋났는데 design.md 에 어느 원칙을 왜 어기고 언제 바로잡는지 적혀 있으면 마지막 칸에 그 절 이름,
없으면 「없음」. [확정] 원칙이 까닭 없이 어긋나면 ❌ 로 세어 「고칠 것」에도 쓴다. [초안] 원칙은 어긋나도 ❌ 로 세지 않는다)
"""
STORIES = """- A6 Edge Cases(Spec Kit 꼴 스펙): 경계 · 실패 · 동시 · 권한 · 빈 값 · 되돌리기를 하나씩 이 기능에 물어보고, 해당하는데 Edge Cases 나 Acceptance Scenarios 에 없는 경우를 찾는다. 사용자가 자료를 잃거나 막히는 경우면 ❌, 그 밖은 ⚠️. 여섯 가지마다 무엇을 봤는지 한 줄에 모아 적는다.
- A7 Assumptions(Spec Kit 꼴 스펙): 구현이나 스펙이 실제로 기대고 있는데 Assumptions 에 없는 가정, 되돌리기 어려운데 표시가 없는 가정, 가정과 다르게 구현된 것. record.md 「구현 전 확인」의 가정과도 견준다.
- 이 꼴의 스펙은 Requirement · Scenario 머리 대신 User Story · FR · EC · SC 번호를 쓴다. 그것을 지적하지 않는다.
"""
MARKS = ("지킴", "어긋남", "해당 없음")

STAGE_B = """
B. 설계(design)
- B1 재사용: 이 change 가 새로 만드는(또는 만들려는) 것 가운데 이미 있는 모듈 · 함수 · 화면 · 테이블로 할 수 있는 것. 코드를 Grep 해서 근거 경로를 댄다. 같은 일을 하는 두 번째 구현이면 ❌.
- B2 충돌: 기존 스펙의 계약을 깨는 것, 같은 상태를 두 곳에서 다루는 것, 기존 모듈과 책임이 겹치는 것.
- B3 아키텍처 원칙(헌법): 위 원칙 · config rules · design 형식(classDiagram · sequenceDiagram · 배포 그림 또는 「배포 변화 없음」 · 여러 사용자 · 여러 대 절)을 지키는가. 사람 말의 뜻을 정규식 · 낱말로 읽는 코드가 이 change 에 들어 있으면 ❌(변경된 코드를 Grep).
- B4 설계와 요구의 일치: 요구가 설계에서 빠졌거나, 설계가 요구에 없는 일을 하는 것.
- B5 그림 설명: design.md 의 Mermaid 그림마다 바로 아래에 상세 설명이 있는가(무엇을 보나 · 그림의 요소 모두를 기존 / 기존에 더함 / 새로와 실제 이름으로 · 흐름과 실패 길 · 왜 이렇게). 설명이 없는 그림은 ❌, 빠진 요소 · 그림과 다른 설명 · main 에 없는데 「기존」이라고 한 것도 ❌. 그림이 없으면 해당 없음.
"""
STAGE_B_TABLE = """
## B. 설계
| # | 항목 | 근거(파일 · 모듈) | 판정 | 조치 제안 |
|---|---|---|---|---|
(B1~B5. 문제가 없는 항목도 B1~B5 마다 최소 한 줄)
"""


def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)


def clean_env():
    env = dict(os.environ)
    for k in list(env):
        if k.startswith(("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")):
            env.pop(k, None)
    # 헤드리스 검증은 same-issue.py 처럼 이 컴퓨터의 claude.ai 로그인으로 돈다 — 셸에 물려받은
    # ANTHROPIC_API_KEY(옛 키 · 크레딧 부족)로 「Credit balance is too low」가 나 검증이 멈췄다. 키로 돌려야 하면 SPEC_CHECK_KEEP_API_KEY=1.
    if os.environ.get("SPEC_CHECK_KEEP_API_KEY") != "1":
        for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
            env.pop(k, None)
    return env


# change 보드 약속 v1.3 「계획 검토」 표시 줄 — new-change.sh PLAN_REVIEW_LINE · 수집기 textutil.PLAN_REVIEW_LINE 과 글자 그대로 같아야 한다
PLAN_REVIEW_LINE = "- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)"


def board_tool(name):
    """change 보드의 tools/<name> — CHANGEBOARD_ROOT(_env.sh 가 정함). 없으면 None(그 확인은 건너뜀)."""
    p = os.path.join(os.environ.get("CHANGEBOARD_ROOT") or "", "tools", name)
    return p if os.path.isfile(p) else None


def ask_board(args):
    """보드 도구를 부른다 → (끝 코드, 표준 출력). 부르지 못하면 (None, 까닭)."""
    try:
        r = subprocess.run([sys.executable] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        return r.returncode, r.stdout if r.returncode in (0, 3) else (r.stderr or r.stdout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, type(e).__name__


def principle_rows(text, brief):
    """verify 글의 「## C. 컨스티튜션」 표 → ({번호: (판정, 까닭이 적힌 곳)}, 빠지거나 모르는 판정의 번호). 칸의 고정 낱말만 읽는다."""
    m = re.search(r"(?ms)^## C\. 컨스티튜션\s*$(.*?)(?=^## |\Z)", text)
    got = {}
    for l in (m.group(1).splitlines() if m else []):
        cells = [c.strip().strip("*`") for c in l.strip().strip("|").split("|")]
        if l.strip().startswith("|") and len(cells) >= 4 and cells[0].split(" ")[0] in brief["ids"] and cells[1] in MARKS:
            got[cells[0].split(" ")[0]] = (cells[1], cells[-1])
    return got, [i for i in brief["ids"] if i not in got]


def docs_hash(cdir):
    """proposal · design · specs 델타의 지문(계획 검토 표시 줄은 빼고) — review-request.sh 가 같은 방법으로 다시 재서 검증 뒤 바뀌었는지 본다."""
    import hashlib
    h = hashlib.sha256()
    files = [os.path.join(cdir, "proposal.md"), os.path.join(cdir, "design.md")]
    for root, _, names in os.walk(os.path.join(cdir, "specs")):
        files += [os.path.join(root, n) for n in names if n.endswith(".md")]
    for f in sorted(files):
        if not os.path.isfile(f):
            continue
        t = open(f, encoding="utf-8").read()
        t = "\n".join(l for l in t.split("\n") if l.strip() != PLAN_REVIEW_LINE)
        h.update(os.path.relpath(f, cdir).encode() + b"\0" + t.encode() + b"\0")
    return h.hexdigest()[:16]


def hold(proposal):
    """proposal.md 「## 요청」 절의 「- 받은 때:」 줄 바로 아래에 계획 검토 표시 줄을 넣는다. 넣었으면 True, 이미 있으면 False."""
    lines = open(proposal, encoding="utf-8").read().split("\n")
    if any(l.strip() == PLAN_REVIEW_LINE for l in lines):
        return False
    at = next((i for i, l in enumerate(lines) if l.strip().startswith("- 받은 때:")), None)
    if at is None:   # 받은 때 줄이 없으면 「## 요청」 머리 바로 아래
        at = next((i for i, l in enumerate(lines) if l.strip() == "## 요청"), 0)
    lines.insert(at + 1, PLAN_REVIEW_LINE)
    open(proposal, "w", encoding="utf-8").write("\n".join(lines))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cdir")
    ap.add_argument("--stage", choices=("spec", "all"))
    ap.add_argument("--model", default=os.environ.get("SPEC_CHECK_MODEL", "opus"))
    ap.add_argument("--timeout-min", type=int, default=int(os.environ.get("SPEC_CHECK_TIMEOUT_MIN", "25")))
    ap.add_argument("--dry", action="store_true", help="프롬프트만 찍는다")
    ap.add_argument("--no-hold", action="store_true", help="고칠 것 · 물을 것이 있어도 계획 검토 표시 줄을 넣지 않는다(이미 구현 · 검수 중인 change 를 돌아볼 때)")
    ap.add_argument("--hold", action="store_true", help="채팅으로 받은 change 라도 표시 줄을 넣는다")
    a = ap.parse_args()

    cdir = os.path.realpath(a.cdir).replace(os.sep, "/")
    m = re.match(r"^(.*)/openspec/changes/([^/]+)$", cdir)
    if not m or "/archive/" in cdir:
        die("openspec/changes/<이름> 폴더가 아님(archive 제외): %s" % cdir)
    repo, name = m.group(1), m.group(2)
    if not os.path.isfile(os.path.join(cdir, "proposal.md")):
        die("proposal.md 없음: %s" % cdir)
    design = os.path.join(cdir, "design.md")
    has_design = os.path.isfile(design) and len(open(design, encoding="utf-8").read().strip()) > 200
    stage = a.stage or ("all" if has_design else "spec")
    if stage == "all" and not has_design:
        die("design.md 가 없거나 비었음 — --stage spec 으로 먼저")

    specs_dir = os.path.join(repo, "openspec", "specs")
    nspecs = len([d for d in os.listdir(specs_dir) if os.path.isdir(os.path.join(specs_dir, d))]) if os.path.isdir(specs_dir) else 0
    ch_dir = os.path.join(repo, "openspec", "changes")
    others = sorted(d for d in os.listdir(ch_dir) if d not in ("archive", name) and os.path.isdir(os.path.join(ch_dir, d)))
    rel = os.path.relpath(cdir, repo)
    date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    brief, stories = {"ids": []}, False
    tool = board_tool("constitution.py")
    if tool:
        code, out = ask_board([tool, "brief", cdir])
        if code != 0:
            die("컨스티튜션을 읽지 못함: %s" % out.strip()[-300:], 1)
        got = json.loads(out)
        stories = bool(got.get("stories"))
        if got.get("ids"):
            brief = got
            if got.get("problems"):
                print("알림: 컨스티튜션의 꼴 — " + " · ".join(got["problems"]), file=sys.stderr)
    if stories:
        code, out = ask_board([board_tool("spec.py"), "check", cdir])
        if code != 0:
            die("스펙의 꼴부터 고칠 것(검증은 아직 돌리지 않음):\n" + out.strip(), 3 if code == 3 else 1)
    con = bool(brief["ids"])
    prompt = PROMPT.format(constitution_src=("아래 컨스티튜션, 그리고 " if con else ""), constitution=(CONSTITUTION.format(text=brief["text"]) if con else ""),
                           constitution_table=(CONSTITUTION_TABLE.format(ids=" · ".join(brief["ids"])) if con else ""), stories=(STORIES if stories else ""),
                           cdir=rel, nspecs=nspecs, others=(", ".join(others) or "없음"), principles=ADDED_PRINCIPLES,
                           stage_name=("A+B" if stage == "all" else "A"), stage_b=(STAGE_B if stage == "all" else ""),
                           stage_b_table=(STAGE_B_TABLE if stage == "all" else ""), name=name, date=date)
    if a.dry:
        print(prompt)
        return 0

    claude = os.environ.get("SPEC_CHECK_CLAUDE") or shutil.which("claude") or "claude"
    tools = ["Read", "Grep", "Glob"]
    args = [claude, "-p", "--model", a.model, "--restricted", "--tools", ",".join(tools), "--permission-mode", "dontAsk",
            "--strict-mcp-config", "--no-session-persistence", "--output-format", "json", "--allowedTools"] + tools
    t0 = time.time()
    print("검증 중 — %s · 단계 %s · 모델 %s (몇 분 걸림)" % (name, stage, a.model), file=sys.stderr)
    try:
        r = subprocess.run(args, input=prompt, cwd=repo, env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=a.timeout_min * 60)
    except subprocess.TimeoutExpired:
        die("검증 시간 초과(%d분)" % a.timeout_min, 1)
    out = (r.stdout or "").strip()
    try:
        j = json.loads(out.splitlines()[-1]) if out else {}
    except ValueError:
        j = {}
    text = (j.get("result") or "").strip()
    if r.returncode != 0 or not text or j.get("is_error"):
        die("검증 실행 실패(코드 %s): %s" % (r.returncode, (r.stderr or out)[-600:]), 1)
    # 앞에 붙은 설명이 있으면 「# 검증」부터
    i = text.find("# 검증")
    if i > 0:
        text = text[i:]
    last = [l.strip() for l in text.splitlines() if l.strip()][-1] if text else ""
    mm = re.match(r"^판정:\s*(통과|고칠 것\s*(\d+)(?:\s*·\s*물을 것\s*(\d+))?)\s*$", last)
    if not mm:
        die("검증 결과의 마지막 줄이 「판정: …」 꼴이 아님 — 다시 돌리세요:\n" + text[-800:], 1)
    fix_n, ask_n = int(mm.group(2) or 0), int(mm.group(3) or 0)
    note = ""
    if con:
        rows, lack = principle_rows(text, brief)
        if lack:
            die("원칙 판정이 빠짐(%s) — 다시 돌리세요" % ", ".join(lack), 1)
        off = [i for i in brief["ids"] if rows[i][0] == "어긋남"]
        bare = [i for i in off if i in brief["confirmed"] and rows[i][1] in ("", "-", "없음")]
        note = " · 원칙 %d개%s" % (len(rows), " · 어긋남 " + ", ".join(i + ("" if i in brief["confirmed"] else "(초안)") for i in off) if off else "")
        if len(bare) > fix_n:      # 까닭 없이 어긋난 확정 원칙이 있는데 판정에 세지 않았으면 도구가 센다
            fix_n = len(bare)
            text = text.rstrip()[:-len(last)] + "까닭 없이 어긋난 확정 원칙: %s\n\n판정: 고칠 것 %d · 물을 것 %d" % (", ".join(bare), fix_n, ask_n)
    passed = fix_n == 0 and ask_n == 0
    took = round(time.time() - t0)
    footer = "\n\n<!-- spec-check · %s · 단계 %s · 모델 %s · %d초 · docs=%s · 이 파일은 spec-check.py 가 씀 — 손으로 판정을 바꾸지 않는다 -->\n" % (
        date, stage, a.model, took, docs_hash(cdir))
    with open(os.path.join(cdir, "verify.md"), "w", encoding="utf-8") as f:
        f.write(text.rstrip() + footer)
    verdict = "통과" if passed else "고칠 것 %d · 물을 것 %d" % (fix_n, ask_n)
    held = False
    # 계획 검토(스펙 · 설계 먼저 승인)는 요청 때 「스펙 · 설계를 먼저 검토」를 체크한 change(표시 줄이 이미 있음)만이다.
    # 그 밖의 change(채팅 · 대시보드 기본 · PO 요청)는 곧바로 구현하는 길 — 지적이 나와도 표시 줄을 넣지 않는다(멈추게 하지 않음).
    # 고칠 것은 구현자가 고치고, 물을 것은 오케스트레이터가 사용자에게 묻는다. --hold 로만 억지로 넣는다.
    plan = any(l.strip() == PLAN_REVIEW_LINE for l in open(os.path.join(cdir, "proposal.md"), encoding="utf-8").read().split("\n"))
    if not passed and a.hold and not a.no_hold:
        held = hold(os.path.join(cdir, "proposal.md"))
        verdict += " → 계획 검토로 멈춤(--hold)" + ("" if held else "(표시 줄 이미 있음)")
    elif not passed and plan:
        verdict += " → 계획 검토 change — 세 승인(proposal · spec · design) 전에는 구현하지 않음"
    elif not passed:
        verdict += " → 곧바로 구현하는 change — 계획 검토 없이: 고칠 것은 구현자가 고치고, 물을 것은 오케스트레이터가 사용자에게"
    rec = os.path.join(cdir, "record.md")
    line = "- 검증 · %s · 단계 %s · %s (verify.md)\n" % (date, "A+B" if stage == "all" else "A", verdict + note)
    body = open(rec, encoding="utf-8").read() if os.path.isfile(rec) else "# 기록\n"
    with open(rec, "w", encoding="utf-8") as f:
        f.write(body.rstrip("\n") + "\n" + line)
    print("%s — %s (%d초) → %s" % (name, verdict + note, took, os.path.join(cdir, "verify.md")))
    return 0 if passed else 3


if __name__ == "__main__":
    sys.exit(main())
