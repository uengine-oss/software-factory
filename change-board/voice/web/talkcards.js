// 대화 카드 둘과 출처(voice-front-grounded-and-verbatim)
// - 되읽기 카드: 되읽는 글은 소리로 나오지 않는다 → 이 카드가 유일한 되읽기다. 확인을 기다리는 동안 입력 줄 위에도 띠를 띄워(무대를 크게 보는 중 ·
//   휴대폰의 보드 탭에서도) 눈에 띄게 하고, 맡기면 접수 번호로 · 고쳐 다시 되읽으면 앞 카드를 접고 · 10분이 지나거나 끊기면 「확인받지 못함」으로 바꾼다.
//   AI CTO 가 덧붙인 것(added)은 사람의 말과 나눠 보인다.
// - 논의 기록 카드: 묻지 않고 넘긴 기록의 내용을 보이고 지울 수 있다(두 번 눌러 지움).
// - 출처: 답 아래 작은 글. 앞단이 도구 결과에서 모은 것만 온다.
import { renderMarkdown } from "./render.js";

const el = (tag, cls, text) => {
  const x = document.createElement(tag);
  if (cls) x.className = cls;
  if (text !== undefined && text !== null) x.textContent = text;
  return x;
};

export function sourcesLine(li, list) {
  if (!li || !list || !list.length) return;
  let p = li.querySelector(".sources");
  if (!p) {
    p = el("div", "sources");
    li.appendChild(p);
  }
  const have = new Set([...p.children].map((x) => x.textContent));
  for (const s of list) if (!have.has(s)) p.appendChild(el("span", "src", s));
}

export class ReadbackCards {
  constructor({ addLine, bar, name }) {
    Object.assign(this, { addLine, bar, name });
    this.wait = null; // {id, li}
    this.bar.addEventListener("click", () => {
      document.querySelector('.bp-tab[data-tab="chat"]')?.click(); // 휴대폰에서 보드 탭을 보던 중이면 대화로
      this.wait?.li.scrollIntoView({ block: "center", behavior: "smooth" });
    });
    window.__readback = this; // 시험용
  }

  show(d) {
    this._end("replaced", "고쳐서 다시 되읽었어요");
    const li = this.addLine("bot readback waiting", "", `${this.name} · 되읽기`);
    li.querySelector(".text").remove();
    li.dataset.rb = d.id || "";
    li.append(el("p", "rb-state", "확인을 기다려요"), el("p", "rb-text", d.text || ""));
    if (d.screen) li.append(this._row("화면", d.screen));
    if (d.pictures && d.pictures.length) li.append(this._row("함께 넘기는 그림", d.pictures.map((p) => p.name).join(" · "), "rb-pics"));
    if (d.added) li.append(this._row("AI CTO 가 덧붙임 · 하신 말씀 아님", d.added, "rb-added"));
    if (d.said && d.said.length) {
      const box = el("details", "rb-said");
      box.append(el("summary", "", `함께 넘기는 원래 말씀 ${d.said.length}마디`));
      const ul = el("ul");
      for (const s of d.said) {
        const x = el("li");
        x.append(el("time", "", (s.at || "").slice(0, 5)), document.createTextNode(s.text || ""));
        ul.append(x);
      }
      box.append(ul);
      li.append(box);
    }
    li.append(el("p", "rb-foot", "맞으면 「응」, 다르면 고칠 것을 말씀해 주세요"));
    this.wait = { id: d.id, li };
    this.bar.querySelector(".rb-bar-text").textContent = d.text || "";
    this.bar.hidden = false;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this._end("expired", "확인받지 못했어요 — 맡기지 않았어요"), (d.ttl || 600) * 1000);
    li.scrollIntoView({ block: "end", behavior: "smooth" });
    return li;
  }

  _row(head, text, cls = "") {
    const p = el("p", `rb-row ${cls}`.trim());
    p.append(el("span", "rb-h", head), document.createTextNode(text));
    return p;
  }

  // 접수됨 — 그 되읽기 카드를 「맡김」으로
  done(d) {
    if (this.wait && (!d.rb || d.rb === this.wait.id)) this._end("done", `맡겼어요 · 접수 ${d.id}`);
  }

  // 사람이 그만두라고 함
  cancelled(d) {
    if (this.wait && (d.ids || []).includes(this.wait.id)) this._end("expired", "그만뒀어요 — 맡기지 않았어요");
  }

  // 연결이 끊김 · 대화를 지움 — 표가 앞단과 함께 사라지므로 더 확인할 수 없다
  drop() {
    this._end("expired", "확인받지 못했어요 — 맡기지 않았어요");
  }

  _end(state, text) {
    clearTimeout(this.timer);
    this.bar.hidden = true;
    if (!this.wait) return;
    const { li } = this.wait;
    this.wait = null;
    li.classList.remove("waiting");
    li.classList.add(state);
    li.querySelector(".rb-state").textContent = text;
    li.querySelector(".rb-foot")?.remove();
  }
}

export class DiscussionCards {
  constructor({ addLine, postJson, name }) {
    Object.assign(this, { addLine, postJson, name });
    this.byId = new Map();
  }

  show(d, { replay = false } = {}) {
    const li = this.addLine("bot discussion" + (replay ? " replay" : ""), "", `${this.name} · 논의 기록`);
    li.querySelector(".text").remove();
    li.dataset.id = d.id || "";
    const head = el("p", "dc-head", "논의를 기록으로 넘겼어요");
    head.append(el("span", "dc-id", d.id || ""));
    li.append(head, el("p", "dc-title", `${d.title || ""} — ${d.change || ""}`));
    if (d.md) {
      const box = el("details", "dc-body");
      box.open = !replay;
      box.append(el("summary", "", "넘긴 내용"));
      const body = el("div", "md-body");
      box.append(body);
      li.append(box);
      li.rendered = renderMarkdown(body, d.md);
    }
    const foot = el("div", "dc-foot");
    const note = el("span", "dc-note", "이 change 의 기록에 들어가요");
    const b = el("button", "dc-del", "지우기");
    b.type = "button";
    b.addEventListener("click", () => this._remove(d.id, b, note));
    foot.append(note, b);
    li.append(foot);
    this.byId.set(d.id, li);
    if (d.removed) this.removed(d);
    return li;
  }

  async _remove(id, b, note) {
    if (!b.classList.contains("armed")) {
      b.classList.add("armed");
      b.textContent = "한 번 더 누르면 지워요";
      setTimeout(() => { b.classList.remove("armed"); b.textContent = "지우기"; }, 3000);
      return;
    }
    b.disabled = true;
    const r = await this.postJson("api/discussion/remove", { id }).catch(() => null);
    b.disabled = false;
    if (r && r.ok) this.removed({ id });
    else note.textContent = (r && r.summary) || "지우지 못했어요. 다시 눌러 주세요.";
  }

  removed(d) {
    const li = this.byId.get(d.id);
    if (!li) return;
    li.classList.add("gone");
    li.querySelector(".dc-head").firstChild.textContent = "넘긴 기록을 지웠어요";
    li.querySelector(".dc-body")?.remove();
    li.querySelector(".dc-foot")?.remove();
  }
}
