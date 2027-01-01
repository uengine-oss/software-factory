// 공장 음성 — 서비스 워커. 페이지 껍데기만 캐시한다(api/ 는 늘 네트워크로).
const CACHE = "factory-voice-v1"; // 껍데기가 바뀌면 숫자를 올린다
const SHELL = ["./", "index.html", "app.js", "attachments.js", "attachmark.js", "render.js", "stage.js", "focus.js", "media.js", "remote.js", "review.js", "marks.js", "still.js", "desktop.js", "dictation.js", "waitcue.js", "talkcards.js", "screenreport.js", "pictures.js", "tvtalk.js", "persona.js", "boardview.js", "boardpanel.js", "dashframe.js", "boardcollapse.js", "briefing.js",
  "style.css", "stage.css", "media.css", "remote.css", "review.css", "desktop.css", "dictation.css", "waitcue.css", "talkcards.css", "persona.css", "boardview.css", "boardpanel.css", "boardcollapse.css", "briefing.css",
  "vendor/pipecat.js", "vendor/md.js", "manifest.webmanifest", "icon.svg", "icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.includes("/api/")) return;
  // 네트워크 먼저, 안 되면 캐시(앞단이 꺼져 있어도 껍데기는 열린다)
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        const copy = r.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy)).catch(() => {});
        return r;
      })
      .catch(() => caches.match(e.request)),
  );
});
