// 늘 보이는 change 보드 · 대화 맥락.
// - PC(1000px 넘음): 왼쪽 보드 · 오른쪽 대화. 그림 · 보드 무대가 열리면 무대가 보드 자리를 덮고, 닫으면 돌아온다.
//   좁은 화면(휴대폰): 머리 아래 「보드 · 대화」 탭(아래 입력 · 마이크 줄은 늘 보임 — 보드를 보며 말할 수 있게).
// - 보드는 대시보드의 화면 그대로(dashframe.js — /dash/). 거르기 · 보기 · 자세히 · 결정 단추 · 1분마다 다시 읽기는 모두 그 화면의 것이다.
// - 카드를 누르면(자세히가 열리면) 대화 맥락이 된다(POST api/context). 대화 위 칩 「맥락 · key — 제목」, 「해제」를 누르면 풀림.
//   맥락은 앞단이 대화 기록에 남겨(새로 고침 · 다시 연결에도) 엔진 · 도구 · 작업 채팅 줄에 함께 간다(voicefront/convctx.py).
import { el } from "./boardview.js";
import { DashFrame } from "./dashframe.js";
import { installCollapse } from "./boardcollapse.js"; // 보드 접기

export class BoardPanel {
  // deps: host(DashHost) · fetchJson(path) · postJson(path, body)
  constructor({ app, deps }) {
    this.app = app;
    this.deps = deps;
    this.ctx = null; // {key, title, stage}
    this.openKey = null; // 보드에서 자세히를 연 change
    this.asked = false;
    this._build();
    this.collapse = installCollapse(this); // 접기 단추 · 접힌 띠(boardcollapse.js)
    app.classList.add("has-board");
    this.app.dataset.tab = "chat"; // 좁은 화면의 첫 탭은 대화(넓은 화면은 둘 다 보임)
    this.tabBoard.setAttribute("aria-selected", "false");
    this.tabChat.setAttribute("aria-selected", "true");
    window.__panel = this;
  }

  // ---- 화면 틀 ---------------------------------------------------------------------
  _build() {
    this.talk = el("button", { type: "button", class: "bp-btn bp-talk", hidden: true, text: "이 change 로 대화 →" });
    this.body = el("div", { class: "bp-body" });
    this.root = el("section", { class: "bp glass", id: "boardPanel", "aria-label": "change 보드" }, [
      el("div", { class: "bp-bar" }, [el("h2", { class: "bp-title", text: "change 보드" }), this.talk]),
      this.body,
    ]);
    this.app.insertBefore(this.root, document.querySelector(".log"));
    this.frame = new DashFrame("panel", this.deps.host, this.body, {
      onOpen: (key) => { this.openKey = key; this.talk.hidden = false; this.select(key, { fromBoard: true }); this.deps.onMoved?.(); },
      onClose: () => { this.openKey = null; this.talk.hidden = true; this.deps.onMoved?.(); },
      onMoved: () => this.deps.onMoved?.(), // 사람이 보기를 바꿈 — 지금 화면
      onData: (n) => {
        this.collapse?.update({ ok: true, data: { columns: Object.entries(n).map(([stage, k]) => ({ stage, n: k })) } }); // 접힌 띠의 한 줄 요약
        this.frame.pick(this.ctx && this.ctx.key);
      },
      busy: () => !!this.collapse?.collapsed && !this._narrow(), // 접힌 띠의 수도 새것으로
    });
    // 좁은 화면 탭(보드 · 대화) — 머리 아래
    this.tabChat = el("button", { type: "button", class: "bp-tab", "data-tab": "chat" }, ["대화", el("i", { class: "bp-dot", hidden: true })]);
    this.tabBoard = el("button", { type: "button", class: "bp-tab", "data-tab": "board", text: "보드" });
    this.tabBrief = el("button", { type: "button", class: "bp-tab", "data-tab": "brief", text: "주간 보고" }); // 누르면 보고를 연다(briefing.js)
    this.tabs = el("nav", { class: "bp-tabs glass", role: "tablist", "aria-label": "보드 · 대화 · 주간 보고" }, [this.tabBoard, this.tabChat, this.tabBrief]);
    this.app.insertBefore(this.tabs, document.querySelector(".log"));
    // 대화 맥락 칩 — 대화 위(맨 위에 붙어 있음)
    this.chipText = el("span", { class: "ctx-text" });
    this.chip = el("div", { class: "ctx-chip glass", id: "ctxChip", role: "status", hidden: true }, [
      el("span", { class: "ctx-h", text: "맥락" }), this.chipText,
      el("button", { type: "button", class: "ctx-all", text: "해제", title: "맥락 풀기 — 공장 전체로", "aria-label": "맥락 해제 — 공장 전체로" }),
    ]);
    const log = document.querySelector(".log");
    log.insertBefore(this.chip, log.firstChild);
    this.talk.addEventListener("click", () => this.setTab("chat"));
    this.chip.querySelector(".ctx-all").addEventListener("click", () => this.select(null));
    this.tabs.addEventListener("click", (e) => { const t = e.target.closest("[data-tab]"); if (!t) return; if (t === this.tabBrief && this.deps.onBrief?.() === true) return; this.setTab(t.dataset.tab); });
    // 좁은 화면에서 보드 탭을 보는 동안 새 말 · 카드가 오면 대화 탭에 점
    new MutationObserver(() => { if (this.app.dataset.tab === "board" && this._narrow()) this.tabChat.querySelector(".bp-dot").hidden = false; })
      .observe(document.getElementById("lines"), { childList: true });
  }

  _narrow() {
    return window.matchMedia("(max-width: 999px)").matches;
  }

  setTab(tab) {
    this.app.dataset.tab = tab;
    this.tabBoard.setAttribute("aria-selected", String(tab === "board"));
    this.tabChat.setAttribute("aria-selected", String(tab === "chat"));
    this.tabBrief.setAttribute("aria-selected", String(tab === "brief"));
    if (tab === "chat") {
      this.tabChat.querySelector(".bp-dot").hidden = true;
      const log = document.querySelector(".log");
      log.scrollTop = log.scrollHeight;
    }
  }

  // 접속 키를 확인한 뒤(app.js whoami) — 처음이면 끼운 화면을 열고, 앞 대화의 맥락(기록)을 칩으로
  async refresh() {
    this.frame.refresh();
    if (this.asked) return;
    this.asked = true;
    const c = await this.deps.fetchJson("api/context", { auto: true }).catch(() => null);
    if (c && c.key && !this.ctx) this.setContext(c);
  }

  // ---- 대화 맥락 ----------------------------------------------------------------------
  async select(key, { fromBoard = false } = {}) {
    let r;
    try {
      r = await this.deps.postJson("api/context", { key: key || null });
    } catch {
      r = null;
    }
    if (!r || !r.ok || (fromBoard && this.openKey !== key)) return; // 그 사이 다른 카드를 열었으면 그쪽 답을 쓴다
    this.setContext(r);
    if (!key) this.frame.close();
  }

  // 앞단 알림(context) · 앞 대화 다시 그리기 · 고르기 결과 — 칩 · 고른 카드 표시
  setContext(d) {
    this.ctx = d && d.key ? { key: d.key, title: d.title || "", stage: d.stage || "" } : null;
    this.chip.hidden = !this.ctx;
    this.chipText.textContent = this.ctx ? `${this.ctx.key} — ${this.ctx.title}` : "";
    this.chip.title = this.ctx ? `이 대화는 「${this.ctx.key}」로 한정돼요(단계: ${this.ctx.stage}). 「해제」를 누르면 풀려요.` : "";
    this.app.classList.toggle("has-ctx", !!this.ctx);
    this.tabChat.classList.toggle("has-ctx", !!this.ctx);
    this.frame.pick(this.ctx && this.ctx.key);
  }
}
