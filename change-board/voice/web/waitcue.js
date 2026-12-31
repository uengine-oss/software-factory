// 도구를 찾는 동안의 신호(12-20 voice-front-tool-wait-cue) — 「찾는 중」 표시(입력 줄 근처 · 무대 머리) + 짧은 효과음.
// 앞단이 보내는 {"type":"wait","on":true|false,"label":…,"first":…,"sound":…} 를 받아 그린다(front.py · waitcue.py).
// 표시: 엔진이 도구를 부른 때부터 답 소리 · 답 글이 시작될 때까지(여러 도구가 이어지면 이름표만 바뀜). 오류 · 끊김 · 45초 뒤에도 거둔다.
// 효과음: 앞단이 알릴 때 한 번(말 끝 뒤 시간 안에 답이 없을 때, 또는 그 전에 도구 호출이 오면 그때). 실시간 대화에서만 · 영상 팝업(영상 검토 포함)이 열려 있으면 안 냄 ·
//   정보 메뉴의 끄기 설정(localStorage) · 아주 작은 부드러운 한 음(WebAudio — 파일 · 외부 소리 없음). 마이크로 되돌아 들어가지 않게 아주 작게 낸다.
const $ = (id) => document.getElementById(id);
const KEY = "voice.waitcue.sound";
const MAX_MS = 45000;

// 효과음 한 음 — 0.3초 · 부드러운 사인파(앞 25ms 올림 · 지수로 줄임) · 봉우리 0.05(약 -26 dBFS)
export const EARCON = { freq: 587.33, secs: 0.3, peak: 0.05, attack: 0.025 };

export function earconParams() {
  return { ...EARCON };
}

export class WaitCue {
  constructor({ realtime = () => true, mediaBusy = () => false } = {}) {
    this.realtime = realtime; // 실시간 대화인가(음성 입력이면 효과음 없음 — 표시만)
    this.mediaBusy = mediaBusy; // 영상 팝업 · 검토 중인가
    this.pills = [...document.querySelectorAll(".wait-cue")];
    this.on = false;
    this.timer = null;
    this.ctx = null;
    this.stats = { shows: 0, sounds: 0, silenced: [], lastLabel: "" };
    this.toggle = $("waitSound");
    this.soundOn = this.loadSound();
    if (this.toggle) {
      this.toggle.checked = this.soundOn;
      this.toggle.addEventListener("change", () => {
        this.soundOn = this.toggle.checked;
        try { localStorage.setItem(KEY, this.soundOn ? "1" : "0"); } catch { /* 저장 못 해도 이번 화면에서는 적용 */ }
      });
    }
    window.__waitcue = this;
  }

  loadSound() {
    try { return localStorage.getItem(KEY) !== "0"; } catch { return true; } // 기본 켬
  }

  // 앞단 알림 한 건
  message(d) {
    if (d.on) this.show(d);
    else this.hide(d.why || "answer");
  }

  show(d) {
    const label = d.label || "찾는 중";
    for (const p of this.pills) {
      p.querySelector(".wc-text").textContent = label;
      p.hidden = false;
    }
    document.querySelector(".app")?.classList.add("waiting");
    this.stats.lastLabel = label;
    if (!this.on) this.stats.shows += 1;
    this.on = true;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.hide("timeout"), MAX_MS);
    if (d.sound) this.earcon(); // 앞단이 「지금 낼 차례」라고 알릴 때만(말 끝 뒤 시간 안에 답이 없을 때 · 도구 호출이 먼저 오면 그때) — 실시간이 아니면 앞단이 알리지 않음
  }

  hide(why = "answer") {
    clearTimeout(this.timer);
    if (!this.on) return;
    this.on = false;
    for (const p of this.pills) p.hidden = true;
    document.querySelector(".app")?.classList.remove("waiting");
    this.stats.lastHide = why;
  }

  // ---- 효과음 ----
  earcon() {
    if (!this.realtime()) return this.stats.silenced.push("dictation");
    if (!this.soundOn) return this.stats.silenced.push("off");
    if (this.mediaBusy()) return this.stats.silenced.push("media");
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return this.stats.silenced.push("no-audio");
      this.ctx = this.ctx || new AC();
      if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
      const { freq, secs, peak, attack } = EARCON;
      const t = this.ctx.currentTime;
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.linearRampToValueAtTime(peak, t + attack);
      g.gain.exponentialRampToValueAtTime(0.0001, t + secs);
      osc.connect(g).connect(this.ctx.destination);
      osc.start(t);
      osc.stop(t + secs + 0.02);
      this.stats.sounds += 1;
    } catch {
      this.stats.silenced.push("error");
    }
  }
}
