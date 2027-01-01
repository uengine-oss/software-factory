// 띄운 그림을 함께 보기(aicto-sees-open-picture) — 「그림 보기」(dashboard/pics.js)에 뜬 그림을 앞단에 알리고, AI CTO 가 보는지를 그 화면에 돌려준다.
// - 그림 자체는 보내지 않는다. 드라이브 파일 번호 · 이름 · 몇 번째인지만 알리면 앞단(voicefront/pictures.py)이 원본을 찾아 엔진에 넘긴다.
// - 무대가 열려 있으면 옆 보드는 가려진다 → 지금 보이는 쪽의 그림만 「띄운 그림」이다.
// - 말로 띄우기(picture-show): 이미 그림 보기가 열린 화면 → 보이는 옆 보드 → 무대(그 change 의 자세히) 차례로 고른다.
import { boardSrc } from "./boardview.js";

const READY_MS = 12000;
const GONE_MS = 700; // 끊긴 뒤 앞단이 세션을 닫을 틈

// 그림 보기가 드라이브에서 받지 못한 그림 — 앞단이 이 맥에서 찾아 준다. original 이면 드라이브 · 시트까지
function picFetcher(headers) {
  let shut = false; // 밖에서 접속한 화면 — 다시 묻지 않는다
  return async (id, original, key) => {
    if (shut) return { why: "none" };
    try {
      const r = await fetch(`api/picture/file?id=${encodeURIComponent(id)}&key=${encodeURIComponent(key || "")}&far=${original ? 1 : 0}`, { headers: headers(), cache: "no-store" });
      if (r.status === 403) shut = true;
      return r.ok ? { blob: await r.blob() } : { why: "none" };
    } catch {
      return { why: "none" };
    }
  };
}

export class Pictures {
  constructor({ headers, postJson, host, stage, panel, marks }) {
    Object.assign(this, { postJson, stage, panel, marks });
    this.open = {}; // 화면 이름(stage · panel) → 띄운 그림
    this.last = "";
    this.n = 0;
    this.heard = 0; // 앞단의 알림을 받은 보내기 차례 — 늦게 온 「보내는 중」이 「보고 있음」을 덮지 않게
    this.sent = []; // 시험용
    host.pic = picFetcher(headers);
    host.onPicture = (name, st) => {
      this.open[name] = st;
      if (st && name !== this.where()) return;
      this.send();
    };
    window.__pictures = this;
  }

  where() { return this.stage.isOpen ? "stage" : "panel"; }
  get now() { return this.open[this.where()] || null; }
  frame(name = this.where()) { return name === "stage" ? this.stage.frame : this.panel.frame; }

  // 무대를 닫으면 그 안의 그림도 닫는다. 무대가 옆 보드를 덮거나 비키면 보이는 그림이 달라진다
  stageChanged() {
    if (!this.stage.isOpen && this.open.stage) this.frame("stage").pictures?.close();
    this.send();
  }

  // force: 새 연결 — 앞단은 무엇이 떠 있는지 모른다
  async send(force = false) {
    const st = this.now, sig = JSON.stringify(st && { ...st, req: "" });
    if (!force && sig === this.last && !(st && st.req)) return;
    if (!st && !force && !this.last) return; // 처음부터 아무것도 띄우지 않음
    this.last = sig;
    const name = this.where(), n = ++this.n;
    const body = st ? { open: true, ...st, at: Date.now() } : { open: false, at: Date.now() };
    this.sent.push(body);
    const r = await this.postJson("api/picture", body).catch(() => null);
    if (n === this.n && st && !(this.heard === n && r && r.state === "wait")) this.see(name, r && r.ok ? r : { state: "no", text: "AI CTO와 연결이 안 돼 그림을 못 봐요" });
  }

  see(name, d) { this.frame(name).pictures?.see({ state: d.state, text: d.text }); }

  gone() { setTimeout(() => { if (this.now) this.send(true); }, GONE_MS); }

  onMessage(d) {
    if (d.type === "picture") {
      const st = this.now;
      if (st && (st.id || "") === (d.id || "")) { this.heard = this.n; this.see(this.where(), d); }
      return true;
    }
    if (d.type !== "picture-show") return false;
    this._show(d);
    return true;
  }

  async _show(d) {
    await this.marks?.stop(); // 판서를 걷어야 새 그림이 보인다
    if (d.op === "close") return void this.frame().pictures?.close();
    if (d.op === "go") return void this.frame().pictures?.go(d.i, d.req);
    if (!this.now && (this.stage.isOpen || !this._panelShown())) {
      await this.stage.openBoard(boardSrc("detail", { key: d.key }), "");
    }
    const f = this.frame();
    f.start();
    await Promise.race([f.ready, new Promise((ok) => setTimeout(ok, READY_MS))]);
    f.pictures?.openList(d.items, d.i, d.req);
  }

  _panelShown() {
    const b = this.panel.frame.el.getBoundingClientRect();
    return b.width > 320 && b.height > 240;
  }
}
