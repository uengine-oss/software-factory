// 보드 보기(V-1219-12) — change 보드 대시보드의 화면을 **그대로** 무대에 띄운다(약속 v1.33 voice-front-dashboard-parity).
// - 무대(stage.js)를 그대로 물려받는다(BoardStage extends Stage): 열기 · 닫기 · 크게 보기 · 단계 점 · 설명 계획.
//   무대는 그림 원문(src) 하나로 무엇을 그릴지 안다 — `board:{"filter":…,"view":…}` 이면 보드, 아니면 Mermaid 그림(그대로 Stage).
// - 보드는 여기서 그리지 않는다: 같은 앱의 /dash/(dashboard/ 의 화면 코드 — voicefront/dash.py)를 끼우고 보기 · 거르기 · 짚기만 시킨다(dashframe.js).
//   대시보드에 새로 생긴 것은 저절로 여기에도 있다. (앞 판은 칸반 · 목록 · 자세히를 따로 그려 대시보드보다 뒤처졌다.)
// - 요소 id(설명 계획의 focus — boardspec.py 와 같은 약속): col: · card: · bar: · kind: · req: · field: · ask: · value: — 찾는 곳은 dashboard/local.js.
// - 화면에서 사람이 바꾼 보기는 이 화면에서만이다 — 엔진의 설명 계획은 자기가 띄운 보기 원문(plan.src)을 다시 연다.
import { DashFrame } from "./dashframe.js";
import { Stage } from "./stage.js";

const PREFIX = "board:";
export const isBoardSrc = (s) => typeof s === "string" && s.startsWith(PREFIX);
export function parseBoardSrc(s) {
  try {
    const d = JSON.parse(s.slice(PREFIX.length));
    return d && typeof d === "object" ? { view: String(d.view || ""), filter: d.filter && typeof d.filter === "object" ? d.filter : {} } : null;
  } catch {
    return null;
  }
}
// 앞단(boardspec.board_src)과 같은 글 — 키 정렬 · 빈칸 없음 · 한글 그대로(같은 보기면 같은 원문 → 무대가 「같은 그림」으로 앎)
function sortKeys(v) {
  if (Array.isArray(v)) return v.map(sortKeys);
  if (v && typeof v === "object") return Object.fromEntries(Object.keys(v).sort().map((k) => [k, sortKeys(v[k])]));
  return v;
}
export function boardSrc(view, filter) {
  const f = {};
  for (const [k, v] of Object.entries(filter || {})) if (v !== undefined && v !== null && v !== "" && !(Array.isArray(v) && !v.length) && v !== false) f[k] = v;
  return PREFIX + JSON.stringify(sortKeys({ view, filter: f }));
}

export const STAGE_CLS = { "접수": "recv", "proposal 검토": "gate", "spec 검토": "gate", "design 검토": "gate", "구현 중": "work", "검수 대기": "review", "판단 보류": "hold",
  "병합 실패": "fail", "스펙 반영 대기": "spec", "종료": "done", "버림": "drop" };
const VIEW_KO = { kanban: "칸반", list: "목록", detail: "자세히", throughput: "처리 현황", requests: "요청", values: "가치 창출", asks: "승인 요청", atlas: "아키텍처" };

// ---- 작은 도구 -------------------------------------------------------------------
export function el(tag, attrs, kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "text") n.textContent = v;
    else if (k === "class") n.className = v;
    else if (k === "style") n.style.cssText = v;
    else n.setAttribute(k, v === true ? "" : String(v));
  }
  add(n, kids);
  return n;
}
function add(n, kids) {
  for (const k of [].concat(kids == null ? [] : kids)) {
    if (k == null || k === false) continue;
    if (Array.isArray(k)) add(n, k);
    else n.appendChild(typeof k === "object" ? k : document.createTextNode(String(k)));
  }
  return n;
}

// ---- 강조(focus.js Spotlight 와 같은 손잡이 — 짚기 · 스크롤은 끼운 화면이 한다) -------------------------------
export class DashSpot {
  constructor(frame) { this.frame = frame; this.on = []; }
  apply(ids) {
    const r = this.frame.mark((ids || []).map((x) => String(x || "").trim()).filter(Boolean));
    this.on = r.found;
    return { found: r.found.length, missing: r.missing };
  }
  clear() { this.frame.clear(); this.on = []; }
  box() { return null; }
  nodeAt() { return null; }
}

// ---- 무대 ------------------------------------------------------------------------
export class BoardStage extends Stage {
  // opts: Stage 의 것 + host(DashHost — dashframe.js)
  constructor(opts = {}) {
    super(opts);
    this.frame = new DashFrame("stage", opts.host, this.view, {
      // 사람이 끼운 화면에서 보기를 바꿨다 — 앞 설명의 점 · 자막 · 강조를 지운다(다른 그림이 뜰 때와 같음)
      onMoved: (label) => {
        if (!this.boardMode) return;
        if (label) this.titleEl.textContent = label;
        if (this.plan) this._dropPlan();
        this.onDrawn();
      },
      onOpen: () => this.onDrawn(),
      onClose: () => this.onDrawn(),
      onEscape: () => (this.big ? this.exitBig("esc") : this.close(true)) });
    this.frame.el.hidden = true;
    this.shows = 0;
    window.__board = this;
  }

  get boardMode() {
    return !!(this.diagram && isBoardSrc(this.diagram.src));
  }

  _framed() {
    return !!(this.svg && this.svg === this.frame.el);
  }

  // 같은 보기를 다시 띄워 달라는 것도 그 보기로 되돌린다(그 사이 사람이 끼운 화면에서 다른 곳을 볼 수 있음)
  async offer(src, title, opts = {}) {
    if (opts.force && isBoardSrc((src || "").trim())) this.svg = null;
    return super.offer(src, title, opts);
  }

  openBoard(src, title) {
    return this.offer(src, title || "", { force: true });
  }

  async draw() {
    const on = this.boardMode;
    this.root.classList.toggle("board-mode", on);
    this.frame.el.hidden = !on;
    this.canvas.hidden = on;
    if (!on) return super.draw();
    const d = this.diagram;
    const spec = parseBoardSrc(d.src);
    this.titleEl.textContent = d.title || (spec ? VIEW_KO[spec.view] : "") || "보드";
    this.shows++;
    this.zoomK = 1;
    this.frame.zoom(1);
    if (spec) await this.frame.show(spec.view, spec.filter);
    if (!this.diagram || this.diagram.src !== d.src) return; // 받는 사이에 다른 그림으로 바뀜
    this.svg = this.frame.el; // 무대의 「그린 것」 자리(Stage 는 이것이 있으면 그려진 것으로 봄)
    this.spot = new DashSpot(this.frame);
    this.drawn++;
    this.onDrawn();
    if (this._explaining() || (this.manual && this.step >= 0)) this._applyStep(this.step, false, this.manual);
  }

  async redraw() {
    if (!this.boardMode) await super.redraw(); // 보드의 밝기는 끼운 화면이 맞춘다
  }

  // ---- 카메라 — 끼운 화면은 제 스크롤로 움직인다. 단추(축소 · 맞춤 · 확대)만 글자 크기를 바꾼다 -----------------------
  size() {
    if (!this._framed()) return super.size();
    const vw = this.view.clientWidth || 1, vh = this.view.clientHeight || 1;
    return { w: vw, h: vh, vw, vh };
  }
  fitScale() { return this._framed() ? (this.fitK = 1) : super.fitScale(); }
  fit(animate = true) { if (this._framed()) this._zoom(1); else super.fit(animate); }
  focusCamera(animate = true) { if (!this._framed()) super.focusCamera(animate); }
  zoomBy(f) { if (this._framed()) this._zoom(Math.max(0.6, Math.min(1.8, (this.zoomK || 1) * (f > 1 ? 1.15 : 1 / 1.15)))); else super.zoomBy(f); }
  _zoom(k) {
    this.zoomK = k;
    this.cam = { x: 0, y: 0, k };
    this.frame.zoom(k);
  }

  stats() {
    const s = super.stats();
    s.board = this._framed() ? { view: (parseBoardSrc(this.diagram.src) || {}).view, shows: this.shows } : null;
    return s;
  }
}

// ---- 대화의 보드 카드(엔진 show_board · say --board) — 「무대에서 보기」로 다시 연다 --------------------------------
export function boardLine(addLine, stage, d, { passive = false, name = "AI CTO" } = {}) {
  const li = addLine("doc board-line" + (passive ? " replay" : ""), "", `${name} · 보드`);
  li.querySelector(".text")?.remove();
  li.dataset.src = d.src || "";
  li.appendChild(el("div", { class: "doc-title", text: d.title || "보드" }));
  if (d.summary) li.appendChild(el("div", { class: "text", text: d.summary }));
  const btn = el("button", { type: "button", class: "wide-btn", text: "무대에서 보기" });
  btn.addEventListener("click", () => stage.openBoard(d.src, d.title));
  li.appendChild(btn);
  if (isBoardSrc(d.src)) stage.offer(d.src, d.title || "", passive ? { passive: true } : { force: true });
  return li;
}
