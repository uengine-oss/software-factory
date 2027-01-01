// 주간 보고 — 미리 써 둔 큐카드(글 · 기존 영상의 자리 · 설계 그림)를 무대에서 그 자리에서 발표하듯 넘겨 본다(weekly-briefing-by-persona · 서버 voicefront/briefing.py).
// - 무대(stage.js) · 보드(boardview.js)를 그대로 물려받는다: 장면은 무대의 그림 한 종류(원문 `brief:…`)이고, 장면의 대목(문장)은 설명 계획의 단계다 —
//   단계 점 · 자막 · 강조 · 전체 화면 · 「다시 열기」가 그대로 된다. 「어떻게 만들었나」는 설계 그림(Mermaid)을 무대에 그대로 띄우고 요소를 짚는다.
// - 읽는 이는 셋 가운데 하나(_reader): 실시간 대화가 켜져 있으면 그 목소리(api/briefing/read — 문장이 들릴 때마다 brief-step 이 옴),
//   아니면 이 맥의 가상 직원 목소리(api/briefing/voice — 문장마다 WAV), 둘 다 없으면 자막만 읽는 빠르기로. 가상 직원 얼굴이 켜져 있으면 목소리를 얼굴로 낸다.
// - 영상은 새로 만든 것이 아니라 그 일의 기존 유튜브 영상이다 — 문장에 맞는 대목만 소리 없이 되풀이한다.
// - 보다가 물으면(말 · 글 · 「질문하기」) 발표를 멈추고 실시간 대화로 답한다. 음성 입력 방식이면 그 물음 동안만 실시간 대화를 빌려 쓰고,
//   「이어 듣기」(말로 해도 됨)를 누르면 돌려준 뒤 끊긴 문장부터 다시 읽는다.
// - 넘기기 · 파고들기는 모두 여기서 곧바로 한다(단추 · 글쇠 · 말). 말은 서버가 어느 단추인지만 알려 준다 — 보고와 상관없는 말이면 하던 대로 작업 채팅으로.
import { BoardStage, boardSrc, el } from "./boardview.js";
import { videoSrc } from "./media.js";
import { YTBridge } from "./review.js";

const PREFIX = "brief:";
export const isBriefSrc = (s) => typeof s === "string" && s.startsWith(PREFIX);
const GAP = 260; // 대목 사이 쉼(ms)
const SEEN_MS = 20000;
const LINGER_MS = 5 * 60000; // 멈춰 둔 채 손대지 않은 지 이만큼 지나면 「보는 중」이라고 알리지 않는다
const LEVEL_KO = { sum: "요약", detail: "자세히", how: "어떻게 만들었나" };
const SAY_WAIT = 9000;
const SOUND_WAIT = 6000; // 문장의 소리를 이만큼까지 기다린다(더 늦으면 자막으로 넘어감)
const CLOSED = "답을 듣기 전에 실시간 대화를 닫았어요"; // 이어 듣거나 넘기거나 닫아서, 또는 오래 말이 없어서
const VEILED = "고객 비공개 물음의 답을 보는 동안에는 실시간 대화를 닫아 둬요";
const NOLINK = "실시간 대화에 연결하지 못했어요";
const HANDED = "handed"; // ask 의 답 — 답을 듣지 못해 이미 작업 채팅으로 넘겼다(부른 쪽이 또 보내지 않는다)
const TALK_IDLE = 120000; // 빌린 실시간 대화를 이만큼 아무도 쓰지 않으면 닫는다(소리 비용)
const CUE_MAX = 1400;
const pct = (x) => `${Math.round(x * 100)}%`;
const md = (iso) => { const d = new Date(iso); return isNaN(d) ? "" : `${d.getMonth() + 1}월 ${d.getDate()}일`; };
const mdhm = (iso) => { const d = new Date(iso); return isNaN(d) ? "" : `${md(iso)} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; };
const mins = (s) => `약 ${Math.max(1, Math.round((s || 0) / 60))}분`;
const driveUrl = (id) => `https://drive.google.com/file/d/${encodeURIComponent(id)}/view`;

// ---- 장면의 짚기 — 설명 계획의 focus(point:0 …)를 장면 안 요소에 -----------------------------------------
class SceneSpot {
  constructor(root) { this.root = root; this.on = []; }
  apply(ids) {
    this.clear();
    const missing = [];
    for (const id of ids || []) {
      const n = this.root.querySelector(`[data-el="${CSS.escape(String(id))}"]`);
      if (n) { n.classList.add("on"); this.on.push(n); } else missing.push(id);
    }
    this.on[0]?.scrollIntoView({ block: "nearest", behavior: "smooth" }); // 좁은 화면에서 접힌 아래쪽 항목도 보이게
    return { found: this.on.length, missing };
  }
  clear() { this.on.forEach((n) => n.classList.remove("on")); this.on = []; }
  box() { return null; }
  nodeAt() { return null; }
}

// ---- 무대 --------------------------------------------------------------------------------------------
export class BriefStage extends BoardStage {
  constructor(opts = {}) {
    super(opts);
    this.brief = null; // Briefing — app.js 가 붙인다
    this.sceneEl = el("div", { class: "brief-scene", hidden: true, tabindex: "-1" });
    this.view.appendChild(this.sceneEl);
    // 장면 안은 글과 단추다 — 무대의 끌기 · 바퀴 확대 · 두 번 누르기가 잡지 않게
    for (const t of ["pointerdown", "wheel", "dblclick"]) this.sceneEl.addEventListener(t, (e) => e.stopPropagation());
    this.reopenLabel = this.reopenBtn.textContent;
  }

  get briefMode() { return !!(this.diagram && isBriefSrc(this.diagram.src)); }
  _scened() { return !!(this.svg && this.svg === this.sceneEl); }

  // 다른 그림 · 보드가 무대에 오면(답하는 엔진이 띄운 그림도) 보고는 잠시 비켜 선다
  async offer(src, title, opts = {}) {
    const s = (src || "").trim();
    if (this.brief?.active && !opts.passive && s && !this.brief.owns(s)) this.brief.suspend();
    return super.offer(src, title, opts);
  }

  async draw() {
    const on = this.briefMode;
    this.root.classList.toggle("brief-mode", on);
    this.sceneEl.hidden = !on;
    if (!on) return super.draw();
    this.root.classList.remove("board-mode");
    this.frame.el.hidden = true;
    this.canvas.hidden = true;
    this.titleEl.textContent = "주간 보고"; // 장면의 제목은 장면 안에 크게 있다
    this.brief.draw(this.sceneEl);
    this.svg = this.sceneEl;
    this.spot = new SceneSpot(this.sceneEl);
    this.drawn++;
    this.onDrawn();
  }

  async redraw() { if (!this.briefMode) await super.redraw(); }

  // 장면은 제 크기로 흐른다 — 카메라가 없다
  size() {
    if (!this._scened()) return super.size();
    const vw = this.view.clientWidth || 1, vh = this.view.clientHeight || 1;
    return { w: vw, h: vh, vw, vh };
  }
  fitScale() { return this._scened() ? (this.fitK = 1) : super.fitScale(); }
  fit(animate = true) { if (this._scened()) this.cam = { x: 0, y: 0, k: 1 }; else super.fit(animate); }
  focusCamera(animate = true) { if (!this._scened()) super.focusCamera(animate); }
  zoomBy(f) { if (!this._scened()) super.zoomBy(f); }

  setPlan(plan) {
    super.setPlan(plan);
    if (plan.brief) this.caption.textContent = "";
  }

  // 단계 점 — 보고 중이면 그 대목부터 들려준다
  onDot(i) {
    if (this.plan?.brief) this.brief.from(i);
    else super.onDot(i);
  }

  // 보고의 단계는 연결과 상관없이 화면이 넘긴다 — 연결이 끊겨도 끝내지 않는다
  endPlan(planId, reason) { if (!this.plan?.brief) super.endPlan(planId, reason); }

  close(byUser = true) {
    const mine = this.brief?.active && !this.brief.suspended;
    super.close(mine ? false : byUser);
    if (mine) this.brief.closed();
  }

  async reopen() {
    await super.reopen();
    if (this.brief?.active && !this.brief.suspended && this.isOpen) this.brief.reopened();
  }

  reset() {
    this.brief?.end(true);
    super.reset();
  }
}

// ---- 가상 직원 목소리 — 문장마다 WAV 하나. 얼굴이 켜져 있으면 얼굴의 소리 길로(입이 그 소리로 움직임) -----------------------------
export class Voice {
  constructor(load, face) {
    this.load = load; // (문장 주소, 그만두는 신호) → Promise<ArrayBuffer>
    this.face = face; // () → Persona(persona.js) — 얼굴 · 목소리 고르기
    this.cache = new Map(); // 주소 → Promise<AudioBuffer | null>
    this.ready = new Set(); // 받아 둔 주소
    this.src = null;
    this.n = 0;
  }

  ctx() {
    if (!this._ctx) {
      this._ctx = new AudioContext();
      this.gain = this._ctx.createGain();
      this.gain.connect(this._ctx.destination);
      this.guest = null;
    }
    return this._ctx;
  }

  // 읽는 동안 얼굴을 빌린다(persona.js host) — 얼굴이 켜져 있으면 소리는 얼굴 쪽에서만 난다. 켜고 끄는 대로 on 이 불려 길을 바꾼다
  _borrow() {
    if (this.guest) return;
    const d = this._ctx.createMediaStreamDestination();
    this.guest = { stream: d.stream, on: (yes) => {
      if (!this._ctx || this.toFace === yes) return;
      this.toFace = yes;
      this.gain.disconnect();
      this.gain.connect(yes ? d : this._ctx.destination);
      if (yes && this.src) this.face()?.face?.speech(true, true); // 읽는 도중에 얼굴을 켬
    } };
    this.face()?.host(this.guest);
  }

  // 얼굴을 대화의 소리로 돌려준다 — 묻고 답할 때(실시간 대화의 목소리) · 다른 것을 볼 때 · 보고가 끝날 때
  giveBack() {
    this.stop();
    this.n++;
    this.quit?.abort(); // 미리 받던 것도 그친다 — 목소리 서버를 답하는 목소리에 비켜 준다
    this.quit = null;
    if (!this.guest) return;
    this.guest = null;
    this.face()?.host(null);
  }
  get out() { return this.toFace ? this.face()?.face : null; }

  async wake() {
    const c = this.ctx();
    if (c.state !== "running") await Promise.race([c.resume().catch(() => {}), new Promise((ok) => setTimeout(ok, 400))]);
    return c.state === "running";
  }

  get(url) {
    if (!this.cache.has(url)) {
      this.quit ??= new AbortController();
      this.cache.set(url, this.load(url, this.quit.signal).then((b) => this.ctx().decodeAudioData(b)).then((b) => { this.ready.add(url); return b; }).catch(() => { this.cache.delete(url); return null; }));
      if (this.cache.size > 80) { const old = this.cache.keys().next().value; this.cache.delete(old); this.ready.delete(old); }
    }
    return this.cache.get(url);
  }

  // 곧 읽을 문장을 하나씩 미리(목소리 서버는 한 번에 한 문장)
  async ahead(urls) {
    const n = ++this.n;
    for (const u of urls) {
      if (n !== this.n) return;
      await this.get(u);
    }
  }

  play(buf, at, done) {
    this.stop();
    const s = this.ctx().createBufferSource();
    this._borrow();
    s.buffer = buf;
    s.connect(this.gain);
    s.onended = () => { if (this.src === s) { this.src = null; this.out?.speech(false); done(); } };
    this.src = s;
    this.out?.speech(true);
    s.start(0, Math.max(0, at));
  }

  stop() {
    const s = this.src;
    this.src = null;
    if (s) { try { s.stop(); } catch {} this.out?.cut(); }
  }

  // 보고가 끝나면 얼굴을 대화의 소리로 돌려준다
  release() {
    this.giveBack();
    this._ctx?.close().catch(() => {});
    this._ctx = null;
    this.toFace = undefined;
    this.cache.clear();
    this.ready.clear();
  }
}

// ---- 기존 영상의 한 대목 — 소리 없이 from ~ to 를 되풀이(유튜브 재생기와 주고받는 말은 review.js 의 것). 재생되기 전에는 대표 그림 -----------
export class Clip {
  constructor() { this.want = false; }

  show(box, sh) {
    this.box = box;
    this.span = sh.to > sh.from ? sh : null; // 자리를 모르면(큐카드가 없는 일) 대표 그림만
    if (this.id === sh.video && this.f?.isConnected && this.span) return this.seek();
    this.id = sh.video;
    const pic = el("img", { alt: sh.alt || "", src: `https://i.ytimg.com/vi/${encodeURIComponent(sh.video)}/hqdefault.jpg`, referrerpolicy: "no-referrer" });
    pic.addEventListener("error", () => pic.classList.add("none"));
    this.f = null;
    box.classList.remove("live");
    const src = this.span && videoSrc(sh.video);
    if (src) {
      // hl · cc_lang_pref=en: 소리 없이 틀면 유튜브가 한국어 자막을 저절로 켜 발표 자막과 겹친다. 영어로 찾게 하면 켜지 않는다(재생기의 자막 끄기 명령은 되감을 때 되살아남 · 2026-12-30 실제 영상으로 견줌)
      this.f = el("iframe", { title: sh.alt || "데모 영상", allow: "autoplay; encrypted-media", tabindex: "-1", src: `${src}&mute=1&controls=0&disablekb=1&fs=0&iv_load_policy=3&cc_load_policy=0&hl=en&cc_lang_pref=en&start=${Math.floor(sh.from)}` });
      if (!this.yt) { this.yt = new YTBridge(this.f); this.yt.onchange = () => this._tick(); }
      else { this.yt.f = this.f; this.f.addEventListener("load", () => this.yt.hello()); }
    }
    this.pic = el("div", { class: "bs-pic" }, [pic, this.f]);
    box.replaceChildren(this.pic, el("figcaption"));
  }

  _tick() {
    if (!this.span || !this.f?.isConnected) return;
    const st = this.yt.state;
    if (st === 1) {
      this.box.classList.add("live");
      if (!this.want) return this.yt.cmd("pauseVideo");
    }
    if (st === 0 || (st === 1 && (this.yt.time() >= this.span.to || this.yt.time() < this.span.from - 2))) this.seek();
  }

  seek() {
    if (performance.now() - (this.sought || 0) < 700 && this.at === this.span.from) return; // 자리를 옮기는 중
    this.sought = performance.now();
    this.at = this.span.from;
    this.yt.cmd("seekTo", [this.span.from, true]);
    if (this.want) this.yt.cmd("playVideo");
  }

  run(on) {
    this.want = on;
    if (this.yt && this.f?.isConnected && this.span) this.yt.cmd(on ? "playVideo" : "pauseVideo");
  }
}

// ---- 보고 --------------------------------------------------------------------------------------------
export class Briefing {
  // deps: headers() · postJson · video(VideoDialog) · addLine · sendRaw(글, via) · openLink(d) · onChange() · setTab(t)
  //       persona() 얼굴(Persona) · live() 실시간 대화가 켜져 있나 · canTalk() 켤 수 있나 · talk(on) 잠깐 빌려 켜고 끄기 → 됐는지 · say(글) 실시간 대화에 묻기
  constructor({ stage, deps }) {
    this.stage = stage;
    this.d = deps;
    stage.brief = this;
    this.deck = null;
    this.active = this.suspended = false;
    this.i = 0;
    this.level = "sum";
    this.beat = 0;
    this.tok = 0;
    this.playing = false;
    this.done = false; // 이 장면의 끝까지 들려줌 — 「다음」을 기다린다
    this.talking = ""; // "" · opening(실시간 대화를 여는 중) · on(묻고 답하는 중)
    this.touched = 0; // 마지막으로 넘기거나 누르거나 말한 때
    this.lent = false; // 음성 입력 방식인데 물음 동안만 실시간 대화를 빌림
    this.asked = []; // 아직 답을 듣지 못한 물음 [{text, via, at: 물은 장면, live: 마이크로 엔진이 바로 들은 말}]
    this.veils = new Set(); // 고객 비공개 물음의 답으로 온 그림의 원문 — 떠 있는 동안 한 말은 실시간 대화로 보내지 않는다
    this.plans = new Set(); // 실시간 대화가 읽는(읽은) 계획 — 그 말은 대화창에 다시 적지 않는다
    this.early = [];
    this.wire = Promise.resolve(); // 읽기 · 그치기 부탁은 차례대로
    this.voice = new Voice((u, signal) => this._sound(u, signal), () => this.d.persona?.());
    this.clip = new Clip();
    this.log = []; // 시험용 [{at, what}]
    this._bar();
    this._entries();
    this._keys();
    deps.video.closed = [...(deps.video.closed || []), () => this._videoClosed()];
    document.addEventListener("visibilitychange", () => { if (!document.hidden && this.active) { this.touched = Date.now(); this.report(false, true); } });
    window.__brief = this;
  }

  get scene() { return this.deck?.scenes[this.i] || null; }
  get lv() { return this.scene?.levels[this.level] || null; }
  _note(what) { this.log.push({ at: Math.round(performance.now()), what }); if (this.log.length > 300) this.log.shift(); }

  // ---- 자료 --------------------------------------------------------------------------------
  async _sound(path, signal) {
    const r = await fetch("api/briefing/voice/" + path, { headers: this.d.headers(), signal });
    if (!r.ok) throw new Error(String(r.status));
    return r.arrayBuffer();
  }

  async load({ minutes, edition } = {}) {
    const q = new URLSearchParams();
    if (minutes) q.set("minutes", minutes);
    if (edition) q.set("edition", edition);
    const r = await fetch("api/briefing" + (q.size ? "?" + q : ""), { headers: this.d.headers(), cache: "no-store" });
    const d = await r.json().catch(() => ({}));
    if (!r.ok || !d.ok) throw new Error(d.summary || d.detail || "보고 자료를 받지 못했어요");
    return d;
  }

  // ---- 시작 · 끝 ----------------------------------------------------------------------------
  async start({ minutes, edition, resume = true, scene } = {}) {
    if (this.starting) return this.starting;
    this.voice.wake(); // 사람이 누른 바로 그때 소리를 깨워 둔다
    this.starting = (async () => {
      let d;
      try {
        d = await this.load({ minutes, edition });
      } catch (e) {
        this.d.addLine("sys", `보고를 열지 못했어요: ${e.message}. 다시 열어 주세요.`);
        return false;
      }
      this.deck = d;
      this.active = true;
      this.suspended = false;
      this.stage.root.classList.add("brief-on");
      this.stage.reopenBtn.textContent = "보고 이어 보기";
      this.stage.app.classList.add("has-brief");
      this.setTab("brief");
      const back = resume && d.resume ? d.scenes.findIndex((s) => s.id === d.resume.scene) : -1;
      const last = back === d.scenes.length - 1;
      this.resumeAt = back > 0 && !last ? { i: back, level: d.resume.level, beat: d.resume.beat } : null;
      const want = scene ? d.scenes.findIndex((s) => s.id === scene) : -1;
      this._note("start");
      this._beat20();
      await this.enter(want >= 0 ? want : 0);
      return true;
    })().finally(() => { this.starting = null; });
    return this.starting;
  }

  end(quiet = false) {
    if (!this.active) return;
    this.stopSound();
    this.active = this.suspended = false;
    clearInterval(this.seenTimer);
    this.report(true);
    this.voice.release();
    this._endTalk();
    this.stage.root.classList.remove("brief-on", "brief-away", "brief-mode");
    this.stage.app.classList.remove("has-brief");
    this.stage.reopenBtn.textContent = this.stage.reopenLabel;
    this.setTab("chat");
    this._note("end");
    if (quiet) return;
    this.stage._dropPlan();
    this.stage.close(false);
    this.stage.diagram = this.stage.svg = this.stage.spot = null; // 끝낸 보고는 「다시 열기」로 남기지 않는다
    this.stage.reopenBtn.hidden = true;
    this.stage.sceneEl.replaceChildren();
    this.d.onChange?.();
  }

  // 다른 그림 · 보드가 무대에 떴다 — 멈추고 돌아올 단추만 남긴다
  suspend() {
    if (this.suspended) return;
    this.pause();
    this.voice.giveBack();
    this.suspended = true;
    this.stage.root.classList.add("brief-away");
    this._look();
    this._note("away");
  }
  async back() {
    if (!this.active) return;
    this.suspended = false;
    this.stage.root.classList.remove("brief-away");
    await this._endTalk();
    return this.enter(this.i, this.level, this.beat);
  }
  closed() { this.pause(); this._look(); this.setTab("chat"); }
  reopened() { this.setTab("brief"); this._look(); }

  // ---- 장면 --------------------------------------------------------------------------------
  srcOf(s, level) {
    const lv = s.levels[level];
    return level === "how" && lv?.diagram ? lv.diagram.src.trim() : PREFIX + JSON.stringify({ deck: this.deck.id, level, scene: s.id });
  }
  owns(src) { return src === this.src; }

  async enter(i, level = "sum", beat = 0, { play = true } = {}) {
    const s = this.deck.scenes[i];
    if (!s) return;
    if (!s.levels[level]) level = "sum";
    this.stopSound();
    const tok = ++this.tok;
    Object.assign(this, { i, level, beat, done: false, suspended: false });
    this.stage.root.classList.remove("brief-away");
    this.stage.root.dataset.level = level;
    this._note(`scene ${s.id} ${level}`);
    this.src = this.srcOf(s, level);
    const lv = s.levels[level];
    const title = s.kind === "work" ? `${s.title}${level === "sum" ? "" : " · " + LEVEL_KO[level]}` : s.title;
    if (this.stage.diagram?.src === this.src) this.stage.svg = null; // 같은 장면을 다시 — 처음부터 새로 그린다
    if (this.talking) await this._endTalk(); // 어느 길로 넘기든(목록 · 차례 · 이어 보기 · 시간 · 지난 보고) 빌린 실시간 대화는 먼저 돌려준다
    if (tok !== this.tok) return;
    this.stage.setPlan({ id: this.planId = `brief-${tok}`, brief: true, src: this.src, title, diagram_title: title, steps: lv.beats.map((b) => ({ say: b.cap, focus: b.focus })) });
    await this.stage.drawing;
    if (tok !== this.tok) return;
    this._look();
    this.report();
    this.d.onChange?.();
    this.held = null;
    if (play) this.playFrom(beat, 0, true);
    else if (lv.beats.length) this._show(Math.min(beat, lv.beats.length - 1));
  }

  // 사람이 문장을 골랐다(단계 점)
  async from(k) {
    if (this.talking) await this._endTalk();
    this.report();
    return this.playFrom(k);
  }

  _show(k) {
    this.beat = k;
    const b = this.lv?.beats[k];
    if (!b) return;
    this.stage.focus(this.stage.plan.id, k);
    if (b.show != null) this._visual(b.show);
  }

  // 누가 읽나 — 비공개 장면은 실시간 대화(밖의 엔진)에 읽히지 않는다
  _reader() {
    if (this.d.live() && !this.scene.private && !this.noLive) return "live";
    return this.deck.voice ? "voice" : "caption";
  }

  async playFrom(k, at = 0, fresh = false) {
    const lv = this.lv;
    if (!fresh && this.stage.plan?.id !== this.planId) return this.enter(this.i, this.level, k); // 답하는 동안 그림의 계획이 바뀜 — 장면을 다시 건다
    if (!lv.beats.length) { this.playing = false; this.done = true; this._look(); return; }
    k = Math.max(0, Math.min(k, lv.beats.length - 1));
    this.stopSound(true);
    this.yielded = false;
    const run = (this.run = (this.run || 0) + 1);
    Object.assign(this, { playing: true, done: false, held: null, reader: this._reader() });
    this._note(`read ${this.reader} ${k}`);
    if (this.reader === "live") { this.voice.giveBack(); return this._live(k, run); }
    if (this.reader === "voice") this._ahead(k);
    return this._beat(k, at, run);
  }

  // 한 문장 — 자막 · 강조 · 볼거리를 먼저 띄우고, 소리가 오면 튼다. 소리가 늦거나 없으면 읽는 빠르기로 넘어간다
  async _beat(k, at, run) {
    const lv = this.lv, b = lv.beats[k], mine = () => run === this.run && this.playing;
    const next = () => {
      if (!mine()) return;
      if (k + 1 < lv.beats.length) this.gap = setTimeout(() => mine() && this._beat(k + 1, 0, run), GAP);
      else this._finish();
    };
    this._show(k);
    this._media(true);
    this.at = { k, from: at, t0: performance.now(), sound: false };
    this._look();
    const secs = Math.max(0.3, b.secs - at) * 1000;
    // 이 장면에서 한 번 늦었으면 남은 문장의 소리가 다 온 뒤에만 다시 소리로(드문드문 들리지 않게)
    const wants = this.reader === "voice" && (this.late !== this.planId || lv.beats.slice(k).every((x) => this.voice.ready.has(x.voice)));
    if (!wants) { this.timer = setTimeout(next, secs); return; }
    const t0 = performance.now();
    const room = new Promise((ok) => { this.timer = setTimeout(() => ok("late"), Math.max(SOUND_WAIT, secs)); });
    const buf = await Promise.race([this.voice.get(b.voice), room]);
    if (!mine()) return;
    clearTimeout(this.timer);
    const heard = buf && buf !== "late" ? await this.voice.wake() : false;
    if (!mine()) return;
    this.blocked = !!buf && buf !== "late" && !heard;
    if (heard) {
      if (this.late === this.planId) this.late = null;
      this.at = { k, from: at, t0: performance.now(), sound: true };
      this._look();
      return this.voice.play(buf, at, next);
    }
    if (!this.blocked) { this.late = this.planId; this._note("late"); }
    this._look();
    this.timer = setTimeout(next, Math.max(300, secs - (performance.now() - t0)));
  }

  _finish() {
    this.playing = false;
    this.done = true;
    this.at = null;
    this._media(false);
    this._look();
    this._note(`done ${this.scene.id} ${this.level}`);
  }

  // 미리 받을 차례 — 이 장면의 남은 문장, 다음 장면의 첫 문장, 이 일의 자세히 · 어떻게 첫 문장
  _ahead(k) {
    const s = this.scene, first = (lv) => (lv?.beats || []).slice(0, 1);
    this.voice.ahead([...this.lv.beats.slice(k), ...first(this.deck.scenes[this.i + 1]?.levels.sum), ...first(s.levels.detail), ...first(s.levels.how)].map((b) => b.voice));
  }

  // ---- 실시간 대화가 읽는다 — 장면의 문장을 한 번에 맡기고, 들리기 시작할 때마다 오는 알림으로 화면을 옮긴다 -------------
  _wire(body) {
    const p = this.wire.then(() => this.d.postJson("api/briefing/read", body)).catch(() => null);
    this.wire = p;
    return p;
  }

  async _live(k, run) {
    const beats = this.lv.beats.map((b) => b.voice); // 글이 아니라 큐카드의 자리 — 비공개 일은 서버가 거절한다
    this._show(k);
    this._media(true);
    this.at = { k, from: 0, t0: performance.now(), live: true };
    this._look();
    this.plan = null;
    const r = await this._wire({ beats, start: k, cut: true });
    if (run !== this.run || !this.playing) return;
    if (!r?.ok) { // 그 사이 끊겼다 — 하던 대로 읽는다
      this.reader = this.deck.voice ? "voice" : "caption";
      return this._beat(k, 0, run);
    }
    this.plan = r.plan;
    this.plans.add(r.plan);
    const q = this.early.filter((d) => (d.id || d.plan) === r.plan);
    this.early = [];
    q.forEach((d) => this.fromLive(d));
  }

  // 앞단 알림 brief-plan · brief-step · brief-end
  fromLive(d) {
    const id = d.id || d.plan;
    this.plans.add(id);
    if (id !== this.plan) { this.early = [...this.early.slice(-20), d]; return; }
    if (d.type === "brief-plan" && d.resume && !this.playing) { // 「크게 보여 줘」로 끊겼다가 서버가 그 문장부터 이음
      Object.assign(this, { playing: true, done: false, talking: "", held: null, at: { k: d.start || 0, from: 0, t0: performance.now(), live: true } });
      this._media(true);
      return this._look();
    }
    if (!this.playing) return;
    if (d.type === "brief-step") {
      this.at = { k: d.step, from: 0, t0: performance.now(), live: true };
      this._show(d.step);
    } else if (d.type === "brief-end") {
      if (d.reason === "done") return this._finish();
      this.pause();
      if (d.reason === "interrupted") this._talkOn();
    }
  }
  reads(plan) { return this.plans.has(plan); }

  // 실시간 대화의 말소리 — 사람이 말하기 시작하면 발표를 멈춘다. 빌린 대화는 말이 오가는 동안만 열어 둔다
  stir(who, on) {
    if (!this.active) return;
    this.touched = Date.now(); // 묻고 답하는 동안도 보는 중
    if (who === "user" && this.playing) { this.pause(); this._talkOn(); }
    if (who === "user" && on && this.lent) { this.asked.push(this.spoken = { text: "", via: "voice", at: this.spot(), live: true }); this.cut = this.speaking; }
    if (who === "bot") { this.speaking = on; this._other(on); }
    if (this.lent) this._idle();
  }
  _talkOn() { this.talking = "on"; this.voice.giveBack(); this._look(); }
  // 대화 쪽 목소리가 말한다(물음의 답 · 음성 입력의 답 읽어 주기) — 발표와 겹치지 않게 비켜 주고, 끼어든 것이면 그 말이 끝난 뒤 하던 문장부터
  _other(on) {
    if (on) { this.cut = false; this.settle(); } // 물음에 답이 왔다
    if (this.playing && this.reader === "live") return; // 실시간 대화가 발표를 읽는 소리
    if (on) {
      const cut = this.playing;
      this.pause();
      this.voice.giveBack();
      this.yielded = cut;
    } else if (this.yielded && !this.playing && !this.talking) this.play();
  }
  // 물음에 한 답 — 자막 자리에도(전체 화면 · 휴대폰에서는 대화창이 보이지 않는다). 이어 가면 그 문장의 자막으로 바뀐다
  answer(text) {
    if (this.cut) this.cut = false; // 이 물음으로 끊긴 앞 답의 글
    else this.settle();
    if (!this.active || !this.talking || this.playing) return;
    this.stage.caption.dataset.step = "답";
    this.stage.caption.textContent = text;
  }

  stopSound(keep = false) {
    clearTimeout(this.timer);
    clearTimeout(this.gap);
    this.voice.stop();
    if (keep) return;
    this.run = (this.run || 0) + 1;
    if (this.playing && this.reader === "live") this._wire({ stop: true });
    this.playing = false;
    this._media(false);
  }

  pause() {
    this.yielded = false;
    if (!this.playing) return;
    const a = this.at;
    this.held = a ? { id: this.planId, k: a.k, at: a.sound ? a.from + (performance.now() - a.t0) / 1000 : 0 } : null;
    this.stopSound();
    this._look();
    this._note(`pause ${a?.k}`);
  }

  async play() {
    if (this.suspended) return this.back();
    if (!this.stage.isOpen) this.stage.reopen();
    if (this.playing) return;
    const asked = !!this.talking;
    await this._endTalk();
    if (this.done) return this.playFrom(0);
    const h = this.held?.id === this.planId ? this.held : null;
    this._note("play");
    return this.playFrom(h ? h.k : this.beat, h && !asked ? h.at : 0); // 묻고 답한 뒤에는 끊긴 문장을 처음부터 다시
  }

  // ---- 보다가 묻기 — 발표를 멈추고 실시간 대화로 답한다 ------------------------------------------------------
  // 됐으면 true, 열다가 그만두어 작업 채팅으로 넘겼으면 HANDED. 실시간 대화를 쓸 수 없으면 까닭(글) — 부른 쪽이 원문을 작업 채팅으로 보낸다
  async ask(text = "", via = "text", at = this.spot()) {
    this.pause();
    if (this.scene.private || at?.veil || this.deck.scenes[(at?.n || 0) - 1]?.private) {
      if (this.lent) await this._endTalk(); // 빌린 대화가 열려 있으면 먼저 닫는다 — 부른 쪽이 넘기는 글이 엔진으로 가지 않게
      return "고객 비공개 내용은 외부 서비스인 실시간 대화로 보내지 않아요";
    }
    if (this.opening && !this.lent) await this.opening; // 앞서 열다 만 것이 마무리된 뒤에 새로 연다
    const q = { text, via, at };
    if (this.opening || !this.d.live()) {
      if (!this.opening) {
        if (!this.d.canTalk()) return "지금은 실시간 대화를 쓸 수 없어요";
        this.talking = "opening";
        this.lent = true;
        this._look();
        this._note("talk open");
        this.opening = this._openTalk();
      }
      if (text) this.asked.push(q); // 열리면 모아서 한 번에 묻는다
      const why = await this.opening;
      if (why === true) return true;
      if (!text) return why === CLOSED || why;
      await q.gone;
      return q.sent ? HANDED : why; // 넘기지 못했으면 부른 쪽이 한 번 더 보낸다(입력 칸의 글이 남는다)
    }
    this._talkOn();
    this._note("talk on");
    if (this.lent) this._idle();
    if (text) { this.asked.push(q); this.cut = this.speaking; this.d.say(text); }
    return true;
  }

  // 빌려서 연다 — 이 장면의 글이 엔진에 닿은 뒤에, 여는 동안 온 물음을 묻는다. 못 열었으면 까닭(물음은 _endTalk 가 넘긴다)
  async _openTalk() {
    const ok = await this.d.talk(true);
    this.opening = null;
    if (!this.lent) return CLOSED; // 여는 도중에 이어 듣거나 넘기거나 닫았다
    if (!ok) { await this._endTalk(NOLINK); return NOLINK; }
    this._talkOn();
    this._note("talk on");
    this._idle();
    const q = this.asked.filter((x) => !x.live); // 그사이 마이크로 한 말은 엔진이 이미 들었다
    if (q.length) this.d.say(q.map((x) => x.text).join("\n"));
    return true;
  }

  // 빌린 동안 이어서 쓴 말 — 답을 듣지 못하면 이것도 작업 채팅으로
  async more(text) {
    if (this.opening && this.asked.some((x) => x.text === text)) return; // 여는 동안 같은 글을 또 보냄
    const at = this.spot();
    const why = await this.ask(text, "text", at);
    if (why !== true && why !== HANDED) await this._toChat([{ text, via: "text", at }], why);
  }

  // 빌린 동안 말로 물음 — 받아쓴 글(조각은 이어 붙고, 끝 글이 오면 그것으로)
  listen(d) {
    if (!this.spoken || !d?.text || d.input_type === "chat" || d.input_type === "backchannel") return;
    this.spoken.text = d.final === false ? this.spoken.text + d.text : d.text;
    if (d.final !== false) this.spoken = null;
  }

  // 답이 왔거나, 되읽기 카드가 떴거나, 작업 채팅으로 넘어갔다 — 더 챙길 물음이 없다
  settle() { if (this.talking === "on") this.asked = []; }

  _idle() {
    clearTimeout(this.idle);
    this.idle = setTimeout(async () => {
      if (this.lent && !(await this._endTalk())) this.d.addLine("sys", "한동안 말이 없어 실시간 대화를 닫았어요. 「이어 듣기」를 누르면 멈춘 문장부터 이어져요");
    }, TALK_IDLE);
  }

  // 엔진이 말을 알아듣고 화면을 움직임(briefing 도구) — 움직인 말은 답을 기다리는 물음이 아니다
  moved(a, n) {
    if (this.talking === "on") this.asked.pop();
    return this.act(a, n);
  }

  // 물음을 마침 — 빌린 실시간 대화는 돌려준다(하던 음성 입력으로). 이어 듣든 넘기든 닫든 끊기든, 답을 듣지 못한 물음은 여는 중의 것도 모두 여기서 작업 채팅으로 넘기고 그 수를 돌려준다.
  async _endTalk(why = CLOSED) {
    clearTimeout(this.idle);
    const lent = this.lent, opening = this.talking === "opening";
    const q = lent ? this.asked.filter((x) => x.text) : [];
    this.lent = false;
    this.talking = "";
    this.asked = [];
    this.spoken = null;
    if (lent) this._note("talk close");
    const back = (async () => {
      if (lent) await this.d.talk(false);
      this._look();
    })();
    this._look();
    const gone = q.length ? back.then(() => this._toChat(q, why)) : null;
    q.forEach((x) => { x.gone = gone; });
    if (!opening) await back; // 여는 중이던 연결은 뒤에서 마무리한다 — 발표는 기다리지 않고 잇는다
    return q.length;
  }

  // 저널 TV 모드가 창을 덮음(tvtalk.js) — 읽던 말을 멈추고, 빌린 실시간 대화는 돌려준다. 답을 듣지 못한 물음은 작업 채팅으로 간다. 빌려 둔 것이 있었으면 true
  cover() {
    const lent = !!this.lent;
    if (this.active) this.pause();
    if (lent) this._endTalk();
    return lent;
  }

  // 연결이 끊김(app.js) — 실시간 대화가 읽던 중이면 그 문장에서 멈추고, 빌린 것이면 돌려준다
  dropped() {
    if (!this.active) return;
    if (this.playing && this.reader === "live") this.pause();
    if (this.lent && this.talking === "on") this._endTalk("답을 듣기 전에 실시간 대화가 끊겼어요");
    else if (!this.lent && this.talking) { this.talking = ""; this._look(); }
  }

  // 고객 비공개 물음의 답(앞단이 hush 를 붙여 보냄) — 거기 든 그림을 기억해 둔다. 떠 있으면 veiled.
  veil(d) {
    const got = [d.src || "", ...[...(d.md || "").matchAll(/^```[ \t]*mermaid[ \t]*\n([\s\S]*?)^```/gm)].map((m) => m[1])].map((x) => x.trim()).filter(Boolean);
    got.forEach((x) => this.veils.add(x));
    if (got.length) this.guard(true);
  }
  // 그런 그림이 새로 왔거나 무대에 다시 떴다(app.js 의 onChange · onDrawn) — 빌린 실시간 대화가 열려 있으면 닫는다. 그 그림을 보며 하는 말이 켜 둔 마이크로 밖의 엔진에 가지 않게
  guard(came = false) {
    if (this.lent && (came || this.veiled())) this._endTalk(VEILED).then((q) => q || this.d.addLine("sys", VEILED));
  }
  veiled() { return !!this.stage.isOpen && this.veils.has((this.stage.diagram?.src || "").trim()); }

  // 그림의 요소를 누름(app.js) — 비공개 일의 그림이면 실시간 대화(밖의 엔진)로 보내지 않고 까닭을 알린다
  keeps() {
    if (!this.d.live() || !(this.veiled() || (this.active && !this.suspended && this.scene?.private))) return false;
    this.d.addLine("sys", "고객 비공개 내용은 외부 서비스인 실시간 대화로 보내지 않아요. 음성 입력으로 바꾸면 작업 채팅에 물어볼 수 있어요.");
    return true;
  }

  // ---- 넘기기 · 파고들기 -------------------------------------------------------------------------
  next() { return this.i + 1 < this.deck.scenes.length ? this.enter(this.i + 1) : (this._note("last"), false); }
  prev() { return this.enter(Math.max(0, this.i - 1)); }
  first() { return this.enter(0); }
  up() { return this.level === "sum" ? false : this.enter(this.i, "sum", 0, { play: false }); }
  replay() { return this.enter(this.i, this.level); }

  // 자세히 — 데모 영상이 있으면 자세히 쪽을 깔고 영상을 튼다. 닫으면 그 쪽이다
  async detail() {
    const lv = this.scene?.levels.detail;
    if (!lv) return false;
    const v = lv.video;
    await this.enter(this.i, "detail", 0, { play: !v });
    if (v) this.watch(v);
    return true;
  }

  // 어떻게 만들었나 — 설계 그림을 짚으며 읽는다. 보고 있을 때 다시 누르면 기존 설명 영상
  async how() {
    const lv = this.scene?.levels.how;
    if (!lv) return false;
    if (this.level === "how" && lv.video) { this.watch(lv.video); return true; }
    await this.enter(this.i, "how", 0, { play: !!lv.beats.length });
    if (!lv.beats.length && lv.video) this.watch(lv.video);
    return true;
  }

  watch(v) {
    this.pause();
    this._note("video " + v.id);
    const s = this.scene;
    if (v.src === "yt") { this.watchingVideo = this.d.video.open({ id: v.id, label: v.label, title: s.title, key: s.key }); return; }
    this.d.openLink({ url: driveUrl(v.id), label: `${s.title} · ${v.label}` });
  }

  _videoClosed() {
    if (!this.watchingVideo) return;
    this.watchingVideo = false;
    this._note("video closed");
    if (this.active && !this.suspended) this._look();
  }

  setMinutes(n) {
    const here = this.scene?.id;
    this.stopSound();
    return this.start({ minutes: n, edition: this.deck?.edition || "", resume: this.scene?.kind === "open", scene: here });
  }

  // 말 · 단추 · 엔진 도구가 모두 이 하나로. 할 수 없는 것이면 까닭을 돌려준다. 발표를 움직이면 묻고 답하기는 끝난 것이다
  async act(a, n) {
    if (!this.active) return a === "start" ? this.start() : false;
    if (this.suspended && a === "play") return this.back(); // 다른 그림에 비켜 서 있었으면 보던 장면을 다시 그리고 이어 간다
    if (this.suspended && a !== "end" && a !== "pause") { this.suspended = false; this.stage.root.classList.remove("brief-away"); }
    const s = this.scene;
    if (a === "ask") return this.ask();
    if (a !== "pause" && a !== "play") await this._endTalk();
    if (a === "goto") return n >= 1 && n <= this.deck.scenes.length ? this.enter(n - 1) : "그 번호의 장면은 없어요";
    if (a === "minutes") return this.setMinutes(n);
    if (a === "detail" && !s.levels.detail) return "이 장면에는 더 자세한 자료가 없어요";
    if (a === "how" && !s.levels.how) return "이 장면에는 어떻게 만들었는지 설명이 없어요";
    if (a === "next" && this.i + 1 >= this.deck.scenes.length) return "마지막 장면이에요";
    if (this.watchingVideo && a !== "pause") this.d.video.close();
    if (a === "pause" || a === "play") this.report(); // 사람이 누르거나 말한 것 — 보는 중이고, 외부 접속의 「일」이다
    if (["next", "prev", "first", "detail", "how", "up", "pause", "play", "replay", "end"].includes(a)) return this[a]();
    return false;
  }

  // ---- 말 — 화면을 움직이는 말인지 서버(작은 모델)에 묻는다. 움직였으면 true, 아니면 false(부른 쪽이 원문을 작업 채팅으로) --------------
  async judge(text, inside) {
    const body = inside ? { text, scenes: this.deck.scenes.map(({ id, title }) => ({ id, title })), now: this.i + 1 } : { text };
    const wait = new Promise((ok) => setTimeout(() => ok({ act: "other", how: "slow" }), SAY_WAIT));
    try {
      return (await Promise.race([this.d.postJson("api/briefing/say", body), wait])) || { act: "other" };
    } catch {
      return { act: "other", how: "error" };
    }
  }

  // was.sent: 원문을 이미 작업 채팅에 넘겼다(보고 밖에서 글로 쓴 말) — 말풍선 · 되돌리기를 또 만들지 않는다
  async heard(text, via, was = {}) {
    const inside = this.active, at = was.at || this.spot();
    if (inside) this.pause(); // 무슨 말인지 알아보는 동안 앞질러 읽지 않는다
    const r = await this.judge(text, inside);
    this._note(`say ${r.act} ${r.how || ""}`);
    if (!r.act || r.act === "other") return false;
    if (r.act === "ask") return this._asked(text, via, r, at);
    const did = r.act === "start" ? (this.start(), null) : await this.act(r.act, r.n);
    if (!was.sent) this.echo(text, via, r, typeof did === "string" ? did : "", at);
    return true;
  }

  // 발표에 대해 묻는 말 — 실시간 대화로 답한다(그 말의 말풍선은 앞단이 돌려준다). 쓸 수 없으면 까닭을 알리고 하던 대로 작업 채팅으로
  async _asked(text, via, r, at) {
    const ok = await this.ask(text, via, at);
    if (ok === HANDED) return true;
    if (ok === true) { this.echo(text, via, r, "", at, true); return true; }
    this._told(ok, false); // 넘기는 것은 이 다음(부른 쪽)이다 — 아직 넘겼다고 하지 않는다. 넘긴 뒤에는 접수 번호가 뜬다
    return false;
  }
  _told(why, sent = true) { this.d.addLine("sys", `${why || "실시간 대화를 쓸 수 없어요"} — ${sent ? "작업 채팅에 넘겼어요" : "작업 채팅으로 넘길게요"}. 답은 나중에 글로 와요.`); }
  // 물음들을 작업 채팅으로 — 하나씩 차례대로(앞서 넘기던 것이 있으면 그 뒤에)
  _toChat(asked, why) {
    const run = () => this._hand(asked, why);
    return (this.handing = Promise.resolve(this.handing).then(run, run));
  }
  async _hand(asked, why) {
    let sent = false;
    for (const q of asked) {
      const { text, via, at } = q;
      if (![...document.querySelectorAll("#lines .line.me .text")].slice(-3).some((n) => n.textContent.split("\n").includes(text))) this.d.addLine("me", text, via === "voice" ? "나" : "나 · 글");
      q.sent = !!(await this.d.sendRaw(text, via, at));
      sent = sent || q.sent;
    }
    if (sent) this._told(why);
  }

  // 화면을 움직인 말 — 대화에 한 줄 남기고, 잘못 알아들었으면 원문을 작업 채팅으로 보낼 수 있게
  echo(text, via, r, why, at, said = false) {
    const DID = { next: "다음 장면으로 넘겼어요", prev: "이전 장면으로 갔어요", first: "처음 장면으로 갔어요", detail: "자세히 보여 드려요", how: "어떻게 만들었는지 보여 드려요", up: "요약 장면으로 돌아왔어요",
      goto: "그 장면으로 갔어요", pause: "발표를 멈췄어요", play: "이어서 들려드려요", replay: "이 장면을 처음부터 다시 들려드려요", minutes: "보고 시간을 바꿨어요", end: "보고를 닫았어요", start: "보고를 열었어요", ask: "발표를 멈추고 실시간 대화로 답을 들려드려요" };
    if (!said) this.d.addLine("me", text, via === "voice" ? "나" : "나 · 글");
    const li = this.d.addLine("sys brief-echo", why || DID[r.act] || "");
    const b = el("button", { type: "button", class: "brief-undo", text: "작업 채팅으로 보내기", title: "잘못 알아들었으면 눌러 주세요 — 하신 말을 그대로 작업 채팅에 보내요" });
    b.addEventListener("click", async () => {
      b.disabled = true;
      this.d.postJson("api/briefing/say", { text, undo: true }).catch(() => {});
      this.asked = this.asked.filter((x) => x.text !== text); // 바로 아래에서 보낸다
      if (this.lent) await this._endTalk(); // 묻는 말로 잘못 알아들음 — 빌린 실시간 대화를 돌려주고 작업 채팅으로
      await this.handing;
      if (await this.d.sendRaw(text, via, at)) b.remove();
      else b.disabled = false;
    });
    li.appendChild(b);
  }

  // ---- 본 자리 ------------------------------------------------------------------------------
  _beat20() {
    clearInterval(this.seenTimer);
    this.seenTimer = setInterval(() => {
      if (!document.hidden && this.stage.isOpen && (this.playing || Date.now() - this.touched < LINGER_MS)) this.report(false, true);
    }, SEEN_MS);
  }
  // auto: 화면이 저절로 알리는 것 — 외부 접속의 「일」로 세지 않게 머리글을 붙인다(열어 둔 탭이 접속을 붙잡지 않게)
  report(last = false, auto = false) {
    if (!this.deck || !this.scene) return;
    if (!auto) this.touched = Date.now();
    const atEnd = this.i === this.deck.scenes.length - 1;
    this.d.postJson("api/briefing/seen", { edition: this.deck.id, scene: atEnd && last ? "" : this.scene.id, level: this.level, beat: this.beat, minutes: this.deck.minutes, past: !!this.deck.edition, open: this.scene.kind === "open" }, { auto }).catch(() => {});
  }
  // 작업 채팅으로 넘기는 말에 붙이는 장면. 비공개 장면에서 비켜 서 있는 동안과, 비공개 물음의 답으로 온 그림이 떠 있는 동안에도 붙인다 — 이어서 묻는 말도 비공개로 남게
  spot() {
    const w = this.where(this.scene?.private), veil = this.veiled();
    return w || veil ? { ...(w && { title: w.title, change: w.change, level: w.level, n: w.n, of: w.of }), ...(veil && { veil }) } : null;
  }
  // 지금 화면 보고(screenreport.js)에 싣는 자리 — 물으면 이 장면의 글로 답할 수 있게 큐카드의 문장도(비공개 일은 key 만 — 작업 채팅으로 넘어가는 줄에 쓰고, 실시간 대화로 가는 알림에서는 앞단이 뺀다)
  where(aside = false) {
    if (!this.active || (this.suspended && !aside) || !this.scene) return null;
    const s = this.scene;
    const all = Object.entries(s.levels).filter(([, lv]) => lv?.beats.length).map(([k, lv]) => `${LEVEL_KO[k]}: ${lv.beats.map((b) => b.cap).join(" ")}`);
    // at · list: 글과 함께 그 글이 온 자리 — 띄워 둔 사이에 비공개로 가려졌으면 서버가 글을 싣지 않는다
    const at = Object.values(s.levels).flatMap((lv) => (lv?.beats || []).slice(0, 1).map((b) => b.voice));
    return { private: !!s.private, at, list: s.kind === "open" ? (s.list || []).filter((x) => !x.private).map((x) => x.id) : [], title: s.private ? "비공개 일" : s.title, change: s.key || "", level: LEVEL_KO[this.level], n: this.i + 1, of: this.deck.scenes.length,
      cue: s.private ? "" : all.join(" ").slice(0, CUE_MAX),
      scenes: this.deck.scenes.map((x) => ({ id: x.id, title: x.private ? "비공개 일" : x.title })) }; // 번호는 화면의 것 그대로 — 실시간 대화가 이름을 듣고 고른다
  }

  // ---- 그리기 -------------------------------------------------------------------------------
  draw(root) {
    const s = this.scene;
    root.replaceChildren(({ open: () => this._open(s), work: () => this._work(s), rest: () => this._rest(s), close: () => this._close(s) }[s.kind])());
    root.dataset.kind = s.kind;
    root.scrollTop = 0;
    this.shown = null;
    const first = this.lv?.beats.find((b) => b.show != null)?.show ?? (this.lv?.shows.length ? 0 : null);
    if (first != null) this._visual(first);
  }

  _btn(cls, text, fn, attrs = {}) {
    const b = el("button", { type: "button", class: cls, ...attrs }, text);
    b.addEventListener("click", fn);
    return b;
  }

  _open(s) {
    const d = this.deck, big = s.list || [];
    const go = (id) => this.enter(d.scenes.findIndex((x) => x.id === id));
    const past = (d.past || []).length || d.edition ? el("select", { class: "bs-past", "aria-label": "지난 보고 고르기" }, [
      el("option", { value: "", selected: !d.edition, text: "이번 보고" }), ...(d.edition && !(d.past || []).includes(d.edition) ? [d.edition] : []).concat(d.past || []).map((e) => el("option", { value: e, selected: e === d.edition, text: md(e + "T00:00") + " 보고" }))]) : null;
    past?.addEventListener("change", () => this.start({ edition: past.value }));
    return el("div", { class: "bs bs-open" }, [
      el("div", { class: "bs-lead" }, [
        el("h2", { text: d.edition ? `${md(d.id + "T00:00")} 보고` : "지난 7일 보고" }),
        el("p", { class: "bs-sub", text: `${md(d.from)} – ${md(d.to)} · ${s.total}건 가운데 큰 일 ${big.length}건 · ${mins(d.secs)}` }),
      ]),
      el("ol", { class: "bs-toc" }, big.map((x, n) => el("li", { "data-el": `toc:${n}` }, [
        this._btn("bs-toc-go", [el("b", { text: String(n + 1) }), el("span", { class: "t" }, [el("strong", { text: x.title }), x.line ? el("small", { text: x.line }) : null]),
          x.private ? el("em", { class: "bs-tag lock", text: "비공개" }) : null, x.ready ? null : el("em", { class: "bs-tag", text: "발표 준비 중" })], () => go(x.id), { "data-key": (d.scenes.find((y) => y.id === x.id) || {}).key || x.id }),
      ]))),
      el("div", { class: "bs-foot" }, [
        this.resumeAt ? this._btn("bs-chip strong", `보던 장면부터 이어 보기 · ${d.scenes[this.resumeAt.i].title}`, () => { const r = this.resumeAt; this.resumeAt = null; this.enter(r.i, r.level, r.beat); }) : null,
        el("span", { class: "bs-mins", role: "group", "aria-label": "보고 시간" }, [5, 10, 15].map((n) => this._btn("bs-chip", `${n}분`, () => this.setMinutes(n), { "aria-pressed": String(d.minutes === n) }))),
        past,
        s.hidden ? el("span", { class: "bs-note", text: `비공개 일 ${s.hidden}건은 이 맥에서만 볼 수 있어요` }) : null,
      ]),
    ]);
  }

  _head(s, n) {
    const works = this.deck.scenes.filter((x) => x.kind === "work");
    const meta = [`${works.indexOf(s) + 1} / ${works.length}`, s.bv != null ? `BV ${s.bv}` : "", `${md(s.when)}`].filter(Boolean).join(" · ");
    return el("header", { class: "bs-head" }, [
      el("p", { class: "bs-kick" }, [meta, s.stageNote ? el("em", { class: "bs-tag wait", text: s.stageNote }) : null, s.private ? el("em", { class: "bs-tag lock", text: "비공개 · 이 맥에서만" }) : null,
        s.ready ? null : el("em", { class: "bs-tag", text: "발표 준비 중 · 기존 글과 영상으로 보여 드려요" })]),
      el("h2", { text: s.title }),
      s.line ? el("p", { class: "bs-line", text: s.line }) : null,
    ]);
  }

  _work(s) {
    const lv = this.lv;
    const media = lv.shows.length ? el("figure", { class: "bs-media" }) : null;
    const pts = lv.points.length ? el("ol", { class: "bs-points" }, lv.points.map((p, i) => el("li", { "data-el": `point:${i}`, text: p }))) : null;
    const said = s.ready || !s.about ? null : el("p", { class: "bs-about", text: s.about });
    const folds = this.level === "sum" && s.folds.length ? el("p", { class: "bs-folds", text: `함께 묶은 일 ${s.folds.length}건 · ${s.folds.map((f) => f.title).join(" · ")}` }) : null;
    return el("div", { class: "bs bs-work" + (media ? "" : " plain"), "data-level": this.level }, [this._head(s), said, media || pts ? el("div", { class: "bs-body" }, [media, pts]) : null, folds, this._foot(s)]);
  }

  _foot(s) {
    const lv = this.lv;
    return el("footer", { class: "bs-foot" }, [
      this.level !== "sum" && lv.video ? this._btn("bs-chip strong", `${lv.video.label.includes("영상") ? lv.video.label : lv.video.label + " 영상"} 크게 보기`, () => this.watch(lv.video)) : null,
      this._btn("bs-chip", "카드 보기", () => this.card(s.key)),
      s.sources.length || s.madeAt ? el("span", { class: "bs-note", text: [s.sources.length ? "근거 " + s.sources.map((x) => x.label).join(" · ") : "", s.madeAt ? `${mdhm(s.madeAt)} 발표 원고 작성` : ""].filter(Boolean).join(" — ") }) : null,
    ]);
  }

  _rest(s) {
    const LIM = 4;
    return el("div", { class: "bs bs-rest" }, [
      el("div", { class: "bs-lead" }, [el("h2", { text: "그 밖에 한 일" }), el("p", { class: "bs-sub", text: `${s.count}건` + (s.hidden ? ` · 비공개 일 ${s.hidden}건은 이 맥에서만 볼 수 있어요` : "") })]),
      el("div", { class: "bs-groups" }, s.groups.map((g, gi) => {
        const row = (r) => el("li", {}, this._btn("bs-row", [el("span", { text: r.line }), r.stageNote ? el("em", { class: "bs-tag wait", text: r.stageNote }) : null], () => this.card(r.key), { title: r.title || "", "data-key": r.key || "" }));
        const ul = el("ul", {}, g.items.slice(0, LIM).map(row));
        const more = g.items.length > LIM ? this._btn("bs-more", `${g.items.length - LIM}건 더 보기`, () => { g.items.slice(LIM).forEach((r) => ul.appendChild(row(r))); more.remove(); }) : null;
        return el("section", { class: "bs-group", "data-el": `group:${g.n ?? "-" + gi}` }, [el("h3", {}, [g.name, el("small", { text: String(g.items.length) }), g.private ? el("em", { class: "bs-tag lock", text: "비공개" }) : null]), ul, more]);
      })),
    ]);
  }

  _close() {
    const wait = this.deck.scenes.filter((x) => x.kind === "work" && x.stage === "검수 대기");
    return el("div", { class: "bs bs-close" }, [
      el("div", { class: "bs-lead" }, [el("h2", { text: "여기까지입니다" }), wait.length ? el("p", { class: "bs-sub", text: "검수 대기" }) : null]),
      wait.length ? el("ul", { class: "bs-wait" }, wait.map((x) => el("li", {}, this._btn("bs-row", [el("span", { text: x.title }), el("em", { class: "bs-tag wait", text: "검수하기" })], () => this.card(x.key), { "data-key": x.key || "" })))) : null,
      el("div", { class: "bs-foot" }, [this._btn("bs-chip strong", "처음부터 다시 보기", () => this.first()), this._btn("bs-chip", "보고 닫기", () => this.end())]),
    ]);
  }

  // 그 일의 카드 — 무대에 보드를 띄운다. 보고는 멈춰 있고 「보고로 돌아가기」로 돌아온다
  card(key) { if (key) this.stage.openBoard(boardSrc("detail", { key }), key); }

  _visual(n) {
    const box = this.stage.sceneEl.querySelector(".bs-media"), sh = this.lv?.shows[n];
    if (!box || !sh || this.shown === n) return;
    this.shown = n;
    this.clip.show(box, sh);
    box.querySelector("figcaption").textContent = sh.alt || "";
  }

  _media(on) { this.clip.run(on && !!this.stage.sceneEl?.querySelector(".bs-media")); }

  // ---- 넘기기 줄 -----------------------------------------------------------------------------
  _bar() {
    const b = (id, text, act, title) => this._btn("bb " + id, text, () => this.act(act), { "data-act": act, title: title || text });
    this.b = {
      first: b("bb-first", "처음으로", "first"), prev: b("bb-prev", "이전", "prev", "이전 장면(←)"),
      play: this._btn("bb bb-play", "멈춤", () => this.act(this.playing ? "pause" : "play"), { "data-act": "toggle", title: "멈춤 · 이어 듣기(빈칸)" }),
      next: b("bb-next", "다음", "next", "다음 장면(→)"),
      ask: b("bb-ask", "질문하기", "ask", "발표를 멈추고 실시간 대화로 말로 묻고 답을 들어요. 소리 토큰 비용이 들어요."),
      detail: b("bb-detail", "자세히", "detail", "자세히(↓)"), how: b("bb-how", "어떻게 만들었나", "how"), up: b("bb-up", "위로", "up", "요약으로(↑)"),
      list: this._btn("bb bb-list", "", () => this._toc(), { "aria-expanded": "false", title: "장면 고르기" }),
      end: b("bb-end", "보고 닫기", "end"),
      back: this._btn("bb bb-back", "보고로 돌아가기", () => this.back()),
    };
    this.toc = el("div", { class: "bb-toc glass", role: "menu", hidden: true });
    this.bar = el("div", { class: "brief-bar", role: "toolbar", "aria-label": "보고 넘기기" }, [
      el("div", { class: "bb-set go" }, [this.b.first, this.b.prev, this.b.play, this.b.next]),
      el("div", { class: "bb-set deep" }, [this.b.detail, this.b.how, this.b.up]),
      el("div", { class: "bb-set more" }, [this.b.ask, this.b.list, this.b.end]), this.b.back, this.toc]);
    this.stage.root.appendChild(this.bar);
    document.addEventListener("click", (e) => { if (!this.toc.hidden && !this.toc.contains(e.target) && !this.b.list.contains(e.target)) this._toc(false); });
  }

  _toc(on = this.toc.hidden) {
    this.toc.hidden = !on;
    this.b.list.setAttribute("aria-expanded", String(on));
    if (on) this.toc.replaceChildren(...this.deck.scenes.map((s, n) => this._btn("bb-toc-row", [el("b", { text: String(n + 1) }), el("span", { text: s.title })], () => { this._toc(false); this.enter(n); }, { role: "menuitem", "aria-current": n === this.i ? "true" : null })));
  }

  _look() {
    const s = this.scene, b = this.b;
    if (!s) return;
    const lv = this.lv, deep = this.level !== "sum";
    b.prev.disabled = b.first.disabled = this.i === 0 && !deep;
    b.next.disabled = this.i + 1 >= this.deck.scenes.length;
    b.next.classList.toggle("ready", this.done && !deep);
    b.play.textContent = this.playing ? "멈춤" : this.done ? "다시 듣기" : "이어 듣기";
    b.play.disabled = !lv?.beats.length;
    b.play.dataset.state = this.playing ? "on" : this.talking ? "wait" : "off";
    b.ask.hidden = s.private || !(this.d.live() || this.d.canTalk());
    b.ask.textContent = this.talking === "opening" ? "연결하는 중" : this.talking ? "듣는 중" : "질문하기";
    b.ask.disabled = !!this.talking;
    b.detail.hidden = b.how.hidden = s.kind !== "work";
    b.detail.disabled = !s.levels.detail;
    b.how.disabled = !s.levels.how;
    b.detail.setAttribute("aria-pressed", String(this.level === "detail"));
    b.how.setAttribute("aria-pressed", String(this.level === "how"));
    b.how.textContent = this.level === "how" && lv.video ? "구현 설명 영상" : "어떻게 만들었나";
    b.up.hidden = !deep;
    b.list.textContent = `${this.i + 1} / ${this.deck.scenes.length}`;
    b.back.hidden = !this.suspended;
    this.stage.root.classList.toggle("brief-muted", !!this.blocked);
    this.stage.root.classList.toggle("brief-late", this.playing && this.reader === "voice" && this.late === this.planId);
    this.stage.root.classList.toggle("brief-done", this.done);
    this.bar.style.setProperty("--p", pct((this.i + 1) / this.deck.scenes.length));
  }

  // ---- 들어가는 곳 · 글쇠 ------------------------------------------------------------------------
  _entries() {
    this.openBtn = document.getElementById("briefOpen");
    this.openBtn?.addEventListener("click", () => this.open());
    document.getElementById("briefEmpty")?.addEventListener("click", () => this.open());
  }
  // 들어가는 단추 — 보던 보고가 있으면 그대로 돌아가고, 없으면 새로 연다. 탭을 스스로 바꾸면 true
  open() {
    if (!this.active) this.start();
    else if (this.suspended) this.back();
    else if (!this.stage.isOpen) this.stage.reopen();
    this.setTab("brief");
    return true;
  }
  setTab(t) { this.d.setTab?.(t); }

  _keys() {
    document.addEventListener("keydown", (e) => {
      if (!this.active || this.suspended || !this.stage.isOpen || e.defaultPrevented || e.isComposing || e.metaKey || e.ctrlKey || e.altKey) return;
      if (!document.getElementById("videoDlg").hidden) return;
      const t = e.target;
      if (t.closest && t.closest("input, textarea, select, [contenteditable]")) return;
      if (e.key === " " && t.closest?.("button")) return; // 단추 위의 빈칸은 그 단추
      const a = { ArrowRight: "next", ArrowLeft: "prev", ArrowDown: "detail", ArrowUp: "up", Home: "first", PageDown: "next", PageUp: "prev" }[e.key] || (e.key === " " ? (this.playing ? "pause" : "play") : "");
      if (!a) return;
      e.preventDefault();
      this.act(a);
    });
  }
}
