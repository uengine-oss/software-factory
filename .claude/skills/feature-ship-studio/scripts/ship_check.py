#!/usr/bin/env python3
"""Checks that a feature filled every box: plan, tests, regression, spec, videos, tutorial, product page, changelog, memory.

    python3 ship_check.py <ship.json> [--run]

ship.json format: ../references/ship-manifest.md. --run also runs tests.run (in the feature repo) and reports pass/fail.
Exit code 0 only when no box is ✗. A box given {"skip": "reason"} is reported as skipped, not failed.
"""
import json
import os
import re
import subprocess
import sys

OK, PART, BAD, SKIP = "✅", "◐", "✗", "—"
rows = []


def add(box, state, what):
    rows.append((box, state, what))


def path(base, p):
    if not p:
        return None
    return p if os.path.isabs(p) else os.path.join(base or "", p)


def read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def hangul_ratio(text):
    # letters only, ignoring code blocks and inline code, which keep their original identifiers
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)
    ko = len(re.findall(r"[가-힣]", text))
    en = len(re.findall(r"[A-Za-z]", text))
    return ko / max(1, ko + en)


def skipped(box, cfg):
    if isinstance(cfg, dict) and cfg.get("skip"):
        add(box, SKIP, f"skip: {cfg['skip']}")
        return True
    return False


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    m = json.load(open(args[0], encoding="utf-8"))
    repo = m.get("repo")

    # 1 plan
    plan = path(repo, m.get("plan"))
    add("plan", OK if plan and os.path.exists(plan) else BAD, plan or "plan 이 비어 있음")

    # 2-3 tests
    t = m.get("tests") or {}
    if not skipped("tests", t):
        # unit · e2e 한쪽만 {"skip": "이유"} 일 수 있다(판단 로직이 없는 화면 고침 등) — 나머지 쪽 파일만 본다.
        files = [f for k in ("unit", "e2e") if isinstance(t.get(k), list) for f in t[k]]
        missing = [f for f in files if not os.path.exists(path(repo, f))]
        if not files:
            add("tests", BAD, "시험 파일이 없음")
        elif missing:
            add("tests", BAD, f"없는 파일: {', '.join(missing)}")
        else:
            add("tests", OK, f"{len(files)}개 파일")
        if "--run" in sys.argv and t.get("run"):
            r = subprocess.run(t["run"], shell=True, cwd=repo, capture_output=True, text=True, timeout=1800)
            out = r.stdout + r.stderr
            p = re.findall(r"^(?:#|ℹ) pass (\d+)", out, re.M)
            f = re.findall(r"^(?:#|ℹ) fail (\d+)", out, re.M)
            summary = f"pass {sum(map(int, p))} · fail {sum(map(int, f))}" if p else out.strip().splitlines()[-1:] or ["(출력 없음)"]
            add("tests:run", OK if r.returncode == 0 else BAD, summary if isinstance(summary, str) else summary[0])

    # 4 regression — "regression" 하나, 또는 "regressions": [{cases, runner, playwright, catalog, catalog_heading}, …]
    regs = m.get("regressions") or [m.get("regression") or {}]
    for g in regs:
        if skipped("regression", g):
            continue
        tag = "regression" if len(regs) == 1 else "regression:" + (g.get("catalog_heading") or "?")
        cases = path(repo, g.get("cases"))
        try:
            data = json.load(open(cases, encoding="utf-8")) if cases else None
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict):   # {"about": "…", "cases": [...]} 이나 {"boundary": [...], "pack": [...]} 처럼 묶음별 목록도 받는다
            data = data.get("cases") or [x for v in data.values() if isinstance(v, list) for x in v]
        if isinstance(data, list) and data:
            runner = read(path(repo, g.get("runner"))) or ""
            add(f"{tag}:cases", OK if os.path.basename(cases) in runner else PART,
                f"{len(data)}사례" + ("" if os.path.basename(cases) in runner else " (runner 가 이 파일을 읽지 않음)"))
        else:
            add(f"{tag}:cases", BAD, cases or "cases 가 비어 있음")
        pw = path(repo, g.get("playwright"))
        add(f"{tag}:playwright", OK if pw and os.path.exists(pw) else BAD, pw or "playwright 회귀 묶음이 비어 있음")
        cat = read(path(repo, g.get("catalog") or "e2e/README.md")) or ""
        head = g.get("catalog_heading")
        hit = head and re.search(r"^###? .*" + re.escape(head), cat, re.M)
        add(f"{tag}:catalog", OK if hit else BAD, f"e2e/README.md 의 '{head}' 절" + ("" if hit else " 없음"))

    # 5 spec — "spec" 하나, 또는 여러 기능을 한 번에 내보낼 때 "specs": [{spec_repo, id, change?}, …]
    specs = m.get("specs") or [m.get("spec") or {}]
    for s in specs:
        if skipped("spec", s):
            continue
        sid = s.get("id") or "?"
        tag = "spec" if len(specs) == 1 else f"spec:{sid}"
        root = s.get("spec_repo") or ""
        base = os.path.join(root, "openspec", "specs", sid)
        # change 모델: 스펙은 change 의 스펙 델타(openspec/changes/<이름>/specs/<id>/spec.md). Accept 뒤에는 archive 폴더로 옮겨지고
        # openspec/specs/<id>/spec.md 에 합쳐진다 — 셋 가운데 있는 곳을 본다.
        ch_dir = None
        if s.get("change"):
            ch_dir = os.path.join(root, s["change"])
            if not os.path.isdir(ch_dir):
                name = os.path.basename(s["change"].rstrip("/"))
                arch = os.path.join(root, "openspec", "changes", "archive")
                hits = sorted(d for d in (os.listdir(arch) if os.path.isdir(arch) else []) if d.endswith("-" + name))
                if hits:
                    ch_dir = os.path.join(arch, hits[-1])
        delta = os.path.join(ch_dir, "specs", sid, "spec.md") if ch_dir else None
        is_delta = bool(delta and os.path.exists(delta))
        spec_path = delta if is_delta else os.path.join(base, "spec.md")
        spec = read(spec_path)
        if spec is None:
            add(tag, BAD, spec_path + " 없음")
        else:
            if is_delta:
                need = {"## ADDED/MODIFIED Requirements": bool(re.search(r"^## (ADDED|MODIFIED) Requirements", spec, re.M))}
            else:
                need = {"## Purpose": "## Purpose" in spec}
            need.update({"### Requirement:": "### Requirement:" in spec,
                         "#### Scenario:": "#### Scenario:" in spec, "WHEN/THEN": "WHEN" in spec and "THEN" in spec})
            ratio = hangul_ratio(spec)
            lack = [k for k, v in need.items() if not v]
            reqs = spec.count("### Requirement:")
            scen = spec.count("#### Scenario:")
            state = OK if not lack and ratio >= 0.6 else (PART if not lack else BAD)
            add(tag, state, ("스펙 델타 · " if is_delta else "") + f"Requirement {reqs} · Scenario {scen} · 한글 {ratio:.0%}"
                + (f" · 빠짐: {', '.join(lack)}" if lack else "") + (" · 한국어 규칙(config.yaml) 확인" if ratio < 0.6 else ""))
        # 시험 증거: 저장소 e2e/(README.md · results/) — 옛 꼴(openspec/specs/<id>/e2e/)도 본다
        found = None
        for e2e in (os.path.join(root, "e2e"), os.path.join(base, "e2e")):
            res = os.path.join(e2e, "results")
            has_readme = os.path.exists(os.path.join(e2e, "README.md"))
            has_res = os.path.isdir(res) and any(os.scandir(res))
            if found is None or (has_readme and has_res):
                found = (has_readme, has_res)
            if has_readme and has_res:
                break
        has_readme, has_res = found
        add(f"{tag}:e2e", OK if has_readme and has_res else (PART if has_readme or has_res else BAD),
            f"README {'있음' if has_readme else '없음'} · results {'있음' if has_res else '없음'}")
        if s.get("change"):
            ok = bool(ch_dir and os.path.exists(os.path.join(ch_dir, "proposal.md")))
            add(f"{tag}:change", OK if ok else BAD, ch_dir or s["change"])

    # 6 videos — 칸 전체를 {"skip": "이유"} 로 둘 수 있다(화면 검토 회차처럼 기능 영상이 없을 때).
    vids = m.get("videos") or []
    if skipped("videos", vids):
        vids = None
    catalog_text = read(path(repo, ((m.get("regressions") or [m.get("regression") or {}])[0]).get("catalog") or "e2e/README.md")) or ""
    if vids is not None and not vids:
        add("videos", BAD, "영상이 없음")
    for v in vids or []:
        if skipped(f"video:{v.get('slug')}", v):
            continue
        d = os.path.join(v.get("demo") or "", v["slug"])
        mp4 = os.path.join(d, "out", f"{v['slug']}-{v.get('lang', 'ko')}.mp4")
        tl = read(os.path.join(d, "out", "timeline.json"))
        final = tl is not None and not json.loads(tl).get("estimate")
        yt = read(os.path.join(d, "youtube.json"))
        vid = v.get("youtube") or (json.loads(yt)["id"] if yt else None)
        notes = read(os.path.join(d, "NOTES.md")) or ""
        probs = []
        if not os.path.exists(mp4):
            probs.append("mp4 없음")
        elif not final:
            probs.append("무음 초안(--estimate)뿐")
        if not notes:
            probs.append("NOTES.md 없음")
        if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            probs.append("유튜브 ID 없음")
        else:
            if vid not in notes:
                probs.append("NOTES 에 ID 없음")
            if vid not in catalog_text:
                probs.append("회귀 카탈로그에 ID 없음")
        add(f"video:{v['slug']}", OK if not probs else (PART if os.path.exists(mp4) else BAD),
            " · ".join(([f"https://youtu.be/{vid}"] if vid else []) + probs) or "최종본·NOTES·ID·카탈로그")

    # 7 tutorial
    tu = m.get("tutorial") or {}
    site = tu.get("site")
    if not skipped("tutorial", tu):
        # tutorial site layout: tools/<docs>/{build.py, src/, videos.json} → docs/<out>/<chapter>.html
        # e.g. "docs": "myproduct-docs", "out": "myproduct". Change this block if your site is shaped differently.
        docs = os.path.join(site or "", "tools", tu.get("docs") or "tutorial-docs")
        out = tu.get("out") or "tutorial"
        chapters = tu.get("chapters") or [tu.get("chapter") or "?"]
        # 여러 교재가 상위 build.py 하나를 쓰는 구조도 본다 ("docs": "courses/<course>")
        build = read(os.path.join(docs, "build.py")) or read(os.path.join(os.path.dirname(docs), "build.py")) or ""
        vj = json.loads(read(os.path.join(docs, "videos.json")) or "{}")
        sitemap = read(os.path.join(site or "", "sitemap.xml")) or ""
        no_video = set(tu.get("no_video") or [])   # chapters without a video of their own (e.g. the index)
        for ch in chapters:
            md = read(os.path.join(docs, "src", f"{ch}.md"))
            probs = []
            if md is None:
                probs.append(f"src/{ch}.md 없음")
            else:
                lines = [x for x in md.splitlines() if x.strip()]
                if not lines or not lines[0].startswith("# "):
                    probs.append("첫 줄이 '# 제목' 아님")
                if len(lines) < 2 or not lines[1].startswith("> "):
                    probs.append("요약 '> ' 없음")
                if ch not in no_video and 'class="steps"' not in md:
                    probs.append("따라 하기 steps 없음")
                if ch not in no_video and 'class="answer"' not in md:
                    probs.append("확인 문제 없음")
            if f'("{ch}",' not in build:
                probs.append("CHAPTERS 에 없음")
            page = "index.html" if ch == "index" else f"{ch}.html"
            if not os.path.exists(os.path.join(site or "", "docs", out, page)):
                probs.append("빌드된 html 없음")
            if ch not in no_video and ch not in vj:
                probs.append("videos.json 에 영상 없음")
            if f"docs/{out}/{'' if ch == 'index' else page}" not in sitemap:
                probs.append("sitemap 에 없음")
            add(f"tutorial:{ch}", OK if not probs else (PART if md else BAD), ", ".join(probs) or "장·목차·영상·sitemap")
            en = tu.get("english")
            if en and not skipped(f"tutorial:en:{ch}", en):
                ok = os.path.exists(os.path.join(docs, "src-en", f"{ch}.md")) and os.path.exists(os.path.join(site, "en", "docs", out, page))
                add(f"tutorial:en:{ch}", OK if ok else BAD, "src-en·빌드" + ("" if ok else " 없음"))

    # 8 product page
    pp = m.get("product_page") or {}
    if not skipped("product_page", pp):
        rel = pp.get("file")
        page = read(os.path.join(site or "", rel)) if rel else ""
        page = page or ""
        def vid_of(x):   # the manifest's id, else what the demo upload wrote (<demo>/<slug>/youtube.json)
            y = read(os.path.join(x.get("demo") or "", x.get("slug") or "", "youtube.json"))
            return x.get("youtube") or (json.loads(y)["id"] if y else None)
        ids = pp.get("video_ids") or [i for i in (vid_of(x) for x in (vids or []) if not x.get("skip")) if i]
        if not rel:
            add("product_page", BAD, "product_page.file 이 비어 있음 (예: contents/<product-page>.html)")
        elif not page:
            add("product_page", BAD, f"{rel} 를 읽지 못함 (tutorial.site 확인)")
        elif not ids:
            add("product_page", BAD, "넣을 영상 ID 가 없음")
        for i in ids:
            g_ok, l_ok = f'data-yt="{i}"' in page, f'href="#v-{i}"' in page
            add(f"product_page:{i}", OK if g_ok and l_ok else (PART if g_ok or l_ok else BAD),
                f"갤러리 {'있음' if g_ok else '없음'} · 기능 카드 링크 {'있음' if l_ok else '없음'}")
            if pp.get("english") and not skipped(f"product_page:en:{i}", pp["english"]):
                en = read(os.path.join(site or "", "en", rel)) or ""
                # the English page swaps a Korean video for its English re-recording ("en_videos_map", default tools/en-videos.json, "en_id")
                enmap = json.loads(read(os.path.join(site or "", pp.get("en_videos_map") or os.path.join("tools", "en-videos.json"))) or "{}")
                j = (pp["english"].get(i) if isinstance(pp["english"], dict) else None) or (enmap.get(i) or {}).get("en_id") or i
                ok = bool(j) and f'data-yt="{j}"' in en
                add(f"product_page:en:{j}", OK if ok else BAD, "영문 페이지 갤러리에 " + ("있음" if ok else "없음") + (f" (한국어 {i} → 영어 {j})" if j != i else ""))

    # 9 changelog, memory — changelog 도 {"skip": "이유"} 로 둘 수 있다(CHANGELOG 가 없는 저장소).
    if not skipped("changelog", m.get("changelog")):
        cl = read(path(repo, m.get("changelog") or "CHANGELOG.md")) or ""
        unrel = cl.split("## [Unreleased]", 1)[1].split("\n## [", 1)[0] if "## [Unreleased]" in cl else ""
        keys = [k for k in [m.get("feature"), (m.get("spec") or {}).get("id"), (m.get("changelog_key"))] + [x.get("id") for x in (m.get("specs") or [])] if k]
        add("changelog", OK if unrel and any(k in unrel for k in keys) else BAD,
            "[Unreleased] 에 " + ("있음" if unrel and any(k in unrel for k in keys) else f"{'/'.join(keys)} 없음 (changelog_key 로 찾을 낱말 지정 가능)"))
    mem = m.get("memory")
    if mem:
        idx = read(os.path.join(os.path.dirname(mem), "MEMORY.md")) or ""
        ok = os.path.exists(mem) and os.path.basename(mem) in idx
        add("memory", OK if ok else BAD, os.path.basename(mem) + ("" if ok else " 파일 또는 MEMORY.md 줄 없음"))
    else:
        add("memory", BAD, "memory 가 비어 있음")

    w = max(len(r[0]) for r in rows)
    for box, state, what in rows:
        print(f"{state} {box.ljust(w)}  {what}")
    bad = sum(1 for r in rows if r[1] == BAD)
    part = sum(1 for r in rows if r[1] == PART)
    print(f"\n{len(rows)}칸 · ✗ {bad} · ◐ {part}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
