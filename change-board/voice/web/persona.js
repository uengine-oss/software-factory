// 가상 직원 — 얼굴 켜기 · 목소리 고르기(따로 고른다). 이 맥 화면에서만 보인다(앞단 whoami 의 persona — 외부 접속 화면에는 단추가 없음).
// - 얼굴: 이 브라우저에 기억. 켤 때만 face/scene.js · vendor/three.js · 얼굴 자료를 받는다. 입은 이 브라우저에서 실제로 내는 소리에 맞춘다
//   — 얼굴이 켜져 있으면 소리는 얼굴의 소리 길(0.16초 늦춤)로만 나고 #botAudio 는 소리를 끈 채 붙여 둔다(두 번 나지 않게).
// - 목소리 · 음성 입력의 읽어 주기: 앞단에 사람마다 기억(/api/persona). 연결을 열 때 정해지므로 바꾸면 다시 잇는다.
// - 실패하면 까닭을 보이고 기존 길로 이어 간다(가정 A6) — 얼굴이 안 되면 #botAudio 로, 목소리가 안 되면 기존 목소리로.
const $ = (id) => document.getElementById(id);
const FACE = "voice-persona-face";
const VOICE_WHY = { down: "이 맥에서 가상 직원 목소리를 켜지 않았어요.", slow: "이 맥의 가상 직원 목소리에 연결하지 못했어요." };

export class Persona {
  constructor({ headers, addLine, reconnect, connected, dictation }) {
    this.h = { headers, addLine, reconnect, connected, dictation };
    this.audio = $("botAudio");
    this.info = null;
    this.stream = null;
    this.guest = null; // 주간 보고의 소리가 얼굴을 쓰는 중(host)
    this.face = null; // 장면(face/scene.js)
    this.want = false;
    this.busy = false;
    this.route = 0;
    this.speaking = false;
    this.btn = $("ajBtn");
    this.pop = $("ajPop");
    this.box = $("ajFace");
    this.btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = this.pop.hidden;
      for (const id of ["infoPop", "costPop"]) $(id).hidden = true; // 작은 창이 겹치지 않게
      this.show(open);
      if (open) this.refresh();
    });
    document.addEventListener("click", (e) => { if (!this.pop.hidden && !this.pop.contains(e.target) && !this.btn.contains(e.target)) this.show(false); }, true); // 다른 작은 창의 단추를 눌러도 닫힘
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !this.pop.hidden) { this.show(false); this.btn.focus(); } });
    $("ajFaceOn").addEventListener("change", (e) => this.setFace(e.target.checked));
    $("ajFaceOff").addEventListener("click", () => this.setFace(false));
    for (const r of this.pop.querySelectorAll("[name=ajVoice]")) r.addEventListener("change", () => this.save({ voice: r.value }));
    $("ajRead").addEventListener("change", (e) => this.save({ read: e.target.checked }));
    $("ajHush").addEventListener("click", () => this.hush());
    window.__persona = this; // 시험 · 측정용
  }

  show(open) {
    this.pop.hidden = !open;
    this.btn.setAttribute("aria-expanded", String(open));
  }

  /** whoami — 이 맥 화면이고 얼굴이나 목소리가 차려져 있을 때만 단추를 보인다 */
  async enable(on) {
    this.btn.hidden = !on;
    if (!on) { this.show(false); this.drop(); return; }
    await this.refresh();
    if (localStorage.getItem(FACE) === "1" && this.info?.face?.ok) this.setFace(true);
  }

  async refresh() {
    try {
      const r = await fetch("api/persona", { headers: this.h.headers(), cache: "no-store" });
      if (r.ok) this.info = await r.json();
    } catch { /* 앞단이 꺼짐 — 앞서 받은 것으로 */ }
    this.render();
  }

  render() {
    const { face, voice, pref } = this.info || {};
    if (!face) return;
    $("ajFaceRow").hidden = !face.set;
    $("ajFaceOn").disabled = !face.ok || this.busy;
    $("ajFaceOn").checked = this.want;
    $("ajFaceNote").textContent = !face.ok ? "얼굴 자료가 없거나 부족해 얼굴을 켤 수 없어요. 얼굴 자료를 확인해 주세요"
      : this.busy ? "얼굴을 불러오는 중이에요"
      : this.want ? "어느 목소리든 들리는 소리에 맞춰 입이 움직여요" : `처음 켜면 이 맥에서 얼굴 자료 ${Math.round(face.bytes / 1e6)}MB를 불러와요. 몇 초 걸릴 수 있어요`;
    $("ajVoiceBox").hidden = !(voice.set && voice.realtime);
    $("ajReadBox").hidden = !(voice.set && voice.read);
    for (const r of this.pop.querySelectorAll("[name=ajVoice]")) {
      r.checked = r.value === pref.voice;
      r.disabled = r.value === "persona" && !voice.ok && pref.voice !== "persona";
    }
    $("ajRead").checked = pref.read;
    $("ajRead").disabled = !voice.ok && !pref.read;
    const why = voice.set && !voice.ok ? VOICE_WHY[voice.why] || VOICE_WHY.down : "";
    $("ajVoiceNote").hidden = !why;
    $("ajVoiceNote").textContent = why ? `${why} 지금 연결하면 기존 목소리로 답해요` : "";
    this.btn.classList.toggle("on", this.want || pref.voice === "persona" || pref.read);
  }

  async save(change) {
    let r = null;
    try {
      const h = this.h.headers();
      h.set("Content-Type", "application/json");
      r = await fetch("api/persona", { method: "POST", headers: h, body: JSON.stringify(change) });
    } catch { /* 아래에서 알림 */ }
    if (!r?.ok) {
      const e = r ? await r.json().catch(() => ({})) : {};
      this.h.addLine("sys", "선택을 저장하지 못했어요. 다시 골라 주세요: " + (e.detail || "앞단에 닿지 않아요"));
      return this.render();
    }
    this.info = await r.json();
    this.render();
    if (this.info.reconnect && this.h.connected()) {
      this.h.addLine("sys", "목소리를 바꾸려고 다시 연결해요. 대화는 이어져요");
      await this.h.reconnect();
    }
  }

  // ---- 소리 길 -----------------------------------------------------------------
  /** 앞단의 소리가 실린 길 — 얼굴이 켜져 있으면 얼굴로, 아니면 #botAudio 로 */
  track(stream) { this.stream = stream; this.wire(); }

  /** 주간 보고(briefing.js)가 읽는 동안 그 소리를 얼굴로 — guest = { stream, on(얼굴로 나는가) }, 다 읽으면 null. 그동안 앞단의 소리는 #botAudio 로.
   *  얼굴을 켜고 끌 때마다 on 을 부른다 — 얼굴이 없으면 보고가 스스로 스피커로 낸다 */
  host(guest) {
    if (guest === this.guest) return;
    this.guest?.on(false);
    this.guest = guest;
    this.face?.cut();
    return this.wire();
  }

  async wire() {
    const n = ++this.route, { face, guest } = this, stream = guest ? guest.stream : this.stream;
    if (guest) this.audio.muted = false;
    if (!face || !stream) { face?.detach(); this.audio.muted = false; guest?.on(false); return; }
    try {
      await face.attach(stream); // 브라우저가 소리를 아직 허락하지 않으면 여기서 기다린다 — 그동안은 #botAudio
      if (n !== this.route) return;
      if (guest) return guest.on(true);
      this.audio.muted = true;
      face.state("listening");
      if (this.speaking) face.speech(true, true);
    } catch (e) {
      if (n === this.route) this.fail("소리에 맞춰 입을 움직일 수 없어 얼굴을 껐어요.", e);
    }
  }

  bot(on) { // 앞단이 말하기 시작 · 끝
    if (!this.h.connected()) return; // 끊긴 뒤에 늦게 온 알림 — 쉬는 모습을 바꾸지 않는다
    this.speaking = on;
    if (!this.guest) this.face?.speech(on);
    $("ajHush").hidden = !(on && this.h.dictation.textOnly());
  }

  cut() { this.speaking = false; if (!this.guest) this.face?.cut(); $("ajHush").hidden = true; }

  thinking(on) { if (this.h.connected() && !this.speaking && !this.guest) this.face?.state(on ? "thinking" : "listening"); }

  gone() {
    this.stream = null;
    if (this.guest) { this.speaking = false; return; } // 보고가 얼굴을 쓰는 중 — 그대로 둔다
    this.route++; this.cut(); this.face?.detach(); this.face?.state("idle"); this.audio.muted = false;
  }

  /** 음성 입력에서 읽던 말을 멈춘다 — 녹음을 시작하거나 글을 보낼 때도 */
  hush() {
    if (!this.speaking) return;
    this.cut();
    fetch("api/persona/hush", { method: "POST", headers: this.h.headers() }).catch(() => {});
  }

  /** 앞단 알림 — 처리했으면 true */
  message(d) {
    if (d.type === "bot-cut") {
      this.cut();
      const t = document.querySelector(`#lines .line.bot[data-seq="${Number(d.seq)}"]:not(.replay) .text`);
      const heard = d.heard || "", all = t?.textContent || "";
      if (t && all.startsWith(heard)) {
        const rest = document.createElement("span");
        rest.className = "unheard";
        rest.title = "말하는 중에 끼어들어 소리로 듣지 못한 나머지 글";
        rest.textContent = all.slice(heard.length);
        t.replaceChildren(document.createTextNode(heard), rest);
      }
      return true;
    }
    if (d.type === "voice-fallback") {
      const next = d.next === "text" ? "답은 글로만 계속 보여 드려요. 소리 비용은 들지 않아요"
        : d.at_open ? "이번 대화는 처음부터 기존 목소리로 답해요. 소리 토큰 비용이 들어요"
        : "다음 답부터 기존 목소리로 답해요. 소리 토큰 비용이 다시 들어요";
      this.h.addLine("sys voice-fallback", `${d.why || VOICE_WHY.down} ${next}`);
      this.refresh();
      return true;
    }
    return false;
  }

  // ---- 얼굴 --------------------------------------------------------------------
  async setFace(on) {
    this.want = on;
    localStorage.setItem(FACE, on ? "1" : "0");
    if (this.busy) { this.box.hidden = !on; return this.render(); } // 불러오는 중에 ✕ — 칸을 바로 거두고, 다 받으면 버린다
    if (!on) { this.drop(); return this.render(); }
    if (this.face) return;
    this.busy = true;
    this.box.hidden = false;
    this.box.dataset.state = "loading";
    this.render();
    try {
      const probe = document.createElement("canvas").getContext("webgl2");
      if (!probe) throw Object.assign(new Error("webgl"), { why: "이 브라우저에서는 3D 얼굴을 보여 줄 수 없어요." });
      probe.getExtension("WEBGL_lose_context")?.loseContext();
      const { createFace, faceKit } = await import("./face/scene.js");
      const canvas = document.createElement("canvas");
      canvas.setAttribute("aria-hidden", "true");
      this.box.querySelector(".aj-view").replaceChildren(canvas);
      const face = await createFace(canvas, faceKit("api/persona/face/", this.h.headers), { log: !!window.__personaLog });
      canvas.addEventListener("webglcontextlost", () => { if (this.face === face) this.fail("얼굴이 움직이다 멈췄어요."); });
      this.busy = false;
      if (!this.want) { face.dispose(); this.drop(); return this.render(); }
      this.face = face;
      this.box.dataset.state = "ready";
      if (this.stream || this.guest) await this.wire();
      this.render();
    } catch (e) {
      this.busy = false;
      if (!this.want) { this.drop(); return this.render(); }
      this.fail(e.why || (e.asset ? "얼굴을 불러오지 못했어요. 다시 켜 주세요." : "얼굴을 켜지 못했어요. 다시 켜 주세요."), e);
    }
  }

  fail(why, e) {
    if (e) console.warn("[persona]", e);
    this.want = false; // 고른 것은 기억에 남겨 두고(다음에 다시 시도) 이번만 끈다
    this.drop();
    this.render();
    this.h.addLine("sys face-fail", `${why} 대화와 소리는 그대로 이어져요`);
  }

  drop() {
    const f = this.face;
    this.face = null;
    this.box.hidden = true;
    this.box.dataset.state = "off";
    this.box.querySelector(".aj-view").replaceChildren();
    this.route++;
    this.audio.muted = false; // 소리를 먼저 원래 길로
    this.guest?.on(false);
    if (f) { f.detach(); f.dispose(); }
  }
}
