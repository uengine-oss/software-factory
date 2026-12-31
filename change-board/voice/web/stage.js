// 그림 무대 — 그림(Mermaid)이 든 답이 오면 화면 대부분을 쓰는 무대에 크게 띄우고, 대화는 아래(휴대폰) · 옆(PC)으로 접는다.
// - 닫기 · 다시 열기 · 확대 · 이동(끌기 · 바퀴 · 두 손가락 · 단추 · 두 번 누르기 · + − 0 글쇠).
// - 여는 기준: 그림이 든 답이면 저절로 연다. 사람이 닫으면 그 대화(연결) 동안은 단추로만 연다(resetAuto 로 다시 저절로).
//   설명 계획(plan)은 다르다 — 설명해 달라는 것은 그 그림을 보자는 뜻이라 닫혀 있어도 연다(V-1219-08). 계획은 설명할 그림의
//   원문(src)을 함께 가져와 무대를 그 그림으로 바꾼다(같은 화면의 둘째 그림 · 앞 설명과 다른 그림). 그 설명 중에 사람이 닫으면
//   그 설명 동안은 다시 열지 않는다.
// - 실시간 포커스: 앞단이 보낸 설명 계획(plan)의 단계마다 focus.js 로 강조하고, 강조한 요소로 부드럽게 확대 · 이동한다.
//   단계 표시(1/4 점 · 그 대목의 말). 시험 · 측정 수치는 window.__stage.stats().
// - 그림의 노드를 누르면 「이 부분 설명해 줘」로 묻는다(연결돼 있을 때 — onAsk).
// - 전체 화면 보기(V-1219-11): 그림만 화면 가득 — 머리 · 대화 · 입력 줄을 걷고(.app.stage-big) 무대 머리(제목 · 단계 점 · 확대 단추),
//   아래 작은 자막(지금 단계의 말 — 말풍선 대신), 오른쪽 아래 작은 단추 묶음(상태 점 · 마이크 끄기 · 말하기/끊기)만 남긴다.
//   단추(사람이 누름)는 브라우저 전체 화면(Fullscreen API — 문서 전체라 작은 단추 묶음 · 영상 팝업도 그 안에 보임)을 쓰고, API 가
//   없거나 막히면 창 가득. 말(엔진 stage_view → 앞단의 stage-view 알림)은 사람의 누름이 아니라 Fullscreen API 가 막힐 수 있어 늘 창 가득.
//   돌아오기: 같은 단추 · Esc(전체 화면이면 브라우저가 Esc 로 끝내고 fullscreenchange 로 따라 돌아옴) · 말(「원래대로」).
import { renderSvg } from "./render.js";
import { Spotlight } from "./focus.js";

const $ = (id) => document.getElementById(id);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const reduceMotion = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement || null;
const FIT_MARGIN = 0.94; // 맞춤 — 무대의 94%(가장자리 여백)
const FIT_MARGIN_BIG = 0.97; // 전체 화면 보기 — 그림을 화면에 맞춰 최대로(여백 3%)
// 떠 있는 작은 창(영상 팝업 등)이 있으면 Esc 는 그 창 몫
const dialogOpen = () => [...document.querySelectorAll('[role="dialog"]:not([hidden])')].some((x) => x.getClientRects().length);

export class Stage {
  constructor({ app, onAsk, onChange, onDrawn } = {}) {
    this.app = app; // .app — 무대가 열리면 class staged
    this.root = $("stage");
    this.view = $("stageView");
    this.canvas = $("stageCanvas");
    this.titleEl = $("stageTitle");
    this.stepsEl = $("stageSteps");
    this.caption = $("stageCaption");
    this.reopenBtn = $("stageReopen");
    this.bigBtn = $("stageBig");
    this.big = null; // 전체 화면 보기: null · "fullscreen"(브라우저 전체 화면) · "window"(창 가득)
    this.bigLog = []; // 전체 화면 보기 켜고 끈 기록(시험 · 측정) [{on, how, via, at}]
    this.onAsk = onAsk || (() => {});
    this.onChange = onChange || (() => {});
    this.onDrawn = onDrawn || (() => {}); // 무대의 그림이 바뀜(열고 닫음은 onChange)
    this.auto = true; // 그림이 든 답이면 저절로 열기(사람이 닫으면 이 대화 동안 끔)
    this.diagram = null; // {src, title}
    this.svg = null;
    this.spot = null;
    this.cam = { x: 0, y: 0, k: 1 };
    this.fitK = 1;
    this.plan = null;
    this.step = -1;
    this.steps = []; // 단계마다 수치
    this.outOfOrder = 0;
    this.botStartedAt = null;
    this.drawn = 0;
    this.drawing = null; // 그리는 중인 약속(Promise)
    this._bind();
    window.__stage = this;
  }

  get isOpen() {
    return !this.root.hidden;
  }

  // ---- 열기 · 닫기 ---------------------------------------------------------------
  // 그림이 든 답이 왔다 — 기억해 두고, 저절로 열기가 켜져 있으면 연다
  async offer(src, title, { force = false, passive = false } = {}) {
    src = (src || "").trim();
    if (!src) return;
    const same = this.diagram && this.diagram.src === src;
    // 설명 계획은 자기 그림에만 묶인다 — 다른 그림이 뜨면 앞 계획(점 · 「i / n」 자막 · 강조 · 점으로 다시 보던 단계)을 끝내고 지운다
    // (2026-12-20 녹화: 오케스트레이터가 띄운 새 그림에 앞 그림의 2단계 자막이 남고, 그 단계 id 가 새 그림에 없어 모두 흐림)
    if (!same && this.plan && this.plan.src !== src) this._dropPlan();
    this.diagram = { src, title: title || "" };
    if (!same) this.svg = this.spot = null;
    else if (title) this.titleEl.textContent = title;
    if (passive) { // 앞 대화를 다시 그릴 때 — 무대를 열지 않고 「그림 다시 열기」만(그리기는 열 때)
      if (!this.isOpen) this.reopenBtn.hidden = false;
      return;
    }
    if (force || this.auto || this.isOpen) {
      if (!same || !this.svg) await (this.drawing = this.draw());
      this.show();
    } else {
      this.reopenBtn.hidden = false;
      this.reopenBtn.classList.add("pulse-once");
      setTimeout(() => this.reopenBtn.classList.remove("pulse-once"), 1200);
    }
  }

  show() {
    if (!this.diagram) return;
    this.root.hidden = false;
    this.reopenBtn.hidden = true;
    this.app.classList.add("staged");
    // 펼쳐진 크기를 안 뒤에 — 설명 중이면 지금 단계로, 아니면 그림 전체 맞춤
    requestAnimationFrame(() => (this._explaining() ? this.focusCamera(false) : this.fit(false)));
    this.onChange(true);
  }

  _explaining() {
    return !!(this.plan && !this.plan.ended && this.step >= 0);
  }

  close(byUser = true) {
    if (!this.isOpen) return;
    this.exitBig("close");
    this.root.hidden = true;
    this.app.classList.remove("staged");
    if (byUser) {
      this.auto = false; // 이 대화 동안 그림이 든 답은 단추로만
      if (this.plan && !this.plan.ended) this.plan.userClosed = true; // 이 설명 동안은 다시 열지 않음(다음 설명은 엶)
    }
    this.reopenBtn.hidden = !this.diagram;
    this.onChange(false);
  }

  async reopen() {
    if (!this.diagram) return;
    if (!this.svg) await (this.drawing = this.draw());
    this.show();
  }

  resetAuto() {
    this.auto = true;
  }

  // ---- 전체 화면 보기 -----------------------------------------------------------------
  // how: "button"(사람이 누름 — 브라우저 전체 화면을 먼저 청함) · "voice"(엔진 stage_view — 창 가득만)
  async enterBig(how = "button") {
    if (!this.diagram) return false;
    // 전체 화면 요청은 누름 바로 안에서(사용자 동작이 살아 있을 때) — 무대를 열고 그림을 그리기 전에
    const fs = how === "button" && !this.big ? this._requestFullscreen() : null;
    if (!this.isOpen) await this.reopen();
    if (!this.isOpen) return false;
    const was = this.big;
    this.big = this.big || "window";
    this.app.classList.add("stage-big");
    this.root.classList.add("big");
    this._bigLook();
    if (!was) this.bigLog.push({ on: true, how: "window", via: how, at: performance.now() });
    this._refit();
    if (fs && (await fs)) {
      if (this.big) {
        this.big = "fullscreen";
        this.bigLog[this.bigLog.length - 1].how = "fullscreen";
        this._bigLook();
      } else if (fsEl() === document.documentElement) {
        document.exitFullscreen?.().catch(() => {}); // 전체 화면이 되기 전에 이미 「원래대로」 — 늦게 된 전체 화면도 끝냄
      }
    }
    return true;
  }

  exitBig(via = "button") {
    if (!this.big) return;
    this.big = null;
    this.app.classList.remove("stage-big");
    this.root.classList.remove("big");
    this._bigLook();
    this.root.classList.remove("turn-hint");
    this.bigLog.push({ on: false, via, at: performance.now() });
    // 이 화면이 청한 전체 화면만 끝낸다(영상 iframe 의 전체 화면 · F11 은 건드리지 않음). 끝내기는 사람의 누름 없이도 된다.
    if (fsEl() === document.documentElement) {
      const ex = document.exitFullscreen || document.webkitExitFullscreen;
      try {
        const r = ex && ex.call(document);
        if (r && r.catch) r.catch(() => {});
      } catch {}
    }
    if (this.isOpen) this._refit();
    // 크게 보는 동안 숨어 있던 대화에 쌓인 줄(「원래대로 보여 줘」 · 엔진 말)이 보이게 맨 아래로
    requestAnimationFrame(() => {
      const log = this.app.querySelector(".log");
      if (log) log.scrollTop = log.scrollHeight;
    });
  }

  toggleBig() {
    return this.big ? this.exitBig("button") : this.enterBig("button");
  }

  // 앞단의 stage-view 알림(엔진 stage_view) — 무대가 닫혀 있으면 마지막 그림으로 연다. 화면이 그림을 모르면(새로 고침 전 기록이
  // 없음 등) 알림에 실린 그림 원문으로.
  async setView(mode, d = {}) {
    if (mode === "full") {
      if (!this.diagram && d.src) await this.offer(d.src, d.title || "", { passive: true });
      return this.enterBig("voice");
    }
    this.exitBig("voice");
    return true;
  }

  _requestFullscreen() {
    const el = document.documentElement;
    const req = el.requestFullscreen || el.webkitRequestFullscreen;
    if (!req || fsEl()) return null;
    try {
      const p = req.call(el, { navigationUI: "hide" });
      if (p && typeof p.then === "function") return p.then(() => true, () => false);
      return new Promise((res) => setTimeout(() => res(fsEl() === el), 400)); // 옛 webkit — 약속을 돌려주지 않음
    } catch {
      return Promise.resolve(false);
    }
  }

  _bigLook() {
    const on = !!this.big;
    this.root.dataset.big = this.big || "";
    if (!this.bigBtn) return;
    this.bigBtn.setAttribute("aria-pressed", String(on));
    this.bigBtn.setAttribute("aria-label", on ? "원래대로" : "전체 화면");
    this.bigBtn.title = on ? "원래대로(Esc)" : "전체 화면 — 그림만 화면 가득";
    const lbl = this.bigBtn.querySelector(".lbl");
    if (lbl) lbl.textContent = on ? "원래대로" : "전체 화면";
  }

  // 틀이 바뀐 뒤(두 번의 그리기 차례 — 새 크기가 잡힌 뒤) 설명 중이면 지금 단계로, 아니면 그림 전체를 새 크기에 맞춤
  _refit() {
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (this._explaining()) this.focusCamera(true);
      else this.fit(true);
      this._turnHint();
    }));
  }

  // 「대화 지우기」 — 무대를 닫고 그림 · 설명을 비운다
  reset() {
    this.close(false);
    if (this.spot) this.spot.clear();
    this.diagram = this.svg = this.spot = this.plan = null;
    this.step = -1;
    this.steps = [];
    this.stepsEl.innerHTML = "";
    this.caption.textContent = "";
    this.canvas.innerHTML = "";
    this.reopenBtn.hidden = true;
  }

  // ---- 그리기 -------------------------------------------------------------------
  async draw() {
    const d = this.diagram;
    if (!d) return;
    this.titleEl.textContent = d.title || "그림";
    try {
      this.canvas.innerHTML = await renderSvg(d.src, "mmd-stage");
    } catch {
      this.canvas.innerHTML = "";
      const pre = document.createElement("pre");
      pre.textContent = d.src;
      this.canvas.appendChild(pre);
      this.svg = this.spot = null;
      return;
    }
    const svg = this.canvas.querySelector("svg");
    const vb = svg.viewBox.baseVal;
    svg.removeAttribute("height");
    svg.style.maxWidth = "none";
    svg.style.width = `${Math.round(vb.width)}px`;
    svg.style.height = `${Math.round(vb.height)}px`;
    this.svg = svg;
    this.spot = new Spotlight(svg, d.src);
    this.drawn++;
    this.onDrawn();
    if (this._explaining() || (this.manual && this.step >= 0)) this._applyStep(this.step, false, this.manual);
  }

  // 밤 테마를 바꾸면 그 색으로 다시 그린다(지금 단계 강조는 다시 입힘)
  async redraw() {
    if (this.diagram && this.svg) {
      await this.draw();
      if (!this._explaining() && !this.manual) this.fit(false);
    }
  }

  // ---- 카메라 -------------------------------------------------------------------
  size() {
    const vb = this.svg ? this.svg.viewBox.baseVal : { width: 1, height: 1 };
    return { w: vb.width || 1, h: vb.height || 1, vw: this.view.clientWidth || 1, vh: this.view.clientHeight || 1 };
  }

  setCam(x, y, k, animate = true) {
    this.cam = { x, y, k };
    this.canvas.classList.toggle("glide", animate && !reduceMotion());
    this.canvas.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${k.toFixed(4)})`;
  }

  // 그림 전체가 무대에 들어가는 배율(지금 무대 크기로 — 카메라를 움직이지 않음)
  fitScale() {
    const { w, h, vw, vh } = this.size();
    this.fitK = Math.min(vw / w, vh / h) * (this.big ? FIT_MARGIN_BIG : FIT_MARGIN);
    return this.fitK;
  }

  fit(animate = true) {
    if (!this.svg) return;
    const { w, h, vw, vh } = this.size();
    const k = this.fitScale();
    this.setCam((vw - w * k) / 2, (vh - h * k) / 2, k, animate);
    this._turnHint();
  }

  // 전체 화면 보기 · 세로로 든 휴대폰에서 넓은 그림 — 폭에 맞추느라 배율이 거의 그대로이고 세로가 남으면 「가로로 돌리면 더 크게」 안내
  // (가로 844×390 에서는 같은 그림이 3배 — 화면 시험 실측)
  _turnHint() {
    const { w, h, vw, vh } = this.size();
    const touch = navigator.maxTouchPoints > 0 || (window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
    const on = !!(this.big && this.svg && touch && vh > vw * 1.15 && (h * this.fitScale()) / vh < 0.4);
    this.root.classList.toggle("turn-hint", on);
  }

  zoomAt(f, cx, cy, animate = true) {
    if (!this.svg) return;
    const { x, y, k } = this.cam;
    const fk = this.fitScale();
    const nk = clamp(k * f, fk * 0.5, Math.max(fk * 6, 3));
    const r = nk / k;
    this.setCam(cx - (cx - x) * r, cy - (cy - y) * r, nk, animate);
  }

  zoomBy(f) {
    const { vw, vh } = this.size();
    this.zoomAt(f, vw / 2, vh / 2);
  }

  // 강조한 요소로 부드럽게 — 그 자리가 무대의 약 62% 를 차지하게(그림 전체 맞춤보다 작게는 줄이지 않음)
  focusCamera(animate = true) {
    if (!this.spot) return;
    const r = this.spot.box();
    if (!r) return this.fit(animate);
    const bx = r.x, by = r.y, bw = r.width, bh = r.height;
    const { vw, vh } = this.size();
    // 맞춤 배율은 늘 지금 무대 크기로 다시 잰다 — 무대가 막 열려 맞춤이 아직 안 돈 채 첫 단계가 오면(휴대폰에서 실측) 옛 값(1)에 묶여 너무 크게 다가갔음
    const fk = this.fitScale();
    const nk = clamp(Math.min((vw * 0.62) / Math.max(bw, 1), (vh * 0.62) / Math.max(bh, 1)), fk, fk * 2.6);
    this.setCam(vw / 2 - (bx + bw / 2) * nk, vh / 2 - (by + bh / 2) * nk, nk, animate);
  }

  // ---- 설명 계획 · 단계 ------------------------------------------------------------
  setPlan(plan) {
    // 끊긴 설명을 잇는 계획(같은 번호 · start 단계부터 — 「크게 보여 줘」 · 「원래대로」로 끊겼을 때, V-1219-11) — 단계 점 · 설명을 그대로 두고 잇는다
    if (plan.resume && this.plan && this.plan.id === plan.id && this.steps.length === (plan.steps || []).length) return this._resumePlan(plan);
    // 앞 설명을 깨끗이 — 남은 강조 · 단계 표시를 지우고, 이 계획의 그림으로 무대를 바꿔 연다(닫혀 있어도)
    if (this.spot) this.spot.clear();
    // 계획이 설명하는 그림(원문 — 없으면 지금 무대의 그림)에 묶는다(offer 가 다른 그림이면 이 계획을 지움)
    this.plan = { ...plan, src: (plan.src || this.diagram?.src || "").trim(), userClosed: false };
    this.step = -1;
    this.steps = (plan.steps || []).map((s, i) => ({ i, focus: s.focus || [], say: s.say || "", recvAt: null, appliedAt: null,
      lagMs: null, speechLagMs: null, found: null, missing: [] }));
    this.stepsEl.innerHTML = "";
    this.steps.forEach((s, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "stage-dot";
      b.textContent = String(i + 1);
      b.title = s.say;
      b.setAttribute("aria-label", `${i + 1}단계 다시 보기`);
      b.addEventListener("click", () => this.onDot(i));
      b.classList.toggle("done", i < (plan.start || 0)); // 이어서 하는 계획이면 앞 단계는 이미 말함
      this.stepsEl.appendChild(b);
    });
    this.manual = false;
    this.root.classList.add("explaining");
    this.caption.textContent = plan.title ? `${plan.title} — ${this.steps.length}단계로 설명할게요` : "";
    delete this.caption.dataset.step;
    const title = plan.diagram_title || plan.title || "";
    if (plan.src) this.offer(plan.src, title, { force: true });
    else if (this.diagram) this.offer(this.diagram.src, this.diagram.title, { force: true });
  }

  // 단계 점을 누름 — 그 단계를 다시 본다(보고는 그 대목부터 들려준다 — briefing.js)
  onDot(i) {
    this.manual = !!(this.plan && this.plan.ended);
    this._applyStep(i, true, true);
  }

  _resumePlan(plan) {
    const from = plan.start || 0;
    if (this.spot) this.spot.clear();
    this.plan = { ...this.plan, ended: undefined, userClosed: false };
    this.steps.forEach((s, i) => {
      if (i >= from) Object.assign(s, { recvAt: null, appliedAt: null, lagMs: null, speechLagMs: null, found: null, missing: [] });
    });
    this.step = -1;
    this.manual = false;
    [...this.stepsEl.children].forEach((b, j) => { b.classList.remove("on"); b.classList.toggle("done", j < from); });
    this.root.classList.add("explaining");
    this.caption.textContent = `이어서 설명할게요 — ${from + 1}단계부터`;
    delete this.caption.dataset.step;
    if (!this.isOpen && this.diagram) this.offer(this.diagram.src, this.diagram.title, { force: true });
  }

  // 앞단의 focus 사건 — 그 단계 말이 들리기 시작함
  async focus(planId, i) {
    if (!this.plan || this.plan.id !== planId || !this.steps[i]) return;
    const s = this.steps[i];
    s.recvAt = performance.now();
    if (i < this.step) this.outOfOrder++;
    if (this.drawing) await this.drawing; // 그림을 막 그리는 중이면 다 그린 뒤에(첫 단계)
    if (!this.plan || this.plan.id !== planId) return;
    if (!this.isOpen && !this.plan.userClosed && this.diagram) {
      if (!this.svg) await (this.drawing = this.draw());
      this.show();
    }
    this._applyStep(i, true);
  }

  _applyStep(i, animate, manual = false) {
    const s = this.steps[i];
    if (!s) return;
    this.step = i;
    const res = this.spot ? this.spot.apply(s.focus) : { found: 0, missing: s.focus };
    // 짚을 요소를 이 그림에서 하나도 못 찾으면 흐리게 두지 않는다 — 그림 전체가 보이고 카메라는 맞춤(찾지 못한 id 는 stats 에)
    if (this.spot && !res.found) this.spot.clear();
    [...this.stepsEl.children].forEach((b, j) => {
      b.classList.toggle("on", j === i);
      b.classList.toggle("done", j < i);
    });
    this.caption.textContent = s.say;
    this.caption.dataset.step = `${i + 1} / ${this.steps.length}`;
    if (this.isOpen) this.focusCamera(animate);
    if (manual || s.appliedAt !== null) return;
    requestAnimationFrame(() => {
      s.appliedAt = performance.now();
      s.lagMs = s.recvAt !== null ? Math.round(s.appliedAt - s.recvAt) : null;
      s.found = res.found;
      s.missing = res.missing;
      if (this.botStartedAt !== null && s.appliedAt - this.botStartedAt < 4000) s.speechLagMs = Math.round(s.appliedAt - this.botStartedAt);
    });
  }

  endPlan(planId, reason) {
    if (!this.plan || this.plan.id !== planId) return;
    this.plan = { ...this.plan, ended: reason };
    this.manual = false;
    this.root.classList.remove("explaining");
    if (this.spot) this.spot.clear();
    [...this.stepsEl.children].forEach((b) => b.classList.remove("on"));
    this.caption.textContent = reason === "done" ? "설명 끝 — 점을 누르면 그 단계를 다시 볼 수 있어요" : "설명을 멈췄어요 — 점을 누르면 그 단계를 다시 볼 수 있어요";
    delete this.caption.dataset.step;
    if (this.isOpen) this.fit(true);
  }

  // 앞 설명 계획을 지운다 — 무대에 다른 그림이 뜰 때(점 · 자막 · 강조 · 다시 보던 단계까지). 그 계획의 늦은 focus · focus-end 는 번호가 달라 버려진다
  _dropPlan() {
    if (this.spot) this.spot.clear();
    this.plan = null;
    this.step = -1;
    this.steps = [];
    this.manual = false;
    this.stepsEl.innerHTML = "";
    this.caption.textContent = "";
    delete this.caption.dataset.step;
    this.root.classList.remove("explaining");
  }

  noteBotSpeaking() {
    this.botStartedAt = performance.now();
  }

  stats() {
    const done = this.steps.filter((s) => s.appliedAt !== null);
    const missingSteps = done.filter((s) => s.focus.length && (s.missing.length || !s.found)).length;
    const { w, h, vw, vh } = this.size();
    return {
      open: this.isOpen, auto: this.auto, drawn: this.drawn, title: this.diagram?.title || "", cam: { ...this.cam }, fitK: this.fitK,
      // 전체 화면 보기 — 지금 상태 · 무대 보기 영역(px) · 그림 원래 크기 · 지금 배율로 그림이 보기 영역을 차지하는 몫 · 켜고 끈 기록
      big: this.big, fullscreen: fsEl() === document.documentElement, view: { w: vw, h: vh }, svg: { w, h },
      turnHint: this.root.classList.contains("turn-hint"),
      fill: { w: (w * this.cam.k) / vw, h: (h * this.cam.k) / vh }, bigLog: this.bigLog.map((x) => ({ ...x })),
      plan: this.plan ? { id: this.plan.id, n: this.steps.length, ended: this.plan.ended || null } : null, step: this.step,
      steps: this.steps.map(({ i, focus, recvAt, appliedAt, lagMs, speechLagMs, found, missing }) =>
        ({ i, focus, applied: appliedAt !== null, lagMs, speechLagMs, found, missing })),
      on: this.spot ? this.spot.on.length : 0,
      mismatches: missingSteps + this.outOfOrder,
    };
  }

  // ---- 손 · 글쇠 ------------------------------------------------------------------
  _bind() {
    $("stageClose").addEventListener("click", () => this.close(true));
    $("stageFit").addEventListener("click", () => this.fit(true));
    $("stageZoomIn").addEventListener("click", () => this.zoomBy(1.35));
    $("stageZoomOut").addEventListener("click", () => this.zoomBy(1 / 1.35));
    if (this.bigBtn) this.bigBtn.addEventListener("click", () => this.toggleBig());
    // 전체 화면 보기에서 돌아오기 — 창 가득이면 Esc(떠 있는 작은 창이 있으면 그 창 몫), 브라우저 전체 화면이면 브라우저가 Esc 로 끝낸 것을 따라
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this.big && !e.defaultPrevented && !dialogOpen()) this.exitBig("esc");
    });
    const onFs = () => { if (!fsEl() && this.big === "fullscreen") this.exitBig("esc"); };
    document.addEventListener("fullscreenchange", onFs);
    document.addEventListener("webkitfullscreenchange", onFs);
    this.reopenBtn.addEventListener("click", () => this.reopen());
    const v = this.view;
    const pts = new Map();
    let moved = 0, last = null, pinch = null;
    v.addEventListener("pointerdown", (e) => {
      v.setPointerCapture(e.pointerId);
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      moved = 0;
      last = { x: e.clientX, y: e.clientY };
      if (pts.size === 2) {
        const [a, b] = [...pts.values()];
        pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), k: this.cam.k };
      }
    });
    v.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      const vr = v.getBoundingClientRect();
      if (pts.size === 2 && pinch) {
        const [a, b] = [...pts.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        const f = (pinch.k * d) / pinch.d / this.cam.k;
        this.zoomAt(f, (a.x + b.x) / 2 - vr.left, (a.y + b.y) / 2 - vr.top, false);
        moved += 10;
        return;
      }
      const dx = e.clientX - last.x, dy = e.clientY - last.y;
      last = { x: e.clientX, y: e.clientY };
      moved += Math.abs(dx) + Math.abs(dy);
      if (moved > 4) this.setCam(this.cam.x + dx, this.cam.y + dy, this.cam.k, false);
    });
    const up = (e) => {
      const was = pts.has(e.pointerId);
      pts.delete(e.pointerId);
      if (pts.size < 2) pinch = null;
      if (was && moved <= 4 && e.type === "pointerup" && this.spot) {
        // 누름(끌기 아님) — 노드를 누르면 「이 부분 설명해 줘」
        const hit = this.spot.nodeAt(document.elementFromPoint(e.clientX, e.clientY));
        if (hit) this.onAsk(hit);
      }
    };
    v.addEventListener("pointerup", up);
    v.addEventListener("pointercancel", up);
    v.addEventListener("wheel", (e) => {
      e.preventDefault();
      const vr = v.getBoundingClientRect();
      if (e.ctrlKey || Math.abs(e.deltaY) >= Math.abs(e.deltaX)) {
        this.zoomAt(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0022)), e.clientX - vr.left, e.clientY - vr.top, false);
      } else {
        this.setCam(this.cam.x - e.deltaX, this.cam.y, this.cam.k, false);
      }
    }, { passive: false });
    v.addEventListener("dblclick", (e) => {
      const vr = v.getBoundingClientRect();
      this.zoomAt(1.6, e.clientX - vr.left, e.clientY - vr.top);
    });
    v.addEventListener("keydown", (e) => {
      if (e.key === "+" || e.key === "=") this.zoomBy(1.25);
      else if (e.key === "-") this.zoomBy(0.8);
      else if (e.key === "0") this.fit(true);
      else if (e.key === "Escape" && !this.big) this.close(true); // 전체 화면 보기면 Esc 는 「원래대로」(위 문서 글쇠)
    });
    let t = null;
    window.addEventListener("resize", () => {
      clearTimeout(t);
      t = setTimeout(() => {
        if (this._explaining()) this.focusCamera(false);
        else this.fit(false);
        this._turnHint(); // 휴대폰을 돌리면(전체 화면 보기) 안내를 다시 잼
      }, 120);
    });
  }
}
