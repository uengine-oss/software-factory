# -*- coding: utf-8 -*-
"""덱 슬라이드/단계 캡처 — python3 shot.py [c1:2 c4:5 ...]  (인자 없으면 전 개념면 마지막 단계)"""
import sys, os, json
from playwright.sync_api import sync_playwright
os.makedirs("shots", exist_ok=True)
args = sys.argv[1:]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
    pg.goto("file://" + os.path.abspath("deck.html") + "#rec")
    pg.wait_for_timeout(800)
    meta = pg.evaluate("window.deck.meta")
    idx = {m["id"]: i for i, m in enumerate(meta)}
    todo = []
    if args:
        for a in args:
            sid, _, st = a.partition(":")
            todo.append((sid, int(st or 1)))
    else:
        todo = [(m["id"], m["stages"]) for m in meta if m["kind"] == "concept"]
    for sid, st in todo:
        pg.evaluate(f"deck.goto({idx[sid]},{st})")
        pg.wait_for_timeout(900)
        pg.screenshot(path=f"shots/{sid}_{st}.png")
        print(f"  ✓ shots/{sid}_{st}.png")
    b.close()
