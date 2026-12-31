// 실시간 포커스 — Mermaid 가 그린 SVG 에서 설명 계획의 요소 id 를 찾아 그 단계의 요소를 강조한다.
// 강조: 짚은 요소만 테두리 · 맥박(나머지는 흐리게 하지 않고 평소 모습 그대로) · 간선 흐름 애니메이션(CSS — stage.css). 카메라(확대 · 이동)는 stage.js 가 한다.
//
// 계획의 id(그림 원문 그대로 — voicefront/diagram.py 와 같은 약속)
//   흐름도: 노드 `GW` · 묶음(subgraph) `Mac` · 간선 `A-->B`(화살표 모양 상관없음 · 거꾸로 써도 찾음 · 두 번째 간선 `A-->B#2`)
//   순서도: 참여자 `P` · 메시지 `msg:3`(위에서 세 번째 화살표)
//   클래스도 · 상태도: 이름 · 관계 `A-->B`
// SVG 와 잇는 법은 indexSvg 위 설명(Mermaid 13 의 data-id).
// 두 강조 노드 사이의 간선은 계획에 없어도 함께 강조한다(흐름이 보이게).

const ARROW = /^(.+?)\s*<?(?:-+\.*-*|=+|~+)>?\s*(.+?)(#\d+)?$/;

// 계획 id → 간선이면 {a, b, nth}
export function parseEdge(id) {
  const s = String(id || "").trim();
  if (!s || s.startsWith("msg:")) return null;
  const m = s.match(ARROW);
  if (!m || !/[-=~]/.test(s.slice(m[1].length, s.length - m[2].length - (m[3] || "").length))) return null;
  return { a: m[1].trim(), b: m[2].trim(), nth: m[3] ? parseInt(m[3].slice(1), 10) : 1 };
}

// 상태도 전이는 SVG 에 이름 없이 차례 번호(data-id edge0, edge1 …)로만 있다 — 원문의 전이 줄 차례로 잇는다
function stateTransitions(src) {
  const out = [];
  for (const raw of String(src || "").split("\n")) {
    const m = raw.trim().match(/^(\[\*\]|[A-Za-z0-9_][\w.-]*)\s*-->\s*(\[\*\]|[A-Za-z0-9_][\w.-]*)\s*(?::.*)?$/);
    if (m) out.push([m[1], m[2]]);
  }
  return out;
}

// 그림 하나의 찾기 표 — 노드 · 간선 · 묶음 · 메시지. Mermaid 13 은 요소마다 data-id 를 단다(화면 시험 · 12-19 확인):
//   노드 g.node[data-id=<id>] · 묶음 g.cluster[data-id=<id>] · 흐름도 간선 g.edge[data-id=L_<A>_<B>_<n>](+ g.edgeLabel 같은 data-id)
//   클래스 관계 g.edge[data-id=id_<A>_<B>_<n>] · 상태 전이 g.transition[data-id=edge<n>](원문 차례)
//   순서도 참여자 [data-id=<id>](상자 · 글 · 세로줄) · 메시지 g.message(차례 — msg:1 부터) · 메모 g.note-over
export function indexSvg(svg, src = "") {
  const nodes = new Map(); // id → [요소]
  const edges = []; // {a, b, n, els: [요소]}
  const groups = new Map();
  const messages = []; // [요소들] (1부터 msg:1)
  const all = new Set();
  const add = (map, k, el) => {
    if (!k) return;
    if (!map.has(k)) map.set(k, []);
    map.get(k).push(el);
    all.add(el);
  };
  const kind = svg.getAttribute("class") || "";
  // 노드(흐름도 · 클래스 · 상태)
  svg.querySelectorAll("g.node[data-id]").forEach((g) => {
    const k = g.getAttribute("data-id");
    if (k === "root_start" || k === "root_end") { all.add(g); return; }
    add(nodes, k, g);
  });
  svg.querySelectorAll("g.cluster[data-id]").forEach((g) => add(groups, g.getAttribute("data-id"), g));
  // 간선
  const edgeEls = new Map(); // data-id → [요소]
  svg.querySelectorAll("g.edge[data-id], g.transition[data-id], g.edgeLabel[data-id], path[data-id^='L_']").forEach((el) => {
    const k = el.getAttribute("data-id");
    if (!edgeEls.has(k)) edgeEls.set(k, []);
    edgeEls.get(k).push(el);
  });
  const nodeIds = [...nodes.keys()].sort((x, y) => y.length - x.length); // 긴 id 먼저(밑줄이 든 id 가름)
  const split = (body) => { // "<a>_<b>_<n>" → [a, b, n]
    for (const x of nodeIds) {
      if (!body.startsWith(x + "_")) continue;
      const rest = body.slice(x.length + 1);
      for (const y of nodeIds) {
        if (rest.startsWith(y + "_") && /^\d+$/.test(rest.slice(y.length + 1))) return [x, y, parseInt(rest.slice(y.length + 1), 10)];
      }
    }
    return null;
  };
  const trans = /statediagram|mermaid-state/.test(kind) ? stateTransitions(src) : [];
  for (const [k, els] of edgeEls) {
    let hit = null;
    if (k.startsWith("L_")) hit = split(k.slice(2));
    else if (k.startsWith("id_")) hit = split(k.slice(3));
    else if (/^edge\d+$/.test(k)) {
      const t = trans[parseInt(k.slice(4), 10)];
      if (t) hit = [t[0], t[1], parseInt(k.slice(4), 10)];
    }
    els.forEach((el) => all.add(el));
    if (hit) edges.push({ a: hit[0], b: hit[1], n: hit[2], els });
  }
  edges.sort((x, y) => x.n - y.n);
  // 순서도
  if (/mermaid-sequence/.test(kind)) {
    svg.querySelectorAll("[data-id]").forEach((el) => {
      const c = el.getAttribute("class") || "";
      if (/participant|actor/.test(c)) add(nodes, el.getAttribute("data-id"), el);
    });
    svg.querySelectorAll("g.message").forEach((g) => { messages.push([g]); all.add(g); });
    svg.querySelectorAll("g.note-over, g.note, g[class*='note']").forEach((g) => all.add(g));
  }
  return { nodes, edges, groups, messages, all: [...all] };
}

// 계획 id 들 → 강조할 요소 · 찾지 못한 id
export function resolve(index, ids) {
  const on = new Set();
  const missing = [];
  const focusedNodes = new Set();
  for (const raw of ids || []) {
    const id = String(raw || "").trim();
    if (!id) continue;
    if (id.startsWith("msg:")) {
      const els = index.messages[parseInt(id.slice(4), 10) - 1];
      if (els) els.forEach((e) => on.add(e));
      else missing.push(id);
      continue;
    }
    if (index.nodes.has(id)) {
      index.nodes.get(id).forEach((e) => on.add(e));
      focusedNodes.add(id);
      continue;
    }
    if (index.groups.has(id)) {
      index.groups.get(id).forEach((e) => on.add(e));
      continue;
    }
    const e = parseEdge(id);
    if (e) {
      let list = index.edges.filter((x) => x.a === e.a && x.b === e.b);
      if (!list.length) list = index.edges.filter((x) => x.a === e.b && x.b === e.a);
      const hit = list[e.nth - 1];
      if (hit) { hit.els.forEach((x) => on.add(x)); continue; }
    }
    missing.push(id);
  }
  // 두 강조 노드 사이의 간선도
  for (const x of index.edges) {
    if (focusedNodes.has(x.a) && focusedNodes.has(x.b)) x.els.forEach((el) => on.add(el));
  }
  return { on: [...on], missing };
}

// 그림 하나에 강조를 입히고 벗기는 손잡이
export class Spotlight {
  constructor(svg, src = "") {
    this.svg = svg;
    this.index = indexSvg(svg, src);
    this.on = [];
  }

  apply(ids) {
    const { on, missing } = resolve(this.index, ids);
    this.clear(false);
    this.svg.classList.add("vf-spot");
    for (const el of on) {
      el.classList.add("vf-on");
      const c = el.getAttribute("class") || "";
      if (/(^|\s)(edge|transition|message)(\s|$)/.test(c) || el.tagName.toLowerCase() === "path") el.classList.add("vf-flow");
    }
    this.on = on;
    return { found: on.length, missing };
  }

  clear(all = true) {
    for (const el of this.index.all) el.classList.remove("vf-on", "vf-flow");
    if (all) this.svg.classList.remove("vf-spot");
    this.on = [];
  }

  // 강조 요소들이 차지하는 자리 — 그림 좌표(viewBox 왼쪽 위 기준, 그림을 1:1 로 그렸을 때의 px). 카메라가 씀.
  // 화면 좌표로 재면 카메라가 움직이는 동안(전환 애니메이션) 값이 흔들리므로 SVG 안의 좌표로 잰다.
  box() {
    if (!this.on.length) return null;
    const sc = this.svg.getScreenCTM();
    if (!sc) return null;
    const inv = sc.inverse();
    const vb = this.svg.viewBox.baseVal;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const el of this.on) {
      if (typeof el.getBBox !== "function" || typeof el.getScreenCTM !== "function") continue;
      let b;
      try { b = el.getBBox(); } catch { continue; }
      if (!b || (!b.width && !b.height)) continue;
      const m = inv.multiply(el.getScreenCTM());
      for (const [px, py] of [[b.x, b.y], [b.x + b.width, b.y], [b.x, b.y + b.height], [b.x + b.width, b.y + b.height]]) {
        const p = new DOMPoint(px, py).matrixTransform(m);
        x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y); x1 = Math.max(x1, p.x); y1 = Math.max(y1, p.y);
      }
    }
    return x0 === Infinity ? null : { x: x0 - vb.x, y: y0 - vb.y, width: x1 - x0, height: y1 - y0 };
  }

  // 사람이 누른 요소 → 그 노드의 id · 이름표(「이 부분 설명해 줘」)
  nodeAt(target) {
    const g = target && target.closest && target.closest("g.node, g.cluster, [data-id]");
    if (!g) return null;
    for (const [k, els] of this.index.nodes) if (els.includes(g)) return { id: k, label: (g.textContent || k).trim().replace(/\s+/g, " ") };
    for (const [k, els] of this.index.groups) if (els.includes(g)) return { id: k, label: (g.textContent || k).trim().replace(/\s+/g, " ").slice(0, 40) };
    return null;
  }
}
