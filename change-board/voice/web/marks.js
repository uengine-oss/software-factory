// 왼편에 띄운 것 위에 판서(aicto-sees-open-picture) — 무대의 그림 · 보드 · 카드 · 문서 · 그림 보기 · 옆 보드에 영상과 같은 도구로 그린다.
// - 그리는 층 · 도구 줄 · 장면 카드는 영상 검토(review.js)의 것이다. 여기서는 「무엇 위에 그리나」만 다르다.
// - 판서를 켠 순간의 모습을 그림으로 찍어(still.js) 앞단에 올린다. 화면이 스스로 바뀌거나 크기가 달라지면 찍어 둔 그림으로 바꿔 깔아 표시한 자리가 어긋나지 않는다.
//   그동안 끼운 보드의 1분 읽기는 쉰다(DashFrame.hold).
// - 앞단은 획과 겹친 요소를 찾아(voicefront/marks.py) AI CTO 에게 알리고, 넘기면 장면을 닫는다. 화면은 그 알림을 받아 판서를 걷는다.
import { Ink, inkTools } from "./review.js";
import { takeStill } from "./still.js";

const KEEP_MS = 600000; // 앞단이 「방금 표시한 것」으로 함께 넘기는 동안(review.py STAGE_FRESH)
const NODES = "g.node, g.cluster, .edgeLabel, text.messageText, text.actor";

export class StageMarks {
  constructor({ review, stage, panel, addLine }) {
    Object.assign(this, { review, stage, panel, addLine });
    this.drive = true; // 넘긴 장면이 회사 드라이브에도 올라가나(whoami)
    this.kept = null; // 「판서 끝」을 누르고 아직 넘기지 않은 장면 {rid, mid, at}
    this.cur = null; // {name, box, mid, rid, still, src}
    this.log = []; // 시험용
    this.tools = inkTools("mk", () => this.ink);
    this.places = {
      stage: { box: stage.view, bar: stage.root.querySelector(".stage-bar"), at: stage.root.querySelector(".stage-tools"), frame: stage.frame },
      panel: { box: panel.body, bar: panel.root.querySelector(".bp-bar"), at: null, frame: panel.frame },
    };
    for (const [name, p] of Object.entries(this.places)) {
      const b = p.btn = Object.assign(document.createElement("button"), { type: "button", id: `${name}Mark`, className: "mk-btn", title: "지금 보이는 화면에 표시하기", innerHTML: '<i aria-hidden="true"></i><span>판서</span>' });
      b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", () => (this.cur ? this.stop() : this.start(name)));
      if (p.at) p.at.insertBefore(b, p.at.firstChild); else p.bar.appendChild(b);
      p.ink = new Ink(p.box, () => this.changed(), {});
      for (const ev of ["pointerdown", "pointermove", "pointerup", "dblclick", "wheel"]) p.ink.c.addEventListener(ev, (e) => e.stopPropagation()); // 무대가 끌기 · 확대로 받지 않게
      new ResizeObserver(() => this.moved(name)).observe(p.box);
    }
    window.addEventListener("keydown", (e) => {
      if (e.key !== "Escape" || !this.cur) return;
      e.stopImmediatePropagation();
      e.preventDefault();
      this.stop();
    }, true);
    window.__marks = this;
  }

  get ink() { return this.cur ? this.places[this.cur.name].ink : null; }
  get drawing() { return !!this.cur; }

  // ---- 켜고 끄기 ----------------------------------------------------------------------------
  async start(name) {
    if (this.cur || !this.places[name].box.getClientRects().length) return;
    const p = this.places[name], b = p.box.getBoundingClientRect();
    const cur = this.cur = { name, box: p.box, mid: null, rid: null, still: null, src: name === "stage" ? this.stage.diagram?.src : "", w: b.width, h: b.height };
    p.frame.hold = true;
    this.tellOnce();
    Object.assign(p.ink, { aspect: b.width / b.height, thick: Math.max(1, 720 / b.width), textSize: Math.max(18, Math.min(26, b.width / 34)) / b.height, t0: performance.now() });
    if (name === "stage" && this.stage.briefMode) this.stage.brief?.pause(); // 주간 보고 — 표시하는 동안 발표를 멈춘다(「이어 듣기」로 이어진다)
    this.look(true);
    this.tools.setTool("pen");
    p.ink.setOn(true);
    return (cur.opening = this.begin(cur, p)); // 장면이 열리는 중 — 글을 보내기 전에 기다린다
  }

  async begin(cur, p) {
    const name = cur.name, things = this.things();
    const taking = this.take(cur);
    try {
      const d = await this.review.api("api/review/stage", { surface: name, target: things.target });
      if (d.state) Object.assign(cur, { state: d.state });
      cur.mid = d.mid;
      cur.rid = d.rid;
      this.tools.momentEl.textContent = d.mid;
      this.review.onMoment(d);
    } catch (e) {
      this.log.push(String(e.message || e));
      cur.failed = true;
      if (this.cur === cur) { this.addLine("sys", "판서를 시작하지 못했어요. 다시 눌러 주세요."); this.end(); }
      return;
    }
    if (this.cur !== cur) return this.close(cur); // 여는 사이에 끝냄
    this.watch(cur);
    await taking;
    await this.sendStill(cur, things);
    if (p.ink.strokes.length) this.changed();
  }

  // 처음 한 번 — 무엇이 남는지
  tellOnce() {
    try {
      if (localStorage.getItem("factory-voice.marks-told")) return;
      localStorage.setItem("factory-voice.marks-told", "1");
    } catch {}
    this.addLine("sys", "판서하는 동안의 화면과 말소리는 짧게 녹화해 AI CTO가 있는 맥에 30일 동안 보관한 뒤 지워요. " + (this.drive ? "고칠 점으로 넘긴 장면의 그림과 목소리가 담긴 녹화는 회사 구글 드라이브에도 올라가며, 30일이 지나도 저절로 지워지지 않아요." : "고칠 점으로 넘긴 장면의 그림과 목소리가 담긴 녹화는 이 컴퓨터에 따로 남고, 30일이 지나도 저절로 지워지지 않아요."));
  }

  async take(cur) {
    try { cur.still = await takeStill(cur.box); } catch (e) { this.log.push("still: " + (e.message || e)); cur.still = null; }
  }

  async sendStill(cur, things) {
    if (!cur.mid) return;
    const s = cur.still;
    try {
      await this.review.api("api/review/still", { rid: cur.rid, mid: cur.mid, jpg: s && s.send, holes: ((s && s.holes) || []).map(({ src, ...h }) => h), target: things.target, items: things.items, lines: (s && s.lines) || [], cut: things.cut });
      cur.sent = (cur.sent || 0) + 1;
    } catch (e) { this.log.push(String(e.message || e)); }
  }

  // forced — 그리던 화면이 바뀌어 표시를 남겨 둘 수 없음
  async stop(forced = false) {
    const cur = this.cur;
    if (!cur) return;
    this.ink.dropText();
    const strokes = this.ink.strokes.length;
    const ok = await this.landed(cur);
    if (this.cur !== cur) return;
    if (!ok && !cur.told) {
      cur.told = true;
      this.addLine("sys", forced ? "마지막 표시가 AI CTO에 전해지지 않았어요. 다시 표시해 주세요." : "표시가 AI CTO에 전해지지 않아 그대로 두었어요. 잠시 뒤 다시 끝내 주세요. 그래도 전하지 못하면 표시가 지워져요.");
      if (!forced) return;
    }
    this.end();
    if (strokes && ok && cur.mid) this.kept = { rid: cur.rid, mid: cur.mid, at: performance.now() };
    await this.close(cur);
    this.log.push(`end ${cur.mid} ${strokes}`);
  }

  async close(cur) {
    if (!cur.mid) return;
    try { this.review.onMoment(await this.review.api("api/review/close", { rid: cur.rid, mid: cur.mid })); } catch (e) { this.log.push(String(e.message || e)); }
  }

  // 화면만 걷는다
  end() {
    const cur = this.cur, p = this.places[cur.name];
    clearTimeout(this.upTimer);
    this.upTimer = 0;
    cur.stopWatch?.();
    p.ink.setOn(false);
    p.ink.clear(false);
    cur.img?.remove();
    this.look(false);
    this.cur = null;
    p.frame.hold = false;
    if (p.frame.readAt && Date.now() - p.frame.readAt > 60000) p.frame.refresh();
  }

  look(on) {
    const p = this.places[this.cur.name];
    p.bar.classList.toggle("marking", on);
    if (on) p.bar.appendChild(this.tools.row);
    this.tools.row.hidden = !on;
    this.tools.momentEl.textContent = "";
    p.box.classList.toggle("mk-on", on);
    p.btn.setAttribute("aria-pressed", String(on));
    p.btn.querySelector("span").textContent = on ? "판서 끝" : "판서";
  }

  // ---- 무엇 위에 --------------------------------------------------------------------------
  // 보이는 요소의 자리(판서 칸 기준 비율)와 지금 자리
  things(cur = this.cur) {
    const { name, box, w, h } = cur, R = box.getBoundingClientRect(), p = this.places[name];
    const ratio = (x) => ({ ...x, x: x.x / w, y: x.y / h, w: x.w / w, h: x.h / h });
    if (name === "panel" || this.stage.boardMode) {
      const got = p.frame.embed?.things?.(), f = p.frame.el.getBoundingClientRect();
      if (!got) return { target: { kind: "board" }, items: [], cut: true };
      return { ...got, items: got.items.map((x) => ratio({ ...x, x: x.x + f.left - R.left, y: x.y + f.top - R.top })) };
    }
    if (this.stage.briefMode) return this.sceneThings(ratio, R);
    const items = [];
    for (const n of box.querySelectorAll(NODES)) {
      const r = n.getBoundingClientRect(), text = (n.classList.contains("cluster") ? n.querySelector(".cluster-label") : n)?.textContent.replace(/\s+/g, " ").trim().slice(0, 80);
      if (text && r.right > R.left && r.left < R.right && r.bottom > R.top && r.top < R.bottom) items.push(ratio({ k: "node", n: text, c: "", id: n.getAttribute("data-id") || "", x: r.left - R.left, y: r.top - R.top, w: r.width, h: r.height }));
    }
    const veil = !!this.stage.brief?.veiled(); // 고객 비공개 물음의 답으로 온 그림 — 이름도 그림도 엔진에 알리지 않는다
    return { target: { kind: "diagram", change: "", title: veil ? "" : this.stage.diagram?.title || "" }, items: items.slice(0, 400), cut: veil };
  }

  // 주간 보고의 장면 — 일마다 key 가 있는 줄은 카드로 알려 비공개 일이면 앞단이 덮는다
  sceneThings(ratio, R) {
    const b = this.stage.brief, s = b?.scene, w = b?.where(true), items = [];
    if (!s || !w) return { target: { kind: "brief" }, items, cut: true };
    const root = this.stage.sceneEl, row = "[data-key]";
    for (const n of root.querySelectorAll(`${row}, h2, h3, button, p, li, figure`)) {
      const r = n.getBoundingClientRect(), own = n.matches(row), text = ((own && n.querySelector("strong, span")) || n).textContent.replace(/\s+/g, " ").trim().slice(0, 80);
      if (!text || !r.width || (!own && (n.closest(row) || n.querySelector(row))) || r.right < R.left || r.left > R.right || r.bottom < R.top || r.top > R.bottom) continue;
      items.push(ratio({ k: own ? "card" : /^H/.test(n.tagName) ? "head" : n.localName === "button" ? "button" : "text", n: text, c: own ? n.dataset.key : w.change, id: "", x: r.left - R.left, y: r.top - R.top, w: r.width, h: r.height }));
    }
    const cut = b.veiled() || (s.groups || []).some((g) => g.private); // 비공개 묶음의 이름은 가릴 수 없다
    return { target: { kind: "brief", change: w.change, title: w.title, view: s.kind === "work" ? w.level : "" }, items: items.slice(0, 400), cut };
  }

  // AI CTO 가 지금 화면을 보려고 청함(look_picture) — 판서를 켜지 않고 한 번 찍어 보낸다
  async peek(req) {
    const name = this.stage.isOpen ? "stage" : "panel", box = this.places[name].box, b = box.getBoundingClientRect();
    let body = { req, none: true };
    if (this.review.rid && !this.review.dlg.hidden) body = { req, video: true };
    else if (box.getClientRects().length && b.width > 1 && b.height > 1) {
      const things = this.things({ name, box, w: b.width, h: b.height });
      const s = await takeStill(box).catch((e) => { this.log.push("peek: " + (e.message || e)); return null; });
      body = { req, jpg: s && s.send, holes: ((s && s.holes) || []).map(({ src, ...h }) => h), target: things.target, items: things.items, lines: (s && s.lines) || [], cut: things.cut };
    }
    this.log.push("peek");
    await this.review.api("api/picture/screen", body).catch((e) => this.log.push(String(e.message || e)));
  }

  // ---- 붙들어 두기 ----------------------------------------------------------------------------
  watch(cur) {
    const p = this.places[cur.name], doc = cur.name === "panel" || this.stage.boardMode ? p.frame.el.contentDocument : null;
    const mo = new MutationObserver(() => this.moved(cur.name)), on = () => this.moved(cur.name);
    mo.observe(doc ? doc.documentElement : this.stage.briefMode ? this.stage.sceneEl : this.stage.canvas, { subtree: true, childList: true, characterData: true, attributes: true });
    doc?.addEventListener("scroll", on, true);
    cur.stopWatch = () => { mo.disconnect(); doc?.removeEventListener("scroll", on, true); };
  }

  // 밑에 있는 화면이 바뀌었다 — 아직 그린 것이 없으면 다시 찍고, 그렸으면 찍어 둔 모습을 깐다
  moved(name) {
    const cur = this.cur;
    if (!cur || cur.name !== name || !cur.mid) return;
    const ink = this.ink, b = cur.box.getBoundingClientRect(), sized = Math.abs(b.width - cur.w) > 1 || Math.abs(b.height - cur.h) > 1;
    if (!ink.strokes.length && !ink.cur && !ink.textInput) {
      clearTimeout(cur.again);
      cur.again = setTimeout(async () => {
        if (this.cur !== cur || ink.strokes.length || ink.cur) return;
        const r = cur.box.getBoundingClientRect();
        Object.assign(cur, { w: r.width, h: r.height });
        ink.aspect = r.width / r.height;
        ink.fit();
        const things = this.things();
        await this.take(cur);
        if (this.cur === cur) await this.sendStill(cur, things);
      }, 250);
      return;
    }
    if (cur.still && !cur.img) {
      cur.img = this.held(cur.still);
      cur.box.insertBefore(cur.img, ink.c);
      this.log.push(sized ? "held: size" : "held: changed");
    }
    if (cur.img) {
      const v = ink.rect();
      Object.assign(cur.img.firstChild.style, { left: `${v.x}px`, top: `${v.y}px`, width: `${v.w}px`, height: `${v.h}px` });
    }
  }

  // 찍어 둔 모습 — 다른 출처라 담지 못한 그림은 그 자리에 같은 주소로
  held(still) {
    const wrap = Object.assign(document.createElement("div"), { className: "rv-hold" }), inn = document.createElement("div"), pc = (x) => `${x * 100}%`;
    wrap.appendChild(inn);
    inn.appendChild(Object.assign(document.createElement("img"), { src: still.jpg, alt: "" }));
    for (const h of still.holes) {
      const im = Object.assign(document.createElement("img"), { src: h.src, alt: "" });
      Object.assign(im.style, { left: pc(h.x), top: pc(h.y), width: pc(h.w), height: pc(h.h), objectFit: h.fit,
        clipPath: `inset(${pc((h.v.y - h.y) / h.h)} ${pc((h.x + h.w - h.v.x - h.v.w) / h.w)} ${pc((h.y + h.h - h.v.y - h.v.h) / h.h)} ${pc((h.v.x - h.x) / h.w)})` });
      inn.appendChild(im);
    }
    return wrap;
  }

  // ---- 올리기 ------------------------------------------------------------------------------
  changed() {
    clearTimeout(this.upTimer);
    this.upTimer = setTimeout(() => { this.busy = this.upload(); }, 300);
  }

  async flush() {
    if (this.upTimer) { clearTimeout(this.upTimer); this.busy = this.upload(); }
    await this.busy;
  }

  // 화면의 획이 모두 앞단에 닿았나 — 닿지 않았으면 한 번 더 올려 본다
  async landed(cur) {
    if (!this.ink.strokes.length && !cur.saved && !this.upTimer) return true; // 모두 지웠으면 지운 것까지 닿아야 한다
    await cur.opening;
    await this.flush();
    const all = () => cur.saved === JSON.stringify(this.ink.strokes);
    if (this.cur === cur && !all()) await this.upload();
    return this.cur === cur ? all() : !cur.lost && !cur.failed;
  }

  // 글을 보내기 직전 — 그린 것이 앞단에 남아 있는지 본다. 없어졌으면 알리고 false(글을 보내지 않게)
  async ready() {
    const cur = this.cur, kept = this.kept;
    if (!cur) {
      // 「판서 끝」을 누른 뒤에도 넘기기 전까지는 표시가 글과 함께 가야 한다 — 그 사이 앞단이 다시 떴으면 알린다
      if (!kept || performance.now() - kept.at > KEEP_MS || !(await this.review.gone(kept))) return true;
      this.kept = null;
      this.addLine("sys", "AI CTO가 다시 켜지면서 판서가 사라졌어요. 판서 없이 글만 보내면 어느 곳을 말하는지 알 수 없어, 글은 보내지 않고 입력란에 그대로 두었어요. 다시 판서하거나, 글만 보내려면 보내기를 한 번 더 눌러 주세요.");
      return false;
    }
    const ok = await this.landed(cur);
    if (ok && this.cur === cur && cur.mid && this.ink.strokes.length && (await this.review.gone(cur)) && this.cur === cur) this.lost();
    if (cur.lost || cur.failed) this.addLine("sys", "쓴 글은 보내지 않고 입력란에 그대로 두었어요. 다시 표시한 뒤 보내 주세요.");
    else if (!ok) this.addLine("sys", "표시가 AI CTO에 전해지지 않았어요. 쓴 글은 보내지 않고 입력란에 그대로 두었어요. 잠시 뒤 다시 보내 주세요.");
    return ok && !cur.lost;
  }

  // 그린 것이 닿을 곳이 없다 — 묶음이 없거나(앞단이 다시 뜸) 장면이 닫힘(대화가 끝남). 넘겨서 닫힌 것은 onMoment 가 먼저 걷는다
  lost() {
    this.cur.lost = true;
    this.end();
    this.addLine("sys", "판서가 중간에 끊기고 화면의 표시가 지워졌어요. 표시가 AI CTO에 전해지지 않았을 수 있으니 「판서」를 다시 눌러 표시해 주세요.");
  }

  async upload() {
    this.upTimer = 0;
    const cur = this.cur;
    if (!cur || !cur.mid) return;
    const s = cur.still, strokes = this.ink.strokes.map((x) => ({ ...x }));
    const W = s ? s.w : Math.round(cur.w), H = s ? s.h : Math.round(cur.h);
    try {
      await this.review.api("api/review/ink", { rid: cur.rid, mid: cur.mid, strokes, png: strokes.length ? this.ink.png(W, H) : null });
      cur.saved = JSON.stringify(strokes);
      this.log.push(`ink ${strokes.length}`);
    } catch (e) {
      this.log.push(String(e.message || e));
      if (this.cur === cur && (e.status === 404 || e.status === 409)) this.lost();
    }
  }

  // ---- 바깥에서 알림 -----------------------------------------------------------------------
  // 음성 입력의 원문과 함께 넘어감
  reviewed(ids) {
    if (this.kept && ids.includes(this.kept.mid)) this.kept = null;
    if (this.cur && ids.includes(this.cur.mid)) this.end();
  }

  // 장면이 닫혔다(고칠 점을 넘김) — 판서를 걷는다
  onMoment(d) {
    if (this.kept && d.mid === this.kept.mid && (d.receipts || []).length) this.kept = null; // 실시간 대화로 넘어감
    if (this.cur && d.mid === this.cur.mid && d.rid === this.cur.rid && d.closed) {
      const cur = this.cur, now = JSON.stringify(this.ink.strokes), n = this.ink.strokes.length;
      this.end();
      if (n) Promise.resolve(this.busy).then(() => { if (cur.saved !== now) this.addLine("sys", "마지막 표시가 AI CTO에 전해지지 않았어요. 다시 표시해 주세요."); });
    }
  }

  // 무대가 열리고 · 닫히고 · 다른 것으로 바뀜
  stageChanged() {
    const cur = this.cur;
    if (!cur) return;
    const gone = cur.name === "stage" ? !this.stage.isOpen || this.stage.diagram?.src !== cur.src : this.stage.isOpen;
    if (gone) this.stop(true);
  }
}
