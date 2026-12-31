// 영상 검토 — 팝업 영상 위 판서 · 시점 기억 · 검토 장면(앞단 voicefront/review.py 와 짝, change voice-front-video-review · 12-19)
// - 시점: YouTube IFrame API 의 postMessage 규약(listening → infoDelivery {currentTime, playerState} · command pauseVideo · playVideo)을
//   직접 쓴다. 공식 iframe_api.js 는 불러오지 않는다 — 접속 키가 든 이 페이지에 바깥 스크립트를 들이지 않으려고.
// - 판서: 영상 위 투명 캔버스. 펜 · 형광 · 화살표 · 동그라미 · 글자 · 되돌리기 · 지우기 · 색 다섯. 판서를 켜면 영상을 멈춘다.
//   마우스 · 펜 · 손가락(펜을 한 번 쓰면 그 뒤 손가락 닿음은 판서로 받지 않음 — 손바닥). 좌표는 영상 영역(틀 안 실제 영상 16:9) 기준
//   비율(왼쪽 위 0,0 · 오른쪽 아래 1,1)로 두어 창 크기 · 「크게」 · 회전이 바뀌어도 같은 자리에 다시 그린다.
// - 장면: 판서 시작 · 말 시작 · 글 보내기 때 지금 시점으로 POST /api/review/moment → 「M3」. 판서가 바뀌면 비율 좌표 + 영상 크기의
//   투명 판서 그림(PNG)을 올린다. 장면 사진 · 합성 그림 · 클립은 앞단이 만든다 — 다른 출처 iframe 의 화면은 이 페이지가 읽을 수 없다.
// - 데스크톱 앱(desktop.js · voice/desktop — change voice-front-electron-shell-spike): 영상은 앱의 보기라 시각 · 멈춤은 앱이 알리고,
//   판서를 켜면 앱이 그 순간 화면을 찍어(capturePage) 정지 화면을 깔고 그 위에 그린다. 찍은 장면은 POST /api/review/frame 으로 올려
//   앞단이 yt-dlp 로 받지 않는다(그 사람의 묶음은 POST /api/review/client {capture: desktop}). 펜 대기 층은 쓰지 않는다 — 펜이 영상에
//   닿으면 앱의 보기가 알린다.
import { DesktopBridge, desk, hideStill, showStill } from "./desktop.js";

const $ = (id) => document.getElementById(id);
const YT_ORIGINS = ["https://www.youtube-nocookie.com", "https://www.youtube.com"];
export const COLORS = [
  ["#ff3b30", "빨강"], ["#ffcc00", "노랑"], ["#0a84ff", "파랑"], ["#30d158", "초록"], ["#ffffff", "흰색"],
];
const TOOLS = [["pen", "펜"], ["hl", "형광"], ["arrow", "화살표"], ["circle", "동그라미"], ["text", "글자"], ["eraser", "지우개"]];
// 굵기 · 글자 크기 — 영상 폭(글자는 높이) 기준 비율이라 어느 크기에서도 같은 모양
const WIDTH = { pen: 0.0045, hl: 0.024, arrow: 0.005, circle: 0.005 };
const TEXT_SIZE = 0.055;
const NOT_SENT = "AI CTO에 그림 안 보냄";
const EYE = { seen: "AI CTO가 봄", ask: "그림을 물어볼 때만 AI CTO가 봄", veiled: "AI CTO가 봄(비공개 카드는 가림)", private: NOT_SENT + "(비공개 작업)", hidden: NOT_SENT + "(비공개 질문)",
  unknown: NOT_SENT + "(공개해도 되는지 확인 못 함)", remote: NOT_SENT + "(밖에서 접속)", engine: "지금 고른 음성 AI는 그림을 못 봄", refused: "그림을 보냈지만 AI CTO가 못 받음", missing: "장면 사진을 만들지 못해 AI CTO에 그림 안 보냄" };
const secs = (t0) => Math.round((performance.now() - t0) / 10) / 100;

// 도구 줄 — 영상과 무대(marks.js)가 같은 것을 쓴다. ink() = 지금 그리는 층, prefix = 단추 이름의 머리(rv · mk)
export function inkTools(prefix, ink) {
  const row = Object.assign(document.createElement("div"), { className: "rv-tools", id: `${prefix}Tools`, hidden: true });
  const add = (el) => { row.appendChild(el); return el; };
  const sep = () => add(Object.assign(document.createElement("span"), { className: "rv-sep" }));
  const btn = (name, label, title, fn, cls = "") => {
    const b = add(Object.assign(document.createElement("button"), { type: "button", id: prefix + name, className: `rv-btn ${cls}`.trim(), textContent: label, title }));
    b.addEventListener("click", fn);
    return b;
  };
  const me = { row, btn, tool: "pen", color: COLORS[0][0], apply: () => { const i = ink(); if (i) { i.tool = me.tool; i.color = me.color; } } };
  me.momentEl = add(Object.assign(document.createElement("span"), { className: "rv-moment" }));
  const tools = TOOLS.map(([k, label]) => btn(`Tool-${k}`, label, label, () => me.setTool(k), "tool"));
  btn("Undo", "↶ 되돌리기", "마지막 판서 지우기", () => ink()?.undo());
  btn("Clear", "지우기", "이 장면 판서 모두 지우기", () => ink()?.clear());
  sep();
  const colors = COLORS.map(([c, label]) => {
    const b = btn(`Color-${c.slice(1)}`, "", label, () => me.setColor(c), "color");
    b.style.setProperty("--c", c);
    b.setAttribute("aria-label", label);
    return b;
  });
  sep();
  const press = (list, id) => list.forEach((b) => b.setAttribute("aria-pressed", String(b.id === id)));
  me.setTool = (k) => { me.tool = k; press(tools, `${prefix}Tool-${k}`); me.apply(); };
  me.setColor = (c) => { me.color = c; press(colors, `${prefix}Color-${c.slice(1)}`); me.apply(); };
  me.setTool(me.tool);
  me.setColor(me.color);
  return me;
}

export function fmtT(t) {
  const s = Math.max(0, Math.floor(t || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${x}` : `${m}:${x}`;
}

// 틀(w×h) 안에 가로세로비 aspect 로 들어간 영상 영역(유튜브는 남는 곳을 검게 채움)
export function videoRect(w, h, aspect) {
  if (!w || !h) return { x: 0, y: 0, w: 1, h: 1 };
  if (w / h > aspect) {
    const vw = h * aspect;
    return { x: (w - vw) / 2, y: 0, w: vw, h };
  }
  const vh = w / aspect;
  return { x: 0, y: (h - vh) / 2, w, h: vh };
}

// ---- 유튜브 재생기와 말 주고받기(postMessage) ----------------------------------------------
export class YTBridge {
  constructor(iframe) {
    this.f = iframe;
    this.t = 0;
    this.at = 0;
    this.state = -1; // -1 시작 전 · 0 끝 · 1 재생 · 2 멈춤 · 3 불러오는 중 · 5 준비
    this.rate = 1;
    this.ready = false;
    this.waiters = [];
    this.onchange = null;
    window.addEventListener("message", (e) => this.onMessage(e));
    iframe.addEventListener("load", () => this.hello());
  }

  origin() {
    try { return new URL(this.f.src).origin; } catch { return null; }
  }

  hello() {
    this.ready = false;
    this.t = 0;
    this.state = -1;
    clearInterval(this.iv);
    if (!YT_ORIGINS.includes(this.origin())) return;
    let n = 0;
    this.iv = setInterval(() => {
      if (this.ready || ++n > 80) return clearInterval(this.iv);
      this.post({ event: "listening", id: 1, channel: "widget" });
    }, 250);
  }

  post(msg) {
    const o = this.origin();
    if (!o || !this.f.contentWindow) return;
    try { this.f.contentWindow.postMessage(JSON.stringify(msg), o); } catch {}
  }

  onMessage(e) {
    if (e.source !== this.f.contentWindow || !YT_ORIGINS.includes(e.origin)) return;
    let d;
    try { d = typeof e.data === "string" ? JSON.parse(e.data) : e.data; } catch { return; }
    if (!d || typeof d !== "object") return;
    this.ready = true;
    const info = d.info;
    if (info && typeof info === "object") {
      if (typeof info.currentTime === "number") { this.t = info.currentTime; this.at = performance.now(); }
      if (typeof info.playbackRate === "number") this.rate = info.playbackRate;
      if (typeof info.playerState === "number") this.setState(info.playerState);
    } else if (d.event === "onStateChange" && typeof info === "number") {
      this.setState(info);
    }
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

  cmd(func, args = []) { this.post({ event: "command", func, args, id: 1, channel: "widget" }); }

  // 멈추고 멈춘 시점을 돌려준다(재생기가 「멈춤」을 알릴 때까지 조금 기다림 — 그 알림에 멈춘 시각이 함께 옴)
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

// ---- 판서 캔버스 -----------------------------------------------------------------------
// 펜(스타일러스)이 주 입력이다:
// - 펜을 한 번이라도 이 화면에 대면(어디든 — 단추를 눌러도) 그 기기를 「펜 기기」로 기억한다(localStorage voice-pen).
// - 펜 기기에서는 영상이 떠 있을 때 판서 층이 펜을 기다린다 — 펜이 영상에 닿으면 「판서」를 누르지 않아도 멈추고 곧바로 그린다.
//   그때 손가락은 그리지 않고 스크롤 · 확대만(touch-action pan · pinch-zoom), 마우스 누르기는 재생 · 멈춤. 아래 단추 줄(유튜브 진행 막대)은 덮지 않는다.
// - 펜은 압력(pressure)으로 굵기가 바뀌고 점을 부드럽게 이어(streamline) 채운 획(외곽선)으로 그린다. 압력은 좌표와 함께 [x, y, p] 로 남긴다.
// - 지우개: 도구 「지우개」 또는 펜의 지우개 쪽 · 지우개 단추(button 5 · buttons 32) — 닿은 획을 통째로 지운다.
const PEN_KEY = "voice-pen";
const STREAMLINE = 0.45; // 펜 점을 앞 점 쪽으로 당겨 떨림을 줄임(0 그대로 · 1 움직이지 않음)

function penKnown() {
  try { return localStorage.getItem(PEN_KEY) === "1"; } catch { return false; }
}

export class Ink {
  constructor(box, onChange, hooks = {}) {
    this.box = box; // .video-frame
    this.onChange = onChange;
    this.hooks = hooks; // onPenStart() → 판서를 곧바로 시작했는지 · onMouseTap() → 재생 · 멈춤
    this.c = document.createElement("canvas");
    this.c.className = "rv-ink";
    this.c.setAttribute("aria-label", "판서 — 끌어서 그리기");
    box.appendChild(this.c);
    this.strokes = [];
    this.cur = null;
    this.tool = "pen";
    this.color = COLORS[0][0];
    this.aspect = 16 / 9;
    this.thick = 1; // 굵기 배율 — 좁은 화면의 무대에서 획이 실처럼 가늘지 않게(marks.js)
    this.textSize = TEXT_SIZE; // 글자 크기(영역 높이 기준)
    this.t0 = performance.now(); // 장면을 연 때 — 획마다 언제 그렸는지 남겨 녹화를 다시 만든다
    this.on = false;
    this.ready = false; // 영상이 떠 있음(펜 기기면 펜을 기다림)
    this.penSeen = penKnown();
    this.penDown = false;
    this.erasing = false;
    this.erased = 0;
    this.pid = null;
    this.ro = new ResizeObserver(() => this.fit());
    this.ro.observe(box);
    this.c.addEventListener("pointerdown", (e) => this.down(e));
    this.c.addEventListener("pointermove", (e) => this.move(e));
    this.c.addEventListener("pointerup", (e) => this.up(e));
    this.c.addEventListener("pointercancel", (e) => this.up(e, true));
    // 펜 획 동안은 브라우저가 화면을 밀지 않게(손가락 스크롤 · 확대는 그대로) — pointerdown 이 touchstart 보다 먼저 온다
    const stop = (e) => { if (this.penDown && e.cancelable) e.preventDefault(); };
    this.c.addEventListener("touchstart", stop, { passive: false });
    this.c.addEventListener("touchmove", stop, { passive: false });
    // 이 화면 어디든 펜이 닿으면 펜 기기로 기억
    document.addEventListener("pointerdown", (e) => { if (e.pointerType === "pen") this.notePen(); }, true);
    this.mode();
  }

  notePen() {
    if (this.penSeen) return;
    this.penSeen = true;
    try { localStorage.setItem(PEN_KEY, "1"); } catch {}
    this.mode();
  }

  // 판서 층의 상태: on(판서 중) · pen-ready(펜 기기 · 영상이 떠 있음 — 펜을 기다림) · pen-mode(펜 기기 — 손가락은 스크롤 · 확대만)
  mode() {
    this.c.classList.toggle("on", this.on);
    this.c.classList.toggle("pen-ready", !this.on && this.ready && this.penSeen);
    this.c.classList.toggle("pen-mode", this.penSeen);
  }

  rect() { return videoRect(this.box.clientWidth, this.box.clientHeight, this.aspect); }

  fit() {
    const dpr = window.devicePixelRatio || 1;
    const w = this.box.clientWidth, h = this.box.clientHeight;
    this.c.width = Math.max(1, Math.round(w * dpr));
    this.c.height = Math.max(1, Math.round(h * dpr));
    this.redraw();
  }

  setOn(on) {
    this.on = on;
    this.mode();
    if (!on) this.dropText();
  }

  setReady(ready) {
    this.ready = ready;
    this.mode();
  }

  norm(e) {
    const r = this.c.getBoundingClientRect();
    const v = this.rect();
    const x = (e.clientX - r.left - v.x) / v.w, y = (e.clientY - r.top - v.y) / v.h;
    return [Math.round(x * 10000) / 10000, Math.round(y * 10000) / 10000];
  }

  down(e) {
    if (e.pointerType === "pen") this.notePen();
    if (!this.on) {
      // 판서 중이 아님 — 펜 기기에서 영상이 떠 있을 때만 여기까지 온다(그 밖에는 누르기가 유튜브로)
      if (e.pointerType === "pen" && this.hooks.onPenStart && this.hooks.onPenStart()) {
        // 펜을 대면 곧바로 판서 — 아래로 이어 이 획을 시작
      } else {
        if (e.pointerType === "mouse" && this.hooks.onMouseTap) this.hooks.onMouseTap();
        return; // 손가락은 스크롤 · 확대만
      }
    }
    if (e.pointerType === "touch" && this.penSeen) return; // 펜 기기 — 손가락 · 손바닥은 그리지 않음(스크롤 · 확대)
    if (this.pid !== null) return; // 두 번째 손가락은 무시
    e.preventDefault();
    const p = this.norm(e);
    const eraser = this.tool === "eraser" || (e.pointerType === "pen" && (e.button === 5 || (e.buttons & 32)));
    if (!eraser && this.tool === "text") { this.askText(p); return; }
    this.pid = e.pointerId;
    this.penDown = e.pointerType === "pen";
    try { this.c.setPointerCapture(e.pointerId); } catch {}
    if (eraser) {
      this.erasing = true;
      this.erased = 0;
      this.eraseAt(p);
      return;
    }
    const tool = this.tool;
    const s = { tool, color: this.color, w: WIDTH[tool] * this.thick, t: [secs(this.t0), 0] };
    if (tool === "pen" || tool === "hl") s.pts = [this.point(p, e)];
    else { s.a = p; s.b = p; }
    this.cur = s;
    this.redraw();
  }

  // 펜이면 압력을 셋째 값으로(0 이 오는 기기는 아주 가늘게), 그 밖에는 [x, y]
  point(p, e) {
    if (e.pointerType !== "pen") return p;
    const pr = typeof e.pressure === "number" && e.pressure > 0 ? e.pressure : 0.05;
    return [p[0], p[1], Math.round(Math.min(1, pr) * 1000) / 1000];
  }

  move(e) {
    if (e.pointerId !== this.pid) return;
    if (this.erasing) {
      e.preventDefault();
      const evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
      for (const x of evs.length ? evs : [e]) this.eraseAt(this.norm(x));
      return;
    }
    if (!this.cur) return;
    e.preventDefault();
    const evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
    for (const x of evs.length ? evs : [e]) {
      let p = this.norm(x);
      if (this.cur.pts) {
        const q = this.cur.pts[this.cur.pts.length - 1];
        if (x.pointerType === "pen" && this.cur.tool === "pen") { // 떨림을 줄임 — 앞 점 쪽으로 조금 당김
          p = [Math.round((p[0] + (q[0] - p[0]) * STREAMLINE) * 10000) / 10000, Math.round((p[1] + (q[1] - p[1]) * STREAMLINE) * 10000) / 10000];
        }
        if (Math.abs(q[0] - p[0]) + Math.abs(q[1] - p[1]) > 0.0012 && this.cur.pts.length < 3999) this.cur.pts.push(this.point(p, x));
      } else this.cur.b = p;
    }
    this.redraw();
  }

  up(e, cancel = false) {
    if (e.pointerId !== this.pid) return;
    this.pid = null;
    this.penDown = false;
    if (this.erasing) {
      this.erasing = false;
      if (this.erased) this.onChange();
      return;
    }
    if (!this.cur) return;
    const s = this.cur;
    this.cur = null;
    const tiny = s.pts ? s.pts.length < 2 && s.tool !== "pen" : Math.hypot(s.b[0] - s.a[0], s.b[1] - s.a[1]) < 0.01;
    if (!cancel && !tiny) {
      s.t[1] = secs(this.t0);
      if (s.pts && s.pts.length === 1) s.pts.push([s.pts[0][0] + 0.001, s.pts[0][1], ...s.pts[0].slice(2)]); // 점 하나도 보이게
      this.strokes.push(s);
      this.onChange();
    }
    this.redraw();
  }

  // 지우개 — 그 자리(영상 영역 비율 0.02 안)에 닿은 획을 통째로 지운다
  eraseAt(p) {
    const r = 0.02, ar = this.rect().w / Math.max(1, this.rect().h);
    const near = (q) => Math.hypot((q[0] - p[0]) * ar, q[1] - p[1]) < r * ar;
    const keep = this.strokes.filter((s) => !strokeTouches(s, near));
    if (keep.length !== this.strokes.length) {
      this.erased += this.strokes.length - keep.length;
      this.strokes = keep;
      this.redraw();
    }
  }

  // 글자 — 누른 자리에 입력 칸(엔터 · 바깥 누르기로 넣음, Esc 로 취소)
  askText(p) {
    this.dropText();
    const v = this.rect();
    const inp = document.createElement("input");
    inp.className = "rv-text";
    inp.type = "text";
    inp.maxLength = 80;
    inp.addEventListener("pointerdown", (e) => e.stopPropagation()); // 무대가 끌기로 가져가지 않게
    inp.placeholder = "글자";
    inp.setAttribute("aria-label", "판서 글자");
    inp.style.left = `${v.x + p[0] * v.w}px`;
    inp.style.top = `${v.y + p[1] * v.h}px`;
    inp.style.color = this.color;
    this.box.appendChild(inp);
    this.textInput = inp;
    const done = (keep) => {
      if (this.textInput !== inp) return;
      this.textInput = null;
      const text = inp.value.trim();
      inp.remove();
      if (keep && text) {
        this.strokes.push({ tool: "text", color: this.color, a: p, text, size: Math.round(this.textSize * 10000) / 10000, t: [secs(this.t0), secs(this.t0)] });
        this.redraw();
        this.onChange();
      }
    };
    inp.addEventListener("keydown", (e) => {
      e.stopPropagation();
      if (e.key === "Enter") done(true);
      else if (e.key === "Escape") done(false);
    });
    inp.addEventListener("blur", () => done(true));
    setTimeout(() => inp.focus(), 0);
  }

  dropText() { if (this.textInput) this.textInput.blur(); }

  undo() { if (this.strokes.pop()) { this.redraw(); this.onChange(); } }

  clear(tell = true) {
    const had = this.strokes.length > 0;
    this.strokes = [];
    this.cur = null;
    this.redraw();
    if (had && tell) this.onChange();
  }

  redraw() {
    const ctx = this.c.getContext("2d");
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.c.width, this.c.height);
    const dpr = this.c.width / Math.max(1, this.box.clientWidth);
    const v = this.rect();
    const R = { x: v.x * dpr, y: v.y * dpr, w: v.w * dpr, h: v.h * dpr };
    for (const s of this.cur ? [...this.strokes, this.cur] : this.strokes) drawStroke(ctx, s, R);
  }

  // 영상 크기(W×H)의 투명 판서 그림 — 앞단이 장면 사진 위에 그대로 겹친다(그리는 법은 이 한 곳)
  png(W, H) {
    const c = document.createElement("canvas");
    c.width = W;
    c.height = H;
    const ctx = c.getContext("2d");
    for (const s of this.strokes) drawStroke(ctx, s, { x: 0, y: 0, w: W, h: H });
    return c.toDataURL("image/png");
  }
}

// 획이 그 자리에 닿는지(지우개) — 펜 · 형광은 점, 화살표는 선, 동그라미는 둘레, 글자는 시작점 둘레
function strokeTouches(s, near) {
  if (s.pts) return s.pts.some(near);
  if (s.tool === "arrow") {
    for (let i = 0; i <= 20; i++) {
      const t = i / 20;
      if (near([s.a[0] + (s.b[0] - s.a[0]) * t, s.a[1] + (s.b[1] - s.a[1]) * t])) return true;
    }
    return false;
  }
  if (s.tool === "circle") {
    const cx = (s.a[0] + s.b[0]) / 2, cy = (s.a[1] + s.b[1]) / 2, rx = Math.abs(s.b[0] - s.a[0]) / 2, ry = Math.abs(s.b[1] - s.a[1]) / 2;
    for (let i = 0; i < 48; i++) {
      const a = (i / 48) * Math.PI * 2;
      if (near([cx + rx * Math.cos(a), cy + ry * Math.sin(a)])) return true;
    }
    return false;
  }
  if (s.tool === "text") return near(s.a) || near([s.a[0] + 0.03 * s.text.length, s.a[1] + 0.03]);
  return false;
}

// 압력이 든 펜 획 — 점마다 압력으로 반지름을 정해 양옆 외곽선을 잇고 채운다(perfect-freehand 와 같은 생각 · 직접 구현).
// 압력 0.5 ≈ 기본 굵기, 1 ≈ 1.4배, 0.05 ≈ 0.35배. 양 끝은 둥글게.
function fillFreehand(ctx, pts, base) {
  const n = pts.length;
  const rad = pts.map((q) => Math.max(0.6, (base * (0.3 + 1.1 * Math.min(1, Math.max(0, q[2] ?? 0.5)))) / 2));
  // 반지름도 앞뒤 점과 고르게(갑자기 굵어지지 않게)
  const r = rad.map((x, i) => (rad[Math.max(0, i - 1)] + 2 * x + rad[Math.min(n - 1, i + 1)]) / 4);
  const L = [], Rt = [];
  for (let i = 0; i < n; i++) {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)];
    let dx = b[0] - a[0], dy = b[1] - a[1];
    const len = Math.hypot(dx, dy) || 1;
    dx /= len; dy /= len;
    L.push([pts[i][0] - dy * r[i], pts[i][1] + dx * r[i]]);
    Rt.push([pts[i][0] + dy * r[i], pts[i][1] - dx * r[i]]);
  }
  const curve = (arr, first) => {
    if (first) ctx.moveTo(arr[0][0], arr[0][1]);
    else ctx.lineTo(arr[0][0], arr[0][1]);
    for (let i = 1; i < arr.length - 1; i++) {
      ctx.quadraticCurveTo(arr[i][0], arr[i][1], (arr[i][0] + arr[i + 1][0]) / 2, (arr[i][1] + arr[i + 1][1]) / 2);
    }
    const z = arr[arr.length - 1];
    ctx.lineTo(z[0], z[1]);
  };
  ctx.beginPath();
  if (n > 1) {
    curve(L, true);
    curve(Rt.slice().reverse(), false);
    ctx.closePath();
  }
  ctx.moveTo(pts[0][0] + r[0], pts[0][1]);
  ctx.arc(pts[0][0], pts[0][1], r[0], 0, Math.PI * 2);
  ctx.moveTo(pts[n - 1][0] + r[n - 1], pts[n - 1][1]);
  ctx.arc(pts[n - 1][0], pts[n - 1][1], r[n - 1], 0, Math.PI * 2);
  ctx.fill("nonzero");
}

export function drawStroke(ctx, s, R) {
  const P = (p) => [R.x + p[0] * R.w, R.y + p[1] * R.h];
  ctx.save();
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = s.color;
  ctx.fillStyle = s.color;
  ctx.lineWidth = Math.max(1.5, (s.w || WIDTH[s.tool] || 0.005) * R.w);
  if (s.tool === "hl") { ctx.globalAlpha = 0.38; ctx.lineCap = "butt"; }
  if (s.tool === "pen" && s.pts[0].length > 2) {
    fillFreehand(ctx, s.pts.map((q) => [...P(q), q[2]]), Math.max(1.5, (s.w || WIDTH.pen) * R.w));
  } else if (s.tool === "pen" || s.tool === "hl") {
    const pts = s.pts.map(P);
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length - 1; i++) {
      const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
      ctx.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
    }
    const last = pts[pts.length - 1];
    ctx.lineTo(last[0], last[1]);
    ctx.stroke();
  } else if (s.tool === "circle") {
    const [ax, ay] = P(s.a), [bx, by] = P(s.b);
    ctx.beginPath();
    ctx.ellipse((ax + bx) / 2, (ay + by) / 2, Math.max(1, Math.abs(bx - ax) / 2), Math.max(1, Math.abs(by - ay) / 2), 0, 0, Math.PI * 2);
    ctx.stroke();
  } else if (s.tool === "arrow") {
    const [ax, ay] = P(s.a), [bx, by] = P(s.b);
    const ang = Math.atan2(by - ay, bx - ax);
    const head = Math.max(ctx.lineWidth * 3.2, Math.min(R.w * 0.035, Math.hypot(bx - ax, by - ay) * 0.45));
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(bx, by);
    ctx.lineTo(bx - head * Math.cos(ang - 0.45), by - head * Math.sin(ang - 0.45));
    ctx.lineTo(bx - head * Math.cos(ang + 0.45), by - head * Math.sin(ang + 0.45));
    ctx.closePath();
    ctx.fill();
  } else if (s.tool === "text") {
    const [x, y] = P(s.a);
    const size = Math.max(10, (s.size || TEXT_SIZE) * R.h);
    ctx.font = `700 ${size}px "Pretendard Variable", Pretendard, -apple-system, "Apple SD Gothic Neo", sans-serif`;
    ctx.textBaseline = "top";
    ctx.lineWidth = Math.max(2, size * 0.16);
    ctx.strokeStyle = s.color === "#ffffff" ? "rgba(0,0,0,.75)" : "rgba(255,255,255,.9)";
    ctx.strokeText(s.text, x, y);
    ctx.fillText(s.text, x, y);
  }
  ctx.restore();
}

// ---- 검토(팝업 · 장면 · 카드) ------------------------------------------------------------
export class Review {
  constructor({ video, headers, addLine, name = "AI CTO", renew = null, onKept = null }) {
    this.video = video;
    this.headers = headers;
    this.addLine = addLine;
    this.name = name;
    this.renew = renew; // 띄운 영상 → 새 검토 묶음 {rid} (앞단이 다시 떠 묶음이 없어졌을 때)
    this.onKept = onKept; // 표시한 장면을 닫음 {rid, mid} — 아직 넘기지 않았다
    this.shown = null;
    this.handed = null; // 이미 글과 함께 넘어간 장면
    this.busy = null; // 올리는 중인 획
    this.saved = ""; // 마지막으로 앞단에 닿은 획(장면 + 획) — mark()
    this.told = false; // 표시를 전하지 못했다고 이미 알림 — 닫은 뒤 또 알리지 않는다
    this.dlg = $("videoDlg");
    this.app = document.querySelector(".app");
    this.frame = $("videoFrame");
    this.desk = !!desk; // 데스크톱 앱 — 영상은 앱의 보기, 장면은 앱이 찍음
    this.yt = desk ? new DesktopBridge() : new YTBridge(this.frame);
    this.rid = null;
    this.size = [1280, 720];
    this.mid = null;
    this.reason = null;
    this.drawing = false;
    this.speaking = false;
    this.cards = new Map(); // mid → li
    this.thumbs = new Map(); // mid → 받은 합성 그림 판
    this.stats = { moments: 0, uploads: 0, lastUpload: null, errors: [], frames: 0, captures: [] };
    this.build();
    this.ink = new Ink(this.frame.parentElement, () => this.scheduleUpload(), {
      onPenStart: () => this.penStart(), // 펜 기기 — 펜이 영상에 닿으면 「판서」 없이 곧바로
      onMouseTap: () => this.togglePlay(), // 펜 기기에서 판서 층이 덮은 영상을 마우스로 누르면 재생 · 멈춤(유튜브처럼)
    });
    this.tools.apply();
    video.onClose = () => this.onClose();
    this.yt.onchange = () => this.tick();
    // 판서 중에는 바깥 누르기 · Esc 로 팝업이 닫히지 않게(판서 끝내기로)
    this.dlg.addEventListener("click", (e) => {
      if (this.drawing && e.target === this.dlg) e.stopImmediatePropagation();
    }, true);
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this.drawing && !this.dlg.hidden) {
        e.stopImmediatePropagation();
        e.preventDefault();
        this.stopDraw();
      }
    }, true);
    if (desk) {
      desk.video.onPen(() => this.penStart()); // 펜이 영상(앱의 보기)에 닿음 — 펜 대기 층 대신
      this.announce();
    }
    setInterval(() => this.tick(), 250);
    window.addEventListener("resize", () => this.dockTop());
    new ResizeObserver(() => this.dockTop()).observe(this.dlg.querySelector(".video-box"));
    window.__review = this;
  }

  build() {
    const bar = this.dlg.querySelector(".video-bar");
    this.timeEl = document.createElement("span");
    this.timeEl.className = "rv-time";
    this.timeEl.setAttribute("aria-label", "지금 시점");
    this.penBtn = document.createElement("button");
    this.penBtn.type = "button";
    this.penBtn.className = "vbtn rv-pen";
    this.penBtn.id = "rvPen";
    this.penBtn.setAttribute("aria-pressed", "false");
    this.penBtn.title = "영상을 멈추고 판서";
    this.penBtn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l4.2-1 10.3-10.3a2.1 2.1 0 0 0-3-3L5.2 16 4 20z"/></svg><span>판서</span>';
    this.penBtn.hidden = true;
    this.penBtn.addEventListener("click", () => (this.drawing ? this.stopDraw() : this.startDraw()));
    bar.insertBefore(this.timeEl, $("videoBig"));
    bar.insertBefore(this.penBtn, $("videoBig"));

    this.tools = inkTools("rv", () => this.ink);
    this.tools.btn("Resume", "▶ 이어 보기", "판서를 마치고 이어 보기", () => this.resume(), "go");
    this.momentEl = this.tools.momentEl;
    this.row = this.tools.row;
    this.dlg.querySelector(".video-frame").after(this.row);
  }

  tick() {
    if (this.dlg.hidden || !this.yt.ready) { this.timeEl.textContent = ""; return; }
    const t = this.yt.time();
    this.timeEl.textContent = (this.yt.playing() ? "▶ " : "❚❚ ") + fmtT(t);
  }

  async api(path, body) {
    const r = await fetch(path, { method: "POST", headers: (() => { const h = this.headers(); h.set("Content-Type", "application/json"); return h; })(), body: JSON.stringify(body) });
    let d = null;
    try { d = await r.json(); } catch {}
    if (!r.ok) {
      const err = new Error((d && d.error) || `HTTP ${r.status}`);
      err.status = r.status;
      throw err;
    }
    return d;
  }

  // 앞단이 영상을 띄움(show_video) — 그 영상의 검토 묶음 번호
  onVideo(d) {
    this.shown = d;
    this.rid = (d.review && d.review.rid) || null;
    this.size = [(d.review && d.review.w) || 1280, (d.review && d.review.h) || 720];
    this.ink.aspect = this.size[0] / this.size[1];
    this.mid = null;
    this.setDrawing(false);
    this.ink.clear(false);
    this.penBtn.hidden = !this.rid;
    this.tools.setTool("pen"); // 기본은 자유 곡선 펜
    this.ink.setReady(!!this.rid && !this.desk); // 데스크톱은 펜 대기 층이 없다(앱의 보기가 펜 닿음을 알림)
    if (this.desk) {
      this.yt.hello();
      hideStill(this.frame.parentElement);
    }
    if (this.rid) this.announce();
    // 검토할 수 있는 영상이면 팝업을 위에 붙이고(모달 아님) 아래 대화 · 입력 줄이 보이고 쓰이게 — 되읽기 · 접수를 보며 판서
    document.body.classList.toggle("rv-docked", !!this.rid); // 팝업 자체의 class 는 그대로 둔다(stage-ui 시험이 그 class 를 본다)
    this.app.classList.toggle("rv-review", !!this.rid);
    this.dockTop();
  }

  // 머리(이름 · 비용 칩 · 밤 테마) 아래에 붙인다
  dockTop() {
    const top = document.querySelector(".top");
    if (top) this.dlg.style.setProperty("--rv-top", `${Math.round(top.getBoundingClientRect().bottom + 6)}px`);
    const box = this.dlg.querySelector(".video-box");
    if (box && !this.dlg.hidden) this.app.style.setProperty("--rv-h", `${Math.round(box.getBoundingClientRect().height + 10)}px`);
  }

  setDrawing(on) {
    this.drawing = on;
    this.ink.setOn(on);
    this.row.hidden = !on;
    document.body.classList.toggle("rv-drawing", on);
    this.penBtn.setAttribute("aria-pressed", String(on));
    this.penBtn.querySelector("span").textContent = on ? "판서 끝" : "판서";
  }

  // 데스크톱 앱이면 앞단에 「이 사람의 장면 사진은 화면이 찍어 올림」을 알린다(yt-dlp 로 받지 않게) — 한 번 · 영상마다
  // 장면 사진 길을 앞단에 알린다 — 데스크톱 앱은 desktop(화면이 찍음 · 앞단은 받지 않음), 브라우저 · 휴대폰은 server(앞단이 yt-dlp).
  // 연결할 때(app.js connect — show_video 보다 먼저) · 영상마다(데스크톱은 화면을 띄울 때도). 앞단은 한 번에 한 연결이라 마지막에
  // 연결한 화면의 길이 그 사람의 길이 된다(데스크톱 다음에 브라우저로 붙으면 다시 server). 키가 아직 없으면(401) 다음 기회에.
  announce() {
    const capture = this.desk ? "desktop" : "server";
    return this.api("api/review/client", { capture }).then(() => { this.announced = capture; }).catch(() => {});
  }

  // 앱이 찍은 장면(영상 크기 JPEG)을 그 장면의 장면 사진으로
  async sendFrame(mid, shot) {
    if (!mid || !shot || !shot.frame) return;
    this.stats.captures.push({ mid, ms: shot.ms, size: shot.size });
    try {
      await this.api("api/review/frame", { rid: this.rid, mid, jpg: shot.frame });
      this.stats.frames += 1;
    } catch (e) { this.fail(e); }
  }

  async open(t, reason, paused) {
    if (!this.rid) return null;
    const body = { rid: this.rid, t: Math.round(t * 100) / 100, reason, paused };
    if (this.desk) body.capture = "desktop";
    const d = await this.api("api/review/moment", body);
    this.mid = d.mid;
    this.handed = null;
    this.told = false;
    if (!this.ink.strokes.length) this.ink.t0 = performance.now();
    this.reason = reason;
    this.stats.moments += 1;
    this.momentEl.textContent = `${d.mid} · ${fmtT(t)}`;
    this.onMoment(d);
    // 데스크톱 — 보면서 말한 · 글 장면은 멈추지 않고 지금 화면을 찍어 올린다(판서 장면은 startDraw 가 멈춘 화면을)
    if (this.desk && reason !== "ink") {
      desk.video.snap({ width: this.size[0], height: this.size[1] }).then((shot) => this.sendFrame(d.mid, shot)).catch((e) => this.fail(e));
    }
    return d;
  }

  async close() {
    clearTimeout(this.closeTimer);
    if (!this.mid) return;
    const mid = this.mid, rid = this.rid;
    const drew = this.reason === "ink" && this.ink.strokes.length && mid !== this.handed && !this.told, now = this.mark(mid);
    this.mid = null;
    this.reason = null;
    await this.flushUpload(mid);
    if (drew && this.saved === now) this.onKept?.({ rid, mid });
    else if (drew) this.addLine("sys", "마지막 표시가 AI CTO에 전해지지 않았어요. 영상을 다시 열어 표시해 주세요.");
    try { this.onMoment(await this.api("api/review/close", { rid: this.rid, mid })); } catch (e) { this.stats.errors.push(String(e.message || e)); }
  }

  startDraw() {
    return (this.starting = this.begin()); // 장면이 열리는 중 — 글을 보내기 전에 기다린다
  }

  async begin() {
    if (!this.rid) return;
    this.setDrawing(true);
    let t, shot = null;
    if (this.desk) {
      // 데스크톱 — 앱이 멈추고 그 순간 화면을 찍는다 → 정지 화면을 깔고(앱의 보기는 숨음) 그 위에 판서
      try {
        shot = await desk.video.freeze({ width: this.size[0], height: this.size[1] });
        showStill(this.frame.parentElement, shot.still);
        this.yt.t = shot.t;
        this.yt.setState(2);
        t = shot.t;
      } catch (e) {
        this.fail(e);
        t = await this.yt.pauseAt();
      }
    } else t = await this.yt.pauseAt();
    if (this.mid && this.reason !== "ink") await this.close(); // 보면서 말하던 장면은 닫고 멈춘 장면으로
    if (!this.mid) {
      let d = null;
      try { d = await this.open(t, "ink", true); } catch (e) {
        if (e.status !== 404 || !(await this.revive())) this.fail(e); // 앞단이 다시 떠 묶음이 없으면 새로 받아 연다
      }
      if (this.ink.strokes.length) this.scheduleUpload(); // 장면이 열리기 전에 그은 것
      if (d && shot) this.sendFrame(d.mid, shot);
    }
  }

  // 펜이 영상에 닿음(판서 중이 아님) — 곧바로 판서를 켜고(멈춤 · 장면은 뒤따름) 이 획을 그리게 true
  penStart() {
    if (!this.rid || this.dlg.hidden) return false;
    if (!this.drawing) this.startDraw(); // setDrawing(true) 는 첫 await 전에 곧바로
    return true;
  }

  togglePlay() {
    this.yt.cmd(this.yt.playing() ? "pauseVideo" : "playVideo");
  }

  async stopDraw(play = false) {
    const ok = await this.landed();
    if (ok) this.told = false;
    else if (!this.told) { // 획은 화면에만 있다 — 한 번은 지우지 않고 알린다
      this.told = true;
      this.addLine("sys", "표시가 AI CTO에 전해지지 않아 그대로 두었어요. 잠시 뒤 다시 끝내 주세요. 그래도 전하지 못하면 표시가 지워져요.");
      return;
    }
    await this.close();
    this.ink.clear(false);
    this.setDrawing(false);
    if (this.desk) { // 정지 화면을 걷고 앱의 보기를 다시(이어 보기면 재생)
      hideStill(this.frame.parentElement);
      await desk.video.thaw(play).catch(() => {});
    } else if (play) this.yt.cmd("playVideo");
  }

  async resume() {
    await this.stopDraw(true);
  }

  onClose() {
    const was = this.mid;
    if (this.drawing && this.ink.strokes.length && !was && !this.told) this.addLine("sys", "표시가 AI CTO에 전해지지 않았어요. 영상을 다시 열어 표시해 주세요.");
    this.ink.setReady(false);
    if (this.desk) hideStill(this.frame.parentElement);
    this.app.classList.remove("rv-review");
    document.body.classList.remove("rv-docked");
    this.setDrawing(false);
    if (was) this.close();
    this.ink.clear(false);
  }

  // 말하기 시작(앞단의 말 감지) — 팝업이 떠 있고 열린 장면이 없으면 지금 시점으로 장면(영상은 그대로)
  userSpeaking(on) {
    this.speaking = on;
    if (this.dlg.hidden || !this.rid) return;
    if (on) {
      clearTimeout(this.closeTimer);
      if (!this.mid && !this.opening) {
        this.opening = this.open(this.yt.time(), "speech", !this.yt.playing()).catch((e) => this.fail(e)).finally(() => { this.opening = null; });
      }
    } else if (this.mid && this.reason === "speech") {
      this.closeTimer = setTimeout(() => this.close(), 1200);
    }
  }

  // 글로 말하기 전 — 팝업이 떠 있으면 그 시점 장면에 붙인다. 표시한 것을 전할 수 없으면 알리고 false(글을 보내지 않게)
  async beforeText() {
    if (this.dlg.hidden || !this.rid) return true;
    if (this.drawing && (this.mid || this.ink.strokes.length)) {
      if (await this.landed()) { this.told = false; return true; }
      this.told = true;
      this.addLine("sys", "표시가 AI CTO에 전해지지 않았어요. 쓴 글은 보내지 않고 입력란에 그대로 두었어요. 영상을 다시 열어 표시한 뒤 보내 주세요.");
      return false;
    }
    if (!this.mid) {
      try { await this.open(this.yt.time(), "text", !this.yt.playing()); } catch (e) { this.fail(e); return true; }
    }
    if (this.reason !== "ink") {
      clearTimeout(this.closeTimer);
      this.closeTimer = setTimeout(() => this.close(), 2500);
    }
    return true;
  }

  // 그린 것이 앞단에 닿았나 — 닿지 않았으면 다시 올려 본다
  async landed() {
    const none = !this.ink.strokes.length;
    if (!this.drawing || (none && !this.upTimer && !this.saved.startsWith(`${this.rid}/${this.mid}:`))) return true;
    await this.starting; // 장면을 열지 못했으면 mid 가 비어 있다 — 아래에서 다시 연다
    await this.flushUpload(this.mid);
    if (this.mid && this.saved !== this.mark(this.mid)) { // 이어 그린 획만 올리지 못했을 수 있다 — 한 번 더
      await this.upload(this.mid, !none);
      if (this.saved !== this.mark(this.mid)) return none && this.gone({ rid: this.rid, mid: this.mid }); // 모두 지웠으면 지운 것까지 닿아야 한다
    }
    if (none) return true;
    if (this.mid && this.mid === this.handed) return true;
    // 올리는 사이에 새 장면으로 이어졌을 수 있다 — 지금 장면에 획이 닿았는지 본다
    return !!(this.mid && !(await this.gone({ rid: this.rid, mid: this.mid }))) || this.revive();
  }

  mark(mid, strokes = this.ink.strokes) { return `${this.rid}/${mid}:${JSON.stringify(strokes)}`; }

  // 그린 것이 앞단에 없나 — 앞단이 다시 뜨면 묶음이 사라진다
  async gone({ rid, mid }) {
    const r = await fetch(`api/review/file?rid=${encodeURIComponent(rid)}&mid=${encodeURIComponent(mid)}&what=ink`, { headers: this.headers(), cache: "no-store" }).catch(() => null);
    return !!r && r.status === 404;
  }

  // 앞단이 다시 떠 묶음이 없어짐 — 영상은 멈춰 있고 획은 화면에 남아 있으니, 새 묶음에 같은 시점의 장면을 열어 다시 올린다
  async revive() {
    const d = this.shown, b = this.renew && d ? await this.renew(d).catch(() => null) : null;
    if (!b || !b.rid || this.dlg.hidden || this.shown !== d) return false;
    this.rid = b.rid;
    try {
      const m = await this.open(this.yt.time(), "ink", true);
      return !!m && (await this.upload(m.mid, false));
    } catch (e) {
      this.stats.errors.push(String(e.message || e));
      return false;
    }
  }

  // 음성 입력의 글과 함께 넘어감
  reviewed(ids) {
    if (this.mid && ids.includes(this.mid)) this.handed = this.mid;
  }

  scheduleUpload() {
    clearTimeout(this.upTimer);
    if (this.mid && this.mid === this.handed && this.ink.strokes.length) { // 이미 넘긴 장면에 더 그림 — 다음 글에 실리게 같은 시점의 새 장면으로
      this.mid = null;
      this.starting = this.revive();
    }
    this.upTimer = setTimeout(() => { this.busy = this.upload(this.mid); }, 350);
  }

  async flushUpload(mid) {
    if (this.upTimer) {
      clearTimeout(this.upTimer);
      this.upTimer = null;
      this.busy = this.upload(mid);
    }
    await this.busy;
  }

  async upload(mid, retry = true) {
    this.upTimer = null;
    if (!mid || !this.rid) return false;
    const strokes = this.ink.strokes.map((s) => ({ ...s }));
    const png = strokes.length ? this.ink.png(this.size[0], this.size[1]) : null;
    try {
      await this.api("api/review/ink", { rid: this.rid, mid, strokes, png });
      this.saved = this.mark(mid, strokes);
      this.stats.uploads += 1;
      this.stats.lastUpload = { mid, n: strokes.length };
      return true;
    } catch (e) {
      if (e.status === 409 && !strokes.length) { this.saved = this.mark(mid, strokes); return true; } // 닫혔거나 이미 넘긴 장면 — 지운 것은 넘긴 그림을 바꾸지 않는다
      if (e.status === 409 && retry && this.drawing) { // 앞단이 다시 떠 장면이 닫혔거나 이미 넘김 — 같은 시점 새 장면으로 이어 그림
        const d = await this.open(this.yt.time(), "ink", true).catch(() => null);
        if (d) return this.upload(d.mid, false);
      }
      if (e.status === 404 && retry && this.drawing && this.mid === mid && (await this.revive())) return true;
      this.fail(e);
      return false;
    }
  }

  fail(e) {
    this.stats.errors.push(String(e && e.message ? e.message : e));
    if (e && e.status === 404) this.addLine("sys", "검토 묶음이 없어요 — 영상을 다시 띄워 주세요");
  }

  // 대화에 장면 카드 하나(시점 · 링크 · 판서 · 말 · 합성 그림 · 클립 · 접수)
  onMoment(d) {
    if (!d || !d.mid) return;
    if (d.rid === this.rid && (d.receipts || []).length) this.reviewed([d.mid]); // 실시간 대화로 넘어감
    let li = this.cards.get(d.mid);
    if (d.gone) { li?.remove(); this.cards.delete(d.mid); return; } // 그리지도 말하지도 않고 닫은 화면 장면
    if (!li && d.kind === "stage" && !d.ink && !d.said) return;
    if (!li) {
      li = this.addLine("review", "", `${this.name} · 검토 장면`);
      li.querySelector(".text").remove();
      li.dataset.mid = d.mid;
      li.dataset.rid = d.rid;
      const head = document.createElement("div");
      head.className = "rv-head";
      const a = document.createElement("a");
      a.className = "rv-link";
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      const info = document.createElement("div");
      info.className = "rv-info";
      const img = document.createElement("img");
      img.className = "rv-thumb";
      img.alt = "판서가 겹친 장면";
      img.hidden = true;
      img.addEventListener("click", () => li.classList.toggle("big"));
      li.append(head, a, img, info);
      this.cards.set(d.mid, li);
    }
    li.querySelector(".rv-head").textContent = `${d.mid} · ${d.head || fmtT(d.t)}`;
    li.dataset.kind = d.kind || "video";
    const a = li.querySelector(".rv-link");
    a.hidden = !d.link; // 무대의 장면은 영상 주소가 없다
    if (d.link) { a.href = d.link; a.textContent = d.link.replace(/^https:\/\//, ""); }
    const bits = [];
    bits.push(d.closed ? "닫힘" : "판서 · 말 받는 중");
    if (d.ink) bits.push(`판서 ${d.ink}`);
    if (d.said) bits.push(`말 ${d.said}`);
    if (d.on && d.on.length) bits.push(d.on.slice(0, 3).join(", "));
    if (EYE[d.eye]) bits.push(EYE[d.eye]);
    if (d.frame === false) bits.push("장면 사진 없음");
    if (d.clip === "making") bits.push("클립 만드는 중");
    else if (d.clip === "ok") bits.push("클립 있음");
    else if (d.clip === "failed") bits.push("클립 못 만듦");
    if (d.receipts && d.receipts.length) bits.push(`접수 ${d.receipts.join(", ")}`);
    li.querySelector(".rv-info").textContent = bits.join(" · ");
    li.dataset.closed = d.closed ? "1" : "0";
    li.dataset.clip = d.clip || "";
    li.dataset.receipts = (d.receipts || []).join(",");
    if (d.composite && this.thumbs.get(d.mid) !== d.composite) {
      this.thumbs.set(d.mid, d.composite);
      this.thumb(li, d.rid || this.rid, d.mid, d.composite);
    }
  }

  async thumb(li, rid, mid, rev) {
    try {
      const r = await fetch(`api/review/file?rid=${encodeURIComponent(rid)}&mid=${encodeURIComponent(mid)}&what=composite&v=${rev}`,
        { headers: this.headers(), cache: "no-store" });
      if (!r.ok || this.thumbs.get(mid) !== rev) return;
      const url = URL.createObjectURL(await r.blob());
      const img = li.querySelector(".rv-thumb");
      if (img.dataset.url) URL.revokeObjectURL(img.dataset.url);
      img.dataset.url = url;
      img.dataset.rev = String(rev);
      img.src = url;
      img.hidden = false;
      // 마지막 줄이면 그림이 들어온 뒤에도 끝이 보이게
      img.onload = () => { if (li === li.parentElement?.lastElementChild) li.scrollIntoView({ block: "end" }); };
    } catch {}
  }
}
