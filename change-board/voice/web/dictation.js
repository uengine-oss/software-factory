// 음성 입력 모드(값싼 방식, 기본) ↔ 실시간 대화(OpenAI · 비쌈) — 서버 voicefront/dictation.py.
// (direct-to-orchestrator · 12-20) 음성 입력은 리얼타임 엔진을 쓰지 않는다 — 받아쓴 글 · 쓴 글은 해석 없이 원문 그대로 작업 채팅(오케스트레이터)으로
//   POST api/dictation/send 로 넘기고(비용 0), 오케스트레이터의 답(say · say --md · --steps)은 연결(RTVI)로 글 · 본문 · 그림 · 자막이 되어 온다.
// - 방식 단추(머리 오른쪽 · 비용 칩 옆): 「음성 입력」 · 「실시간 대화」. 고른 것은 서버가 사람마다 기억하고(POST api/mode), 이 브라우저에도
//   적어 둔다(다시 열 때 첫 그림을 빨리). 연결 중에 바꾸면 끊는다 — 음성 입력은 보낼 때 다시 붙고, 실시간 대화는 「눌러서 말하기」로 붙는다.
// - 음성 입력: 마이크 단추를 누르고 있으면 뗄 때까지(눌러서 말하기), 짧게 한 번 누르면 말이 끝날 때까지(말 끝 감지 — 조용함 0.9초) 녹음한다.
//   Electron 앱의 받아쓰기 글쇠(window 'aicto-dictate-down' · 'aicto-dictate-up')도 눌러서 말하기다.
//   녹음은 이 화면에서 16kHz PCM16 WAV 로 만들어 POST api/dictation → 이 맥의 로컬 모델이 받아쓴 글을 입력 칸에 넣고, 잠깐(기본 1.5초) 뒤
//   글 입력과 같은 길(입력 칸 → 보내기)로 작업 채팅에 넘긴다. 그 사이 입력 칸을 누르거나 고치면 보내지 않고 기다린다(Enter · 보내기).
// - 녹음을 시작하면 연결을 함께 연다(말하는 동안 엔진 세션이 준비되게). 마이크는 녹음하는 동안만 켠다.
const $ = (id) => document.getElementById(id);
const STORE = "voice-mode";
const HOLD_MS = 350; // 이보다 오래 누르면 「눌러서 말하기」, 짧으면 「한 번 누름 — 말 끝 감지」
export const END_SILENCE_MS = 900; // 말한 뒤 이만큼 조용하면 말 끝
export const NO_SPEECH_MS = 7000; // 한 번 누른 뒤 이만큼 말이 없으면 그만
export const MAX_MS = 30000; // 한 번에 30초까지
const RATE = 16000;
const HEAR_MAX = 80; // 이보다 긴 말은 화면을 움직이는 말로 보지 않는다(voicefront/briefing.py SAY_MAX)
const HEAR_MORE_MS = 1000; // 보내기 전 잠깐(sendDelay)이 지나도 답이 없으면 이만큼만 더 기다린다
const NOTE_IDLE = "리얼타임 해석 없음 — 작업 채팅으로 바로 넘겨요(비용 0)";
const NOTE_SENT = "작업 채팅에 넘겼어요 — 답이 오면 여기 보여요 · 리얼타임보다 오래 걸려요(수십 초~몇 분)";

// 녹음 조각을 모아 보내는 AudioWorklet(따로 파일을 두지 않고 Blob 으로 — Electron · 브라우저 같음)
const WORKLET = `class VfRec extends AudioWorkletProcessor {
  constructor() { super(); this.buf = new Float32Array(1024); this.n = 0; }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) for (let i = 0; i < ch.length; i++) { this.buf[this.n++] = ch[i]; if (this.n === this.buf.length) { this.port.postMessage(this.buf.slice(0)); this.n = 0; } }
    return true;
  }
}
registerProcessor("vf-rec", VfRec);`;

function rmsOf(a) {
  let s = 0;
  for (let i = 0; i < a.length; i++) s += a[i] * a[i];
  return Math.sqrt(s / Math.max(1, a.length));
}

// 표본률 바꾸기(상자 평균 — 48kHz → 16kHz 같은 줄임에서 높은 소리가 접히지 않게) + PCM16 WAV
export function toWav(chunks, rate) {
  let n = 0;
  for (const c of chunks) n += c.length;
  const src = new Float32Array(n);
  let o = 0;
  for (const c of chunks) { src.set(c, o); o += c.length; }
  const ratio = rate / RATE;
  const m = Math.max(0, Math.floor(n / ratio));
  const pcm = new Int16Array(m);
  for (let i = 0; i < m; i++) {
    const a = Math.floor(i * ratio), b = Math.max(a + 1, Math.floor((i + 1) * ratio));
    let s = 0;
    for (let j = a; j < b && j < n; j++) s += src[j];
    const v = Math.max(-1, Math.min(1, s / (b - a)));
    pcm[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  const buf = new ArrayBuffer(44 + pcm.length * 2);
  const dv = new DataView(buf);
  const w = (p, s) => { for (let i = 0; i < s.length; i++) dv.setUint8(p + i, s.charCodeAt(i)); };
  w(0, "RIFF"); dv.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true); dv.setUint32(24, RATE, true);
  dv.setUint32(28, RATE * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); w(36, "data"); dv.setUint32(40, pcm.length * 2, true);
  new Int16Array(buf, 44).set(pcm);
  return { blob: new Blob([buf], { type: "audio/wav" }), secs: pcm.length / RATE };
}

// 마이크 녹음 하나 — 조각마다 소리 크기로 말 시작 · 끝을 본다(소리 크기만 — 말의 뜻은 보지 않음)
export class Recorder {
  constructor(onFrame) {
    this.onFrame = onFrame; // ({ level, speaking, ms, silentMs }) → 조각마다
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    this.ctx = new AudioContext();
    if (this.ctx.state === "suspended") await this.ctx.resume().catch(() => {});
    this.rate = this.ctx.sampleRate;
    this.chunks = [];
    this.t0 = performance.now();
    this.floor = null; // 조용할 때 소리 크기(처음 0.2초로 시작해 천천히 따라감)
    this.voiced = 0; // 말소리 조각이 이어진 ms
    this.speechAt = null; // 말이 시작된 녹음 위치(조각 번호)
    this.lastVoice = null; // 마지막 말소리 조각 번호
    this.silentMs = 0;
    const src = this.ctx.createMediaStreamSource(this.stream);
    const take = (f32) => this.push(f32);
    if (this.ctx.audioWorklet) {
      const url = URL.createObjectURL(new Blob([WORKLET], { type: "application/javascript" }));
      try { await this.ctx.audioWorklet.addModule(url); } finally { URL.revokeObjectURL(url); }
      this.node = new AudioWorkletNode(this.ctx, "vf-rec");
      this.node.port.onmessage = (e) => take(e.data);
    } else {
      this.node = this.ctx.createScriptProcessor(2048, 1, 1); // 옛 브라우저
      this.node.onaudioprocess = (e) => take(new Float32Array(e.inputBuffer.getChannelData(0)));
    }
    this.mute = this.ctx.createGain();
    this.mute.gain.value = 0; // 들리지 않게 — 그래도 끝까지 이어야 조각이 돈다
    src.connect(this.node);
    this.node.connect(this.mute);
    this.mute.connect(this.ctx.destination);
  }

  push(f32) {
    this.chunks.push(f32);
    const ms = (f32.length / this.rate) * 1000;
    const level = rmsOf(f32);
    const at = performance.now() - this.t0;
    if (this.floor === null) this.floor = level;
    const thr = Math.max(0.012, this.floor * 3);
    const loud = level > thr;
    if (loud) {
      this.voiced += ms;
      this.silentMs = 0;
      this.lastVoice = this.chunks.length - 1;
      if (this.speechAt === null && this.voiced >= 120) this.speechAt = Math.max(0, this.chunks.length - 1 - Math.ceil(120 / ms));
    } else {
      this.voiced = 0;
      this.silentMs += ms;
      if (this.speechAt === null || at < 200) this.floor = this.floor * 0.9 + level * 0.1;
    }
    this.onFrame({ level, speaking: this.speechAt !== null, ms: at, silentMs: this.silentMs, loud });
  }

  get heard() { return this.speechAt !== null; }

  async stop() {
    try { this.node?.disconnect(); this.mute?.disconnect(); } catch {}
    this.stream?.getTracks().forEach((t) => t.stop()); // 마이크 표시등이 바로 꺼지게
    await this.ctx?.close().catch(() => {});
    if (!this.chunks?.length) return null;
    // 말 앞 0.3초 · 뒤 0.5초만 남긴다(긴 무음은 받아쓰기를 늦추고 지어낸 글을 부름)
    const per = this.chunks[0].length / this.rate;
    let a = 0, b = this.chunks.length;
    if (this.speechAt !== null) {
      a = Math.max(0, this.speechAt - Math.ceil(0.3 / per));
      b = Math.min(this.chunks.length, (this.lastVoice ?? this.chunks.length - 1) + 1 + Math.ceil(0.5 / per));
    }
    return toWav(this.chunks.slice(a, b), this.rate);
  }
}

export class Dictation {
  // onRec() · hear(글, via, was) · briefing() · brief() — 주간 보고(briefing.js): 녹음을 시작함 · 화면을 움직이는 말인지 · 보고 중인지 · 지금 장면
  /** 띄워 둔 주간 보고의 장면 — 보내는 글에 함께 실어, 연결이 없어도 「이거」가 무엇인지 남긴다. */
  spot() { return this.h.brief?.() || undefined; }
  constructor({ headers, connect, hangUp, connected, addLine, receipt, onRec, hear, briefing, brief }) {
    this.h = { headers, connect, hangUp, connected, addLine, receipt, onRec, hear, briefing, brief };
    this.lent = this.wants = false; // 실시간 대화를 잠깐 빌려 쓰는 중(lend) · 빌리려는 뜻(돌려달라고 하면 곧바로 false)
    this.lending = Promise.resolve(); // 빌리기 · 돌려주기는 차례대로
    this.heard = null; // 받아쓴 원문(받아쓴 글을 보낼 때만 — 고쳐도 원문을 함께 넘김)
    this.sending = false;
    this.mode = localStorage.getItem(STORE) || "dictation";
    this.modes = ["dictation", "realtime"];
    this.info = null;
    this.rec = null;
    this.state = "idle"; // idle · rec · busy
    this.how = null; // hold(눌러서 말하기) · tap(말 끝 감지)
    this.pending = null; // 받아쓴 글을 보내기 전 잠깐(고칠 틈)
    this.sendDelay = 1500;
    this.btn = $("dictBtn");
    this.hint = $("dictHint");
    this.input = $("typeInput");
    this.form = $("typeForm");
    this.stats = []; // 시험 · 측정용(받아쓰기 시간 · 길이)
    this.apply();
    this.bind();
    window.addEventListener("resize", () => this.layoutNote());
    document.fonts?.ready.then(() => this.layoutNote());
    window.__dictation = this; // 시험용(화면 상태 읽기)
  }

  // 음성 입력이면 리얼타임 엔진 없이 작업 채팅으로 바로(마이크를 연결에 싣지 않음 · 글 보내기는 api/dictation/send)
  textOnly() { return this.mode === "dictation"; }

  // ---- 작업 채팅으로 바로 넘기기 -----------------------------------------------------------
  // 글(받아쓴 글 · 쓴 글)을 해석 없이 원문 그대로. 성공하면 true(입력 칸을 비움 — 호출한 쪽)
  // quiet: 말풍선은 이미 있음(보고를 움직인 말을 되돌려 보낼 때)
  // at: 물은 때의 보고 장면(그사이 넘겼어도 물은 장면을 붙인다) — 없으면 지금 장면
  async sendRaw(text, via0, { quiet = false, at = this.askedAt } = {}) {
    this.askedAt = undefined;
    const brief = (at === undefined ? this.spot() : at) || undefined;
    this.onQuiet?.();
    while (this.sending) { // 보내는 중 — 사람이 또 누른 것은 버리고, 보고가 넘기는 물음은 차례를 기다린다
      if (!quiet) return false;
      await new Promise((ok) => setTimeout(ok, 50));
    }
    this.sending = true;
    const heard = this.heard;
    const via = via0 || (heard ? "voice" : "text");
    let d = {}, err = "";
    try {
      if ((await this.beforeSend?.()) === false) { this.sending = false; return false; } // 표시한 것이 없어짐 — 글은 입력란에 그대로
      const h = this.h.headers();
      h.set("Content-Type", "application/json");
      const sid = (crypto.randomUUID && crypto.randomUUID()) || `${Date.now()}-${Math.random()}`;
      const r = await fetch("api/dictation/send", { method: "POST", headers: h, body: JSON.stringify({ text, heard: heard || "", via, sid, brief }) });
      d = await r.json().catch(() => ({}));
      if (!r.ok) err = d.detail || `HTTP ${r.status}`;
    } catch {
      err = "앞단에 닿지 않아요";
    }
    this.sending = false;
    if (err) { this.h.addLine("sys", "작업 채팅에 넘기지 못했어요: " + err); return false; }
    this.heard = null;
    if (!quiet) this.h.addLine("me", text, via === "voice" ? "나" : "나 · 글");
    this.h.receipt(this.info?.codexOnly ? d.id : `접수 ${d.id}`, false, this.info?.codexOnly ? "Codex 수신함에 저장했어요" : NOTE_SENT.split(" · ")[0]);
    this.onReviewed?.(d.reviewed || []);
    this.showSites(d);
    this.setWaiting(true);
    this.ensure(); // 답이 오는 길(연결)을 연다 — 기다리지 않음(앞단이 쌓아 두었다가 붙으면 첫마디로 보여 줌)
    return true;
  }

  // 보고를 움직이는 말인지 먼저 — 보고 중이면 답을 기다리고(움직였으면 true, 보내지 않음), 아니면 하던 대로 바로 보내면서 「보고를 띄우라는 말」인지만 함께 본다
  async hearFirst(text) {
    const via = this.heard ? "voice" : "text";
    if (this.told || !this.h.hear || text.length > HEAR_MAX) { this.told = false; return false; }
    if (!this.h.briefing()) { this.h.hear(text, via, { sent: true }); return false; }
    this.hintLine("장면을 바꾸려는지 질문하려는지 확인하는 중…");
    this.askedAt = this.spot();
    const moved = await this.h.hear(text, via, { at: this.askedAt });
    this.cancelPending();
    if (moved) { this.heard = null; this.askedAt = undefined; if (this.input.value.trim() === text) this.input.value = ""; } // 그사이 쓰던 글은 두고
    return moved;
  }

  hintLine(text) {
    $("dictHintText").textContent = text;
    this.hint.hidden = false;
    this.hint.classList.remove("run", "held");
  }

  // 보낸 뒤 답을 기다리는 상태 — 안내줄이 「작업 채팅에 넘겼어요 …」로, 답(오케스트레이터 알림)이 오면 처음 안내로
  showSites(d) {
    const rows = d.siteCandidates || [];
    if (!rows.length) return;
    const labels = rows.slice(0, 6).map(r => [r.customerName, r.siteName, r.siteId].filter(Boolean).join(" · "));
    this.h.addLine("sys", rows.length === 1 ? "사이트 연결 · " + labels[0] :
      "일치하는 사이트가 여러 곳입니다. 고객명과 사이트명을 함께 알려주세요.\n" + labels.join("\n"));
  }

  setWaiting(on) {
    if (this.mode !== "dictation") return;
    const n = $("relayNote");
    n.dataset.state = on ? "sent" : "idle";
    $("relayNoteText").textContent = this.info?.codexOnly
      ? (on ? "Codex 수신함에 저장했어요 · 답이 오면 여기에 표시합니다" : "Codex에게 질문 · 이미지 붙여넣기 또는 영상 첨부")
      : (on ? NOTE_SENT : NOTE_IDLE);
    this.layoutNote();
  }

  // 입력 줄 위 안내줄의 높이를 재어 그 위에 뜨는 것(「그림 다시 열기」 · 받아쓴 글 막대)이 겹치지 않게 한다
  layoutNote() {
    const n = $("relayNote");
    const h = n.hidden ? 0 : Math.ceil(n.getBoundingClientRect().height) + 6;
    document.querySelector(".dock")?.style.setProperty("--relay-h", `${h}px`);
  }

  answered() { this.setWaiting(false); }

  // ---- 방식 ---------------------------------------------------------------------
  async refresh() {
    let d = null;
    try {
      const r = await fetch("api/mode", { headers: this.h.headers(), cache: "no-store" });
      if (r.ok) d = await r.json();
    } catch {}
    if (!d) return;
    this.info = d;
    this.modes = d.modes || ["realtime"];
    this.sendDelay = Number(d.dictation?.send_delay_ms ?? 1500);
    this.mode = this.modes.includes(d.mode) ? d.mode : this.modes[0];
    localStorage.setItem(STORE, this.mode);
    this.apply();
    if (d.codexOnly) this.setWaiting(this.waiting);
  }

  async setMode(m) {
    if (m === this.mode || !this.modes.includes(m) || this.state !== "idle") return;
    let r;
    try {
      const h = this.h.headers();
      h.set("Content-Type", "application/json");
      r = await fetch("api/mode", { method: "POST", headers: h, body: JSON.stringify({ mode: m }) });
    } catch {
      this.h.addLine("sys", "방식을 바꾸지 못했어요 — 앞단에 닿지 않아요");
      return;
    }
    if (!r.ok) {
      const e = await r.json().catch(() => ({}));
      this.h.addLine("sys", "방식을 바꾸지 못했어요: " + (e.detail || r.status));
      return;
    }
    this.info = await r.json();
    const was = this.h.connected();
    this.lent = false;
    this.mode = m;
    localStorage.setItem(STORE, m);
    this.cancelPending();
    this.heard = null;
    if (was) await this.h.hangUp(); // 세션은 방식마다 다르게 연다(음성 입력은 엔진 없이 답 길만) — 대화는 이어진다
    this.apply();
    this.setWaiting(false);
    this.h.addLine("sys", m === "dictation"
      ? "음성 입력으로 바꿨어요 — 이 맥에서 받아쓰고(0원) 리얼타임 해석 없이 작업 채팅으로 바로 넘겨요. 답은 글로 받아요"
      : "실시간 대화로 바꿨어요 — 「눌러서 말하기」로 연결해요(소리 토큰 비용이 들어요)");
  }

  // 잠깐 실시간 대화로(주간 보고를 보다가 묻는 말 — briefing.js) — 고른 방식은 그대로 두고 화면과 다음 연결 하나만 바꾼다.
  // 돌려주면 하던 음성 입력이고, 답을 기다리던 연결이 있었으면 다시 연다.
  // 여는 도중에 돌려줘도 화면은 곧바로 음성 입력이다. 열던 연결은 마무리되는 대로 끊는다 — 마이크와 유료 엔진이 켜진 채 남지 않게
  lend(on) {
    this.wants = on;
    if (!on && this.lent) { this.mode = "dictation"; this.apply(); }
    return (this.lending = this.lending.then(() => this._lend(on)));
  }
  async _lend(on) {
    if (on === this.lent) return true;
    if (on && (!this.wants || this.mode === "realtime" || !this.modes.includes("realtime") || this.state !== "idle")) return false;
    if (this._conn) await this._conn.catch(() => {}); // 열던 연결이 있으면 그 뒤에 — 여는 도중에 방식을 바꾸면 그 연결이 끝나지 않는다
    if (on) {
      const linked = this.h.connected(); // 방식을 바꾸면 서버가 앞 연결을 끊는다 — 그 전에 본다(돌려줄 때 답이 오는 길을 다시 잇게)
      if (!(await this._once(true))) return false;
      this.lent = true;
      this.linked = linked;
    }
    this.cancelPending();
    if (this.h.connected()) await this.h.hangUp();
    if (!on) { await this._once(false); this.lent = false; }
    if (on && !this.wants) return false; // 그사이 돌려달라고 함 — 다음 차례가 마무리한다
    this.mode = on ? "realtime" : "dictation";
    this.apply();
    if (!on && this.linked) this.ensure();
    return true;
  }
  async _once(on) {
    try {
      const h = this.h.headers();
      h.set("Content-Type", "application/json");
      return (await fetch("api/mode", { method: "POST", headers: h, body: JSON.stringify({ mode: on ? "realtime" : "dictation", once: on, back: !on }) })).ok;
    } catch { return false; }
  }

  apply() {
    const app = document.querySelector(".app");
    app.dataset.mode = this.mode;
    const sw = $("modeSwitch");
    sw.hidden = this.modes.length < 2;
    sw.querySelectorAll("[data-mode]").forEach((b) => {
      const on = b.dataset.mode === this.mode;
      b.setAttribute("aria-checked", String(on));
      b.tabIndex = on ? 0 : -1;
    });
    const stt = this.info?.dictation?.stt;
    const rt = this.info?.realtime;
    const dict = this.mode === "dictation";
    $("modeNote").hidden = !dict;
    $("relayNote").hidden = !dict;
    this.layoutNote();
    $("modeInfo").textContent = dict
      ? `음성 입력 — 받아쓰기 ${stt?.model || "로컬"}(이 맥 · 0원)${stt && !stt.available ? " · 쓸 수 없음" : ""} · 리얼타임 해석 없음 · 작업 채팅으로 바로(엔진 0원)`
      : `실시간 대화 — ${rt?.engine_model || ""} · 목소리 ${rt?.voice || "-"}`;
    this.btn.disabled = !this.mode || this.mode !== "dictation" || !!(stt && !stt.available);
    this.btn.title = stt && !stt.available ? (stt.why || "로컬 받아쓰기를 쓸 수 없어요")
      : "누르고 말하기 — 짧게 한 번 누르면 말이 끝날 때까지 들어요";
    this.input.placeholder = this.mode === "dictation" ? "말하거나 글로 쓰기" : "글로 말하기(시끄러운 곳)";
    this.afterDisconnect();
  }

  // 끊긴 뒤에도 음성 입력은 쓰고 보낼 수 있다(보낼 때 다시 붙음) — app.js disconnected() 가 부른다
  afterDisconnect() {
    if (this.mode !== "dictation" || !this.info || this.h.connected()) return; // 방식을 받아 온 뒤(접속 키 확인됨)에만
    this.input.disabled = false;
    $("typeSend").disabled = false;
  }

  // 연결 — 녹음을 시작할 때 · 보낼 때. 여러 번 불러도 한 번만 연다
  async ensure() {
    await this.lending; // 빌리거나 돌려주는 중이면 그 뒤에
    if (this.h.connected()) return true;
    if (!this._conn) this._conn = Promise.resolve(this.h.connect()).finally(() => { this._conn = null; });
    await this._conn;
    return this.h.connected();
  }

  // ---- 녹음 ---------------------------------------------------------------------
  bind() {
    $("modeSwitch").addEventListener("click", (e) => {
      const b = e.target.closest("[data-mode]");
      if (!b) return;
      // 휴대폰은 지금 방식 알약 하나만 보인다 — 누르면 다른 방식으로
      const other = this.modes.find((m) => m !== this.mode);
      this.setMode(b.dataset.mode === this.mode && window.matchMedia("(max-width: 640px)").matches && other ? other : b.dataset.mode);
    });
    $("modeSwitch").addEventListener("keydown", (e) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      const next = this.modes[(this.modes.indexOf(this.mode) + 1) % this.modes.length];
      this.setMode(next).then(() => $("modeSwitch").querySelector(`[data-mode="${this.mode}"]`)?.focus());
    });
    const b = this.btn;
    b.addEventListener("pointerdown", (e) => {
      if (b.disabled || e.button > 0) return;
      e.preventDefault();
      b.setPointerCapture?.(e.pointerId);
      if (this.state === "rec") { this.finish("tap-again"); return; } // 한 번 누름으로 듣는 중에 또 누르면 그만
      if (this.state !== "idle") return;
      this.downAt = performance.now();
      this.begin("hold");
    });
    const up = () => {
      if (this.state !== "rec" || this.how !== "hold" || this.downAt == null) return;
      const held = performance.now() - this.downAt;
      this.downAt = null;
      if (held < HOLD_MS) { this.how = "tap"; this.render(); return; } // 짧게 눌렀다 — 말 끝을 기다린다
      this.finish("release");
    };
    b.addEventListener("pointerup", up);
    b.addEventListener("pointercancel", up);
    b.addEventListener("keydown", (e) => { // 글쇠: Space · Enter 한 번 = 한 번 누름
      if ((e.key === " " || e.key === "Enter") && !e.repeat) {
        e.preventDefault();
        if (this.state === "rec") this.finish("tap-again");
        else if (this.state === "idle" && !b.disabled) { this.downAt = null; this.begin("tap"); }
      }
    });
    b.addEventListener("contextmenu", (e) => e.preventDefault()); // 휴대폰 길게 누름 메뉴
    // Electron 앱의 받아쓰기 글쇠(누르고 있기) — 앱이 이 창에 알려 준다(voice/desktop · change voice-front-electron-shell-spike)
    window.addEventListener("aicto-dictate-down", () => {
      if (this.mode === "dictation" && this.state === "idle" && !b.disabled) { this.downAt = performance.now() - HOLD_MS; this.begin("hold"); }
    });
    window.addEventListener("aicto-dictate-up", () => { if (this.state === "rec" && this.how === "hold") this.finish("release"); });
    // 받아쓴 글을 고치는 중 — 보내기를 멈추고 기다린다
    this.input.addEventListener("pointerdown", () => this.holdPending());
    this.input.addEventListener("keydown", (e) => { if (e.key !== "Enter") this.holdPending(); });
    this.form.addEventListener("submit", () => this.cancelPending(), true);
    $("dictHintCancel").addEventListener("click", () => {
      this.cancelPending();
      this.input.value = "";
      this.heard = null;
      this.askedAt = undefined;
    });
  }

  async begin(how) {
    this.onQuiet?.();
    this.cancelPending();
    this.h.onRec?.(); // 말하는 동안 보고의 나레이션을 멈춤
    this.spoke = this.spot(); // 말하기 시작한 때의 보고 장면 — 받아쓰고 보내는 사이 넘겨도 물은 장면을 붙인다
    this.how = how;
    this.state = "rec";
    this.level = 0;
    this.elapsed = 0;
    this.startedAt = performance.now();
    this.render();
    this.ensure(); // 말하는 동안 연결을 연다(기다리지 않음)
    const rec = new Recorder((f) => this.frame(f));
    this.rec = rec;
    try {
      await rec.start();
    } catch (e) {
      this.rec = null;
      this.state = "idle";
      this.render();
      this.h.addLine("sys", "마이크를 쓸 수 없어요: " + (e?.message || e?.name || e));
      return;
    }
    if (this.state !== "rec" || this.rec !== rec) { rec.stop(); return; } // 시작하는 사이 그만둠
    this.timer = setInterval(() => this.render(), 200);
  }

  frame(f) {
    this.level = f.level;
    this.elapsed = f.ms;
    if (this.state !== "rec") return;
    if (f.ms >= MAX_MS) return this.finish("max");
    if (this.how === "tap") {
      if (f.speaking && f.silentMs >= END_SILENCE_MS) return this.finish("silence"); // 말 끝 감지
      if (!f.speaking && f.ms >= NO_SPEECH_MS) return this.finish("no-speech");
    }
  }

  async finish(why) {
    if (this.state !== "rec") return;
    clearInterval(this.timer);
    const rec = this.rec;
    this.rec = null;
    this.state = "busy";
    this.render();
    const heard = !!rec?.heard;
    const got = rec ? await rec.stop() : null;
    if (!heard || !got || got.secs < 0.25) {
      this.state = "idle";
      this.render();
      if (why !== "cancel") this.h.addLine("sys", "말이 들리지 않았어요 — 마이크에 대고 다시 말해 주세요");
      return;
    }
    const t0 = performance.now();
    let d = null, err = "";
    try {
      const h = this.h.headers();
      h.set("Content-Type", "audio/wav");
      const r = await fetch("api/dictation", { method: "POST", headers: h, body: got.blob });
      d = await r.json().catch(() => ({}));
      if (!r.ok) err = d.detail || `HTTP ${r.status}`;
    } catch {
      err = "앞단에 닿지 않아요";
    }
    this.state = "idle";
    this.render();
    if (err) { this.h.addLine("sys", "받아쓰지 못했어요: " + err); return; }
    const text = (d.text || "").trim();
    this.stats.push({ why, how: this.how, secs: got.secs, ms: d.ms, wall_ms: Math.round(performance.now() - t0), chars: text.length });
    if (!text) { this.h.addLine("sys", "말을 알아듣지 못했어요 — 다시 말해 주세요"); return; }
    this.propose(text, d);
  }

  // 받아쓴 글 → 입력 칸에. 잠깐 뒤 보내기(그 사이 고치면 기다림)
  async propose(text, d) {
    const prev = this.input.value.trim();
    this.input.value = prev ? `${prev} ${text}` : text;
    this.heard = this.input.value; // 받아쓴 원문(고쳐서 보내도 함께 넘김)
    this.input.disabled = false;
    $("typeSend").disabled = false;
    const line = this.input.value;
    const asks = !prev && this.h.hear && line.length <= HEAR_MAX && !$("mediaList")?.childElementCount;
    this.askedAt = this.spoke;
    this.told = asks; // 이미 물어봤다 — 보낼 때 다시 묻지 않음
    let asked = null;
    if (asks && this.h.briefing()) { // 보고 중 — 넘기는 말이면 기다리지 않고 바로 움직인다
      this.hintLine("장면을 바꾸려는지 질문하려는지 확인하는 중…");
      if (await this.h.hear(line, "voice", { at: this.askedAt })) { this.taken(line); return; }
      if (this.input.value !== line || this.state !== "idle") return; // 그 사이 고치거나 다시 말함
    } else if (asks) asked = this.h.hear(line, "voice", (this.was = {})).then((ok) => { if (ok) this.taken(line); return ok; });
    if ($("mediaList")?.childElementCount) { this.cancelPending(); return; }
    const secs = d?.ms != null ? (d.ms / 1000).toFixed(1) : "";
    $("dictHintText").textContent = `받아썼어요${secs ? ` · ${secs}초` : ""} · 이 맥(0원) — 곧 작업 채팅으로 보내요. 고치려면 글을 누르세요`;
    this.hint.hidden = false;
    this.hint.classList.remove("held");
    this.hint.style.setProperty("--delay", `${this.sendDelay}ms`);
    this.hint.classList.remove("run");
    void this.hint.offsetWidth; // 막대 움직임을 처음부터
    this.hint.classList.add("run");
    clearTimeout(this.pending);
    const timer = setTimeout(async () => {
      // 「보고를 띄우라는 말」인지 아직 답이 없으면 조금만 더(그 뒤에는 하던 대로 보낸다)
      if (asked) await Promise.race([asked, new Promise((ok) => setTimeout(ok, HEAR_MORE_MS))]);
      if (this.pending !== timer) return; // 그 사이 고치기 시작했거나 보고가 열려 거둠
      this.pending = null;
      this.hint.hidden = true;
      if (this.was) this.was.sent = true;
      if (this.input.value.trim()) this.form.requestSubmit(); // 글 입력과 같은 길
    }, Math.max(0, this.sendDelay));
    this.pending = timer;
  }

  // 화면을 움직인 말 — 보내지 않고 입력 칸을 비운다
  taken(line) {
    if (this.input.value !== line) return;
    this.cancelPending();
    this.input.value = "";
    this.heard = null;
    this.askedAt = undefined;
    this.told = false;
  }

  holdPending() {
    if (!this.pending) return;
    clearTimeout(this.pending);
    this.pending = null;
    this.hint.classList.remove("run");
    this.hint.classList.add("held");
    $("dictHintText").textContent = "고친 뒤 Enter 나 보내기를 누르세요";
  }

  cancelPending() {
    clearTimeout(this.pending);
    this.pending = null;
    this.hint.hidden = true;
    this.hint.classList.remove("run", "held");
  }

  render() {
    const b = this.btn;
    b.dataset.state = this.state;
    b.setAttribute("aria-pressed", String(this.state === "rec"));
    const label = { idle: "말하기", rec: this.how === "tap" ? "듣는 중 — 말을 마치면 보내요" : "듣는 중 — 떼면 보내요", busy: "받아쓰는 중…" }[this.state];
    const secs = this.state === "rec" ? Math.floor((performance.now() - (this.startedAt || performance.now())) / 1000) : 0;
    $("dictLabel").textContent = this.state === "rec" ? `듣는 중 ${secs}초` : label;
    b.setAttribute("aria-label", label);
    b.style.setProperty("--lvl", String(Math.min(1, (this.level || 0) * 12)));
  }
}
