// 데스크톱 앱(voice/desktop — Electron · change voice-front-electron-shell-spike · 12-19)에서 열렸을 때만 쓰는 다리.
// 브라우저 · 휴대폰에는 window.aictoDesktop 이 없어 아무것도 바뀌지 않는다(유튜브 iframe · yt-dlp 장면 받기 · 새 탭 그대로).
// - 영상: 팝업의 iframe 자리 위에 앱의 보기(WebContentsView)를 겹쳐 유튜브 퍼가기를 띄운다. 시각 · 멈춤 · 펜 닿음은 앱이 알린다.
// - 판서: 판서를 켜면 앱이 그 순간 영상 화면을 찍어(webContents.capturePage) 정지 화면으로 깔고, 그 위에 지금의 판서 층으로 그린다.
// - 페이지: 앞단이 「페이지 열기」(open_link)를 보내면 새 탭 대신 화면 안 「페이지」 칸(앱의 보기)에 띄운다.
export const desk = window.aictoDesktop || null;

// 자리 따라가기 — el 의 화면 자리(CSS px)를 바뀔 때마다 send(rect) 로 알린다(숨으면 null). 매 그리기 틀마다 견주기만 한다(가벼움).
export class Follower {
  constructor(el, send) {
    this.el = el;
    this.send = send;
    this.on = false;
    this.last = "";
    this.loop = () => {
      if (!this.on) return;
      const r = this.el.getBoundingClientRect();
      const box = this.el.closest("[hidden]") ? null : r;
      // 둥근 모서리 — 자리 표시 자신(페이지 칸) 또는 그 틀(영상 — iframe 의 .video-frame)
      const radius = parseFloat(getComputedStyle(this.el).borderTopLeftRadius) || parseFloat(getComputedStyle(this.el.parentElement || this.el).borderTopLeftRadius) || 0;
      const key = !box || r.width < 2 || r.height < 2 ? "none" : [r.x, r.y, r.width, r.height, radius].map(Math.round).join(",");
      if (key !== this.last) {
        this.last = key;
        this.send(key === "none" ? null : { x: r.x, y: r.y, width: r.width, height: r.height, radius });
      }
      this.raf = requestAnimationFrame(this.loop);
    };
  }

  start() {
    if (this.on) return;
    this.on = true;
    this.last = "";
    this.loop();
  }

  stop() {
    this.on = false;
    cancelAnimationFrame(this.raf);
    this.last = "";
    this.send(null);
  }
}

// 유튜브 재생기와 말 주고받기 — review.js YTBridge 와 같은 모양(time · playing · cmd · pauseAt · state · ready · onchange)
export class DesktopBridge {
  constructor() {
    this.t = 0;
    this.at = 0;
    this.state = -1; // -1 시작 전 · 0 끝 · 1 재생 · 2 멈춤
    this.rate = 1;
    this.ready = false;
    this.waiters = [];
    this.onchange = null;
    this.last = null;
    desk.video.onState((s) => this.onState(s));
  }

  hello() {
    this.ready = false;
    this.t = 0;
    this.state = -1;
  }

  onState(s) {
    if (!s) return;
    this.last = s;
    this.ready = true;
    this.t = Number(s.t) || 0;
    this.at = performance.now();
    this.rate = Number(s.rate) || 1;
    this.setState(s.ended ? 0 : s.paused ? 2 : 1);
    if (this.onchange) this.onchange();
  }

  setState(s) {
    if (s === 1 && this.state !== 1) this.at = performance.now();
    this.state = s;
    this.waiters = this.waiters.filter((w) => !w(s));
  }

  time() {
    return this.state === 1 ? this.t + ((performance.now() - this.at) / 1000) * this.rate : this.t;
  }

  playing() { return this.state === 1 || this.state === 3; }

  cmd(func, args = []) {
    const f = { pauseVideo: "pause", playVideo: "play", seekTo: "seek" }[func];
    if (f) desk.video.cmd(f, args[0]).catch(() => {});
  }

  async pauseAt(timeout = 800) {
    if (!this.playing()) return this.time();
    const guess = this.time();
    this.cmd("pauseVideo");
    await new Promise((res) => {
      const timer = setTimeout(res, timeout);
      this.waiters.push((s) => { if (s === 2) { clearTimeout(timer); res(); return true; } return false; });
    });
    return this.state === 2 ? this.t : guess;
  }
}

// 영상 팝업의 보기 — iframe(#videoFrame) 자리를 따라간다. media.js VideoDialog 가 데스크톱이면 이것을 쓴다.
export class DesktopVideo {
  constructor(frame) {
    this.frame = frame;
    this.follow = new Follower(frame, (r) => desk.video.bounds(r));
    this.id = null;
  }

  open(id) {
    this.id = id;
    this.frame.src = "about:blank";
    this.frame.style.visibility = "hidden";
    this.follow.start();
    return desk.video.open(id).catch((e) => { this.error = String(e && e.message ? e.message : e); });
  }

  close() {
    this.id = null;
    this.follow.stop();
    this.frame.style.visibility = "";
    desk.video.close().catch(() => {});
  }
}

// 「페이지」 칸 — 앞단이 연 바깥 페이지(대시보드 · 문서)를 앱의 보기로. X-Frame-Options 로 막힌 페이지도 뜬다(iframe 이 아님).
export class PagePanel {
  constructor() {
    this.root = this.build();
    this.follow = new Follower(this.slot, (r) => desk.page.bounds(r));
    this.url = null;
    desk.page.onState((s) => this.onState(s));
    window.__page = this;
  }

  build() {
    const root = document.createElement("div");
    root.className = "page-dlg";
    root.id = "pageDlg";
    root.hidden = true;
    root.innerHTML = `<div class="page-box glass">
      <div class="page-bar"><span class="page-title" id="pageTitle"></span>
        <button type="button" class="vbtn" id="pageBack" title="뒤로">←</button>
        <button type="button" class="vbtn" id="pageReload" title="다시 불러오기">↻</button>
        <button type="button" class="vbtn" id="pageOut" title="브라우저로 열기">브라우저로</button>
        <button type="button" class="vbtn" id="pageClose" title="닫기" aria-label="페이지 닫기">✕</button></div>
      <div class="page-slot" id="pageSlot"></div></div>`;
    document.body.appendChild(root);
    this.slot = root.querySelector("#pageSlot");
    this.titleEl = root.querySelector("#pageTitle");
    root.querySelector("#pageBack").addEventListener("click", () => desk.page.nav("back"));
    root.querySelector("#pageReload").addEventListener("click", () => desk.page.nav("reload"));
    root.querySelector("#pageOut").addEventListener("click", () => desk.page.nav("external"));
    root.querySelector("#pageClose").addEventListener("click", () => this.close());
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !root.hidden) this.close(); });
    return root;
  }

  async open(url, label) {
    this.url = url;
    this.label = label || "";
    this.titleEl.textContent = (label ? label + " — " : "") + (() => { try { return new URL(url).host; } catch { return url; } })();
    this.root.hidden = false;
    document.body.classList.add("page-open");
    this.follow.start();
    try {
      await desk.page.open(url);
      return true;
    } catch (e) {
      this.close();
      return false;
    }
  }

  onState(s) {
    if (!s || this.root.hidden) return;
    if (s.failed) this.titleEl.textContent = `열지 못함 — ${s.failed}`;
    else if (s.title) this.titleEl.textContent = (this.label ? this.label + " — " : "") + s.title;
    this.state = s;
  }

  close() {
    this.follow.stop();
    this.root.hidden = true;
    document.body.classList.remove("page-open");
    desk.page.close().catch(() => {});
  }
}

let panel = null;
// media.js openLink 이 데스크톱이면 부른다 — 새 탭 대신 「페이지」 칸
export function openInPanel(url, label) {
  if (!desk) return Promise.resolve(false);
  if (!panel) panel = new PagePanel();
  return panel.open(url, label);
}

// 판서 정지 화면 — 앱이 찍은 그 순간의 영상 화면을 영상 자리(.video-frame)에 깔고(판서 층 아래), 이어 보기 때 걷는다
export function showStill(box, src) {
  let img = box.querySelector(".rv-still");
  if (!img) {
    img = document.createElement("img");
    img.className = "rv-still";
    img.alt = "판서할 장면(멈춘 영상 화면)";
    box.insertBefore(img, box.querySelector(".rv-ink"));
  }
  img.src = src;
  img.hidden = false;
  return img;
}

export function hideStill(box) {
  const img = box.querySelector(".rv-still");
  if (img) {
    img.hidden = true;
    img.removeAttribute("src");
  }
}

// html.aicto-desktop — preload 가 붙임(문서 쓰기 전). 화면 모양을 데스크톱에 맞출 때 CSS 가 본다.
if (desk) document.documentElement.classList.add("aicto-desktop");
