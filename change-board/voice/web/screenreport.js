// 화면의 보고 — 지금 무대 · 옆 보드에 무엇이 떠 있는지 앞단에 알린다(POST api/screen → voicefront/screenctx.py).
// 사람이 무대를 닫거나 끼운 보드에서 다른 카드 · 아키텍처로 옮긴 것은 화면만 안다. 바뀐 때만, 연결돼 있을 때만 보낸다(화면의 글은 보내지 않고 자리만).
const DELAY = 250;

export class ScreenReport {
  constructor({ postJson, connected, stage, panel, briefing }) {
    Object.assign(this, { postJson, connected, stage, panel, briefing });
    this.last = "";
    this.sent = []; // 시험용
    window.__screen = this;
  }

  build() {
    const s = this.stage, d = s.diagram;
    const open = !!(s.isOpen && d);
    const brief = (open && this.briefing?.where()) || undefined, hide = brief?.private; // 주간 보고의 비공개 일 — 그림의 원문과 제목도 보내지 않는다
    return {
      stage: open ? { open, src: hide ? "" : d.src, title: hide ? "" : d.title || "", where: s.boardMode ? s.frame.where() : null, brief } : { open: false },
      panel: { where: this.panel.frame.where() },
    };
  }

  changed() {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.send(), DELAY);
  }

  // 곧 이 화면에 대해 묻는다 — 엔진에 닿을 때까지 기다린다. 닿았으면 true
  async tell() { return !!(await this.send(true, true))?.told; }

  // force: 새 연결 — 앞단은 새 세션이라 다시 알린다
  async send(force = false, now = false) {
    if (!this.connected()) return;
    const body = this.build(), sig = JSON.stringify(body);
    if (!force && sig === this.last) return;
    this.last = sig;
    this.sent.push(body);
    try {
      const r = await this.postJson("api/screen", now ? { ...body, now } : body);
      if (!r || !r.ok) this.last = "";
      return r;
    } catch {
      this.last = "";
    }
  }
}
