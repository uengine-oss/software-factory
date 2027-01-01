// 저널 TV 모드 — 끼운 대시보드(tv.js)를 창 가득 넓히고, 거기서 물은 것을 AI CTO 와의 대화로 잇는다(서버 voicefront/tv.py).
// - 틀어 두는 동안에는 연결을 두지 않는다: 비용이 없고, 작업 채팅의 답이나 뒤에서 하던 대화가 방송 화면에서 읽히지 않는다.
// - 물을 때만 그 소식 하나를 아는 대화를 열고, 돌아가면 끊는다. 마이크는 이 연결에 싣지 않는다 — 말은 이 맥이 받아쓴 글로 보낸다.
// - 연결하지 못하거나 답이 오지 않으면 물음을 작업 채팅에 남긴다.
import { END_SILENCE_MS, MAX_MS, NO_SPEECH_MS, Recorder } from "./dictation.js";

const WAIT_MS = 25000; // 이만큼 아무 답도 없으면 작업 채팅으로

export class TvTalk {
  // note(글) = 대화 화면에 한 줄. connect · hangUp · connected · sendText — app.js 의 연결. rest() = TV 모드를 끝낸 뒤 하던 방식으로.
  // cover() = 뒤에서 읽던 주간 보고를 멈추고 빌린 대화를 돌려준다(빌려 둔 것이 있었으면 true)
  constructor({ headers, postJson, connect, hangUp, connected, sendText, rest, note, cover }) {
    Object.assign(this, { headers, postJson, connect, hangUp, connected, sendText, rest, note, cover });
    this.why = new Set(); // 연결 · 목소리가 끊긴 까닭 — 여럿이 보는 화면에는 띄우지 않고 TV 모드를 끝낸 뒤 대화 화면에
    this.showing = false; // TV 모드가 켜져 있음
    this.on = false; // 물은 것에 답하는 연결(여는 중 포함)
    this.key = "";
    this.turn = null;
    this.id = Math.random().toString(36).slice(2); // 이 화면 — 서버가 물음을 섞지 않고, 같은 물음을 두 번 남기지 않게
    this.n = 0;
  }

  // 끼운 화면이 부르는 것(local.js 의 tv). 주간 보고가 들어오면 cue(key) · order() · voice(on) 을 여기에 더한다
  host(frameOf, canListen) {
    const headers = this.headers;
    return {
      frame: (name, on) => this.frame(frameOf(name), on),
      ask: (item, text, tell) => this.ask(item.key, text, tell),
      askEnd: () => this.end(),
      get listen() { return canListen() ? (tell) => listen(headers, tell) : undefined; },
    };
  }

  frame(f, on) {
    if (!f) return;
    this.showing = on;
    document.documentElement.classList.toggle("tv-on", on);
    f.el.classList.toggle("tv-wide", on);
    if (on) { this.was = this.cover() || this.connected(); this.hangUp(); return; }
    this.on = false;
    this.turn = null;
    this.why.forEach((t) => this.note(t));
    this.why.clear();
    this.rest(this.was);
  }

  ask(key, text, tell) {
    const t = this.turn = { n: ++this.n, key, text, tell, seq: null, said: "", sources: [], over: false };
    this._go(t).catch(() => this._chat(t));
    return () => { t.over = true; clearTimeout(t.timer); if (this.turn === t) this.turn = null; };
  }

  async _go(t) {
    t.tell({ state: "opening" });
    this._wait(t);
    if (this.on && this.ready && this.key === t.key && this.connected()) return this.sendText(t.text);
    await this.opening; // 앞 물음의 연결이 아직 열리는 중이면 그것부터(새 물음의 표를 그 연결이 가져가지 않게)
    if (t.over) return;
    const r = await this._post(t);
    if (t.over) return;
    if (!r.ok) return this._fail(t, r.detail);
    if (r.how === "chat") return this._done(t, { state: "handed" });
    this.ready = false;
    await this.hangUp();
    this.on = true;
    this.key = t.key;
    this.opening = this.connect().finally(() => { this.opening = null; });
    await this.opening;
    if (!this.on) await this.hangUp(); // 여는 사이 돌아갔다
    else if (!this.connected()) await this._chat(t);
  }

  _post(t, more) { return this.postJson("api/tv/ask", { key: t.key, question: t.text, screen: this.id, turn: String(t.n), ...more }); }
  _wait(t) { clearTimeout(t.timer); t.timer = setTimeout(() => this._chat(t), WAIT_MS); }
  _done(t, d) {
    if (t.over) return;
    if (d.state === "handed") this.was = true; // 답이 오는 길은 TV 모드를 끝낸 뒤에 연다
    t.over = true;
    clearTimeout(t.timer);
    if (this.turn === t) this.turn = null;
    t.tell(d);
  }
  _fail(t, why) { this._done(t, { state: "failed", text: typeof why === "string" ? why : "" }); }

  async _chat(t) {
    if (t.over) return;
    if (t.said) return this._done(t, { state: "done", sources: t.sources }); // 답은 이미 왔다 — 끝났다는 알림만 놓쳤다
    clearTimeout(t.timer);
    let r = null;
    try { r = await this._post(t, { to: "chat" }); } catch {}
    if (t.over) return;
    if (r && r.ok) this._done(t, { state: "handed" }); else this._fail(t, r && r.detail);
    this.end();
  }

  // 앞단의 알림 — 물은 것에 답하는 연결이면 뒤의 대화 화면에는 그리지 않는다. 비용 알림은 그대로 지나간다
  message(d) {
    if (!this.on) return false;
    const t = this.turn;
    if (d.type === "usage") return false;
    if (d.type === "engine-end" || d.type === "engine-error" || d.type === "voice-fallback") this.why.add(d.why || d.text || "");
    if (d.type === "tv-on") this.ready = true;
    else if (d.type === "engine-end" || d.type === "engine-error") { if (t) this._chat(t); else if (d.type === "engine-end") this.end(); }
    else if (!t || !this.ready) return true;
    else if (d.type === "wait") { if (d.on) { this._wait(t); t.tell({ state: "looking" }); } }
    else if (d.type === "bot") {
      this._wait(t);
      t.said = t.seq === d.seq ? t.said + " " + d.text : d.text;
      t.seq = d.seq;
      t.sources = [...new Set([...t.sources, ...(d.sources || [])])];
      t.tell({ state: "answer", text: t.said });
    } else if (d.type === "tv-done") this._done(t, { state: "done", sources: t.sources });
    return true;
  }

  gone() { // 연결이 끊김
    const t = this.turn, was = this.on && this.ready;
    this.ready = false;
    if (was) { this.on = false; if (t) this._chat(t); }
  }

  end() {
    if (this.turn) { this.turn.over = true; clearTimeout(this.turn.timer); this.turn = null; }
    if (!this.on) return;
    this.on = this.ready = false;
    this.hangUp();
  }
}

// 말로 묻기 — 말이 끝날 때까지 녹음해 이 맥이 받아쓴다(0원). stop(true) = 거기까지 듣고 묻기, stop() = 그만두기
function listen(headers, tell) {
  let ended = false, over = false;
  const finish = async (use) => {
    if (ended) return;
    ended = true;
    over = !use;
    const wav = await rec.stop();
    if (over) return;
    if (!rec.heard || !wav) return tell({ state: "failed", text: "말소리를 듣지 못했어요. 「말로 묻기」를 다시 눌러 주세요." });
    tell({ state: "writing" });
    let text = "";
    try {
      const r = await fetch("api/dictation", { method: "POST", headers: headers(), body: wav.blob });
      if (r.ok) text = String((await r.json()).text || "").trim();
    } catch {}
    if (over) return;
    tell(text ? { state: "text", text } : { state: "failed", text: "말한 내용을 글로 옮기지 못했어요. 다시 말하거나 글로 적어 주세요." });
  };
  const rec = new Recorder(({ speaking, ms, silentMs }) => {
    if ((speaking && silentMs > END_SILENCE_MS) || (!speaking && ms > NO_SPEECH_MS) || ms > MAX_MS) finish(true);
  });
  rec.start().then(() => { if (over) rec.stop(); else tell({ state: "listening" }); },
    () => { ended = true; if (!over) tell({ state: "failed", text: "마이크를 쓸 수 없어요. 글로 적어 주세요." }); });
  return (use) => { if (use) finish(true); else { over = true; finish(false); } };
}
