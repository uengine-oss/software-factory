#!/usr/bin/env python3
"""컨스티튜션 도구 — 저장소마다 모든 변경이 지키는 원칙을 보고, 검증에 넘기고, 확정한 초안을 그 저장소의 change 로 옮긴다.

    constitution.py list                                    저장소마다 상태 · 버전 · 원칙 수 · 꼴 문제
    constitution.py check <약칭 | 파일>                       꼴을 본다. 고칠 것이 있으면 끝 코드 3
    constitution.py brief <change 폴더>                      검증(spec-check)이 쓸 것을 JSON 으로 찍는다(없으면 {"state": "없음"})
    constitution.py install <약칭> --into <작업 트리> [--confirmed YYYY-MM-DD] [--stories]
                                                            보드의 초안을 그 작업 트리의 openspec/constitution.md 로 옮긴다(커밋은 하지 않음)
        --confirmed  PO 가 확정한 날. 0.x 이면 1.0.0 으로 올리고 이력에 한 줄을 더한다. 없으면 초안 그대로 옮긴다
        --stories    스펙 양식도 Spec Kit 꼴로 바꾼다: 지금 쓰는 schema 를 <이름>-stories 로 복사해 specs 부분만 바꾼다(옛 schema 는 남긴다)

원칙의 원천은 저장소의 파일이다. 그 저장소의 기본 가지에 들어가면 보드의 constitutions/<약칭>.md 는 더 읽지 않는다.
install 은 다른 저장소와 기본 가지에는 쓰지 않는다: 그 저장소에 change 를 만들고, 그 작업 트리에 옮긴 뒤, 평소처럼 검수를 받아 병합한다."""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "collector"))
from changeboard import constitution as con, gitlocal, specmerge as sm  # noqa: E402

STORIES = os.path.join(ROOT, "openspec", "schemas", "spec-driven-stories")
SPECS_PART = re.compile(r"(?ms)^  - id: specs\n.*?(?=^  - id: |^apply:|\Z)")
SCHEMA_LINE = re.compile(r"(?m)^schema:[ \t]*([\w.-]+)[ \t]*$")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def confirm(text, day):
    """초안 글 → 확정한 글. 0.x 는 1.0.0 으로, 그 밖은 버전을 그대로 두고 날짜만."""
    c = con.parse(text)
    new = "1.0.0" if c["version"].startswith("0.") else c["version"]
    text = re.sub(r"(?m)^- \*\*버전\*\*:.*$", "- **버전**: " + new, text, count=1)
    text = re.sub(r"(?m)^- \*\*확정한 날\*\*:.*$", "- **확정한 날**: " + day, text, count=1)
    text = re.sub(r"(?m)^- \*\*고친 날\*\*:.*$", "- **고친 날**: " + day, text, count=1)
    if new != c["version"]:
        text = re.sub(r"(?m)^(\|[ :|-]*-[ :|-]*\|)[ \t]*$(?=\n\| \d)", lambda m: m.group(1) + "\n| %s | %s | 확정 | PO 가 초안을 읽고 확정함 |" % (new, day), text, count=1)
    return text


def stories(tree):
    """작업 트리의 스펙 양식을 Spec Kit 꼴로. → 한 일 글."""
    cfg = os.path.join(tree, "openspec", "config.yaml")
    text = read(cfg)
    m = SCHEMA_LINE.search(text)
    if not m:
        raise ValueError("openspec/config.yaml 에 schema 줄이 없음")
    old = m.group(1)
    if old.endswith("-stories"):
        return "스펙 양식은 이미 Spec Kit 꼴(%s)" % old
    new, src = old + "-stories", os.path.join(tree, "openspec", "schemas", old)
    dst = os.path.join(tree, "openspec", "schemas", new)
    if os.path.exists(dst):
        raise ValueError("이미 있음: openspec/schemas/%s" % new)
    ours = SPECS_PART.search(read(os.path.join(STORIES, "schema.yaml"))).group(0).replace("`tools/spec.py", "change 보드의 `tools/spec.py")
    if os.path.isdir(src):
        body = read(os.path.join(src, "schema.yaml"))
        if not SPECS_PART.search(body):
            raise ValueError("openspec/schemas/%s 에 specs 부분이 없음" % old)
        shutil.copytree(src, dst)
    elif old == "spec-driven":       # openspec 에 들어 있는 기본 schema — 보드의 것이 그 복사본이다
        shutil.copytree(STORIES, dst)
        body = read(os.path.join(dst, "schema.yaml"))
    else:
        raise ValueError("openspec/schemas/%s 를 찾지 못함" % old)
    body = re.sub(r"(?m)^name:.*$", "name: " + new, SPECS_PART.sub(lambda _: ours, body), count=1)
    write(os.path.join(dst, "schema.yaml"), body)
    shutil.copy(os.path.join(STORIES, "templates", "spec.md"), os.path.join(dst, "templates", "spec.md"))
    write(cfg, text[:m.start(1)] + new + text[m.end(1):])
    note = "스펙 양식: %s → %s" % (old, new)
    if re.search(r"(?m)^  specs:", text):
        note += "\n  읽고 고칠 것: openspec/config.yaml 의 rules.specs 가 옛 꼴(Requirement · SHALL)을 말하면 새 양식에 맞춘다"
    return note


def install(short, tree, day, with_stories, repos, drafts=None):
    draft = os.path.join(drafts or con.DRAFTS, short + ".md")
    if short == "board":
        raise ValueError("보드의 컨스티튜션은 이 저장소의 openspec/constitution.md 에 있음 — 이 저장소의 change 로 고친다")
    if not os.path.isfile(draft):
        raise ValueError("초안이 없음: " + draft)
    tree = os.path.realpath(gitlocal.git(["rev-parse", "--show-toplevel"], tree).strip())
    got = con.short_for(tree, repos)
    if got != short:
        raise ValueError("%s 의 작업 트리가 아님(%s): %s" % (short, got or "모르는 저장소", tree))
    branch = gitlocal.git(["branch", "--show-current"], tree).strip()
    if branch in ("", "main", "master"):
        raise ValueError("기본 가지에는 쓰지 않음(%s) — change 의 작업 트리에서 부른다" % (branch or "가지 없음"))
    dst = os.path.join(tree, con.FILE)
    if os.path.exists(dst):
        raise ValueError("이미 있음: %s — 그 파일을 고친다" % dst)
    text = read(draft)
    text = confirm(text, day) if day else text
    bad = con.parse(text)["problems"]
    if bad:
        raise ValueError("꼴 문제: " + " · ".join(bad))
    did = stories(tree) if with_stories else None      # 양식이 막히면 원칙도 쓰지 않는다
    write(dst, text)
    c = con.parse(text)
    print("옮김: %s (%s %s · 원칙 %d개)" % (dst, con.ST_CONFIRMED if c["confirmed"] else con.ST_DRAFT, c["version"], len(c["principles"])))
    if c["base"]:
        b = con.load(c["base"], repos, drafts=drafts)
        if day and (not b or not b["confirmed"]):
            print("  바탕 「%s」 은 아직 초안 — 이어받은 원칙은 알리기만 한다" % c["base"])
    if did:
        print(did)
    print("커밋하지 않음. 이 change 의 검수 요청으로 병합하면 보드의 초안은 더 읽지 않는다.")


def brief(cdir, repos, drafts=None):
    m = re.match(r"^(.*)/openspec/changes/([^/]+)$", os.path.realpath(cdir).replace(os.sep, "/"))
    if not m:
        raise ValueError("change 폴더가 아님: " + cdir)
    tree = m.group(1)
    c = con.load(con.short_for(tree, repos) or "-", repos, tree, drafts)
    specs = os.path.join(cdir, "specs")
    files = [os.path.join(r, n) for r, _, ns in os.walk(specs) for n in ns if n == "spec.md"]
    out = {"state": con.ST_NONE, "stories": any(sm.is_story(read(p)) for p in files)}
    if c and c["principles"]:
        out.update(state=c["state"], version=c["version"], where=c["where"], text=con.for_prompt(c), problems=c["problems"],
                   ids=[p["id"] for p in c["principles"]], confirmed=[p["id"] for p in c["principles"] if p["confirmed"]])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("list", "check", "brief", "install"))
    ap.add_argument("target", nargs="?")
    ap.add_argument("--into")
    ap.add_argument("--confirmed")
    ap.add_argument("--stories", action="store_true")
    a = ap.parse_args(argv)
    repos = con.all_repos()
    if a.cmd == "list":
        for r in con.public(con.rows([dict(r, atlas=True) for r in repos])):      # 이 맥에서 보는 목록 — 시트에 싣지 않는 저장소도 보인다
            print("%-16s %s %s · 원칙 %d개%s%s" % (r["저장소"], r["상태"], r["버전"], len(json.loads(r["원칙"])),
                                             " · 바탕 " + r["바탕"] if r["바탕"] else "", " · 꼴 문제: " + r["꼴 문제"] if r["꼴 문제"] else ""))
        return 0
    if not a.target:
        ap.error("대상을 적는다")
    try:
        if a.cmd == "check":
            if os.path.isfile(a.target):
                bad = con.parse(read(a.target))["problems"]
            else:
                c = con.load(a.target, repos)
                bad = c["problems"] if c else ["컨스티튜션이 없음"]
            print("\n".join("고칠 것 · " + b for b in bad) or "꼴 확인 통과")
            return 3 if bad else 0
        if a.cmd == "brief":
            print(json.dumps(brief(a.target, repos), ensure_ascii=False))
            return 0
        if not a.into:
            ap.error("install <약칭> --into <작업 트리>")
        if a.confirmed:
            dt.date.fromisoformat(a.confirmed)
        install(a.target, a.into, a.confirmed, a.stories, repos)
        return 0
    except (ValueError, OSError, gitlocal.GitError) as e:
        print("하지 못함 — %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
