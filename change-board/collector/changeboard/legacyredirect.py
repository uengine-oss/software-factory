"""옛 대시보드 주소(예: /change-board/)를 새 주소(/factory/)로 넘기는 폴더를 쓴다(dashboard-factory-url).

배포 때 홈페이지 작업 트리의 옛 폴더를 비우고(아이콘만 남김) 다음 네 파일을 쓴다.
- index.html: 쿼리 · # 를 그대로 붙여 location.replace + meta refresh + 링크
- sw.js: 마지막 판 서비스 워커 — 설치 즉시 활성화, 스스로 등록을 풀고, 옛 `change-board-` 캐시를 지우고, 열린 창을 새 주소로 넘김
- manifest.webmanifest: 옛 주소로 설치된 앱이 열려도 넘김 페이지를 거쳐 새 주소로 가게
- (옛 아이콘 파일은 manifest 가 가리키므로 남긴다)
"""
import json
import os
import re

KEEP = re.compile(r"^(icon-.*\.png|apple-touch-icon\.png)$")
OLD_CACHE_PREFIX = "change-board-"

INDEX = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<title>소프트웨어 공장 — 주소가 바뀌었어요</title>
<meta name="robots" content="noindex,nofollow">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="manifest" href="manifest.webmanifest">
<meta http-equiv="refresh" content="1;url=__NEW__">
<script>location.replace(__NEW_JS__ + location.search + location.hash)</script>
</head><body>
<p>소프트웨어 공장 주소가 바뀌었어요. 자동으로 넘어가지 않으면 <a href="__NEW__">__NEW__</a> 를 누르세요.</p>
</body></html>
"""

SW = """// 옛 주소의 마지막 서비스 워커(dashboard-factory-url) — 스스로 등록을 풀고 새 주소로 넘긴다.
/* eslint-env serviceworker */
'use strict'
const NEW_BASE = __NEW_JS__
const OLD_PREFIX = __PREFIX_JS__
const OLD_BASE = new URL('./', self.location).pathname
self.addEventListener('install', () => { self.skipWaiting() })
self.addEventListener('activate', (e) => {
  e.waitUntil((async () => {
    try { for (const k of await caches.keys()) if (k.startsWith(OLD_PREFIX)) await caches.delete(k) } catch (x) { /* 없음 */ }
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
    try { await self.registration.unregister() } catch (x) { /* 없음 */ }
    for (const w of wins) {
      try {
        const u = new URL(w.url)
        if (u.origin !== self.location.origin || !u.pathname.startsWith(OLD_BASE)) continue
        await w.navigate(NEW_BASE + u.pathname.slice(OLD_BASE.length) + u.search + u.hash)
      } catch (x) { /* 못 넘기면 그 창은 넘김 페이지가 넘긴다 */ }
    }
  })())
})
// 가져오기는 가로채지 않는다 — 옛 껍데기를 더는 내주지 않는다.
"""


def _js(s):
    return json.dumps(s, ensure_ascii=False)


def write(out, new_base, name="소프트웨어 공장"):
    """out(옛 폴더)을 넘김 폴더로 만든다. new_base 는 '/factory/' 꼴."""
    old_base = "/%s/" % os.path.basename(os.path.normpath(out))
    os.makedirs(out, exist_ok=True)
    for f in sorted(os.listdir(out)):
        p = os.path.join(out, f)
        if os.path.isfile(p) and not KEEP.match(f):
            os.remove(p)
    def put(f, text):
        with open(os.path.join(out, f), "w", encoding="utf-8") as fh:
            fh.write(text)
    put("index.html", INDEX.replace("__NEW_JS__", _js(new_base)).replace("__NEW__", new_base))
    put("sw.js", SW.replace("__NEW_JS__", _js(new_base)).replace("__PREFIX_JS__", _js(OLD_CACHE_PREFIX)))
    icons = [{"src": f, "sizes": s, "type": "image/png", "purpose": p}
             for f, s, p in (("icon-192.png", "192x192", "any"), ("icon-512.png", "512x512", "any"),
                             ("icon-maskable-512.png", "512x512", "maskable")) if os.path.exists(os.path.join(out, f))]
    man = {"id": old_base, "name": name, "short_name": name, "lang": "ko", "start_url": old_base, "scope": old_base,
           "display": "standalone", "background_color": "#ffffff", "theme_color": "#ffffff", "icons": icons}
    put("manifest.webmanifest", json.dumps(man, ensure_ascii=False, indent=1) + "\n")
