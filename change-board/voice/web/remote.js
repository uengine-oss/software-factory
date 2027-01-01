// 외부 접속(ngrok · V-1219-07) — 정보 메뉴(i) 안 「외부 접속 열기 / 닫기」 · 머리 「외부 열림」 표시 · 소리 길 고르기.
// - 이 맥에서 연 화면: 열기 → 공개 링크 · QR · 링크 복사 · 남은 시간 · 닫기.
// - 외부 화면(휴대폰): 「외부 열림」 · 남은 시간 · 닫기만(열기는 이 맥에서만 — 서버도 막는다).
// - 소리: 외부 화면은 WebRTC(STUN)를 먼저 해 보고 정해진 시간 안에 안 붙으면 같은 공개 주소의 WebSocket 으로 보낸다(wsaudio.py).
//   ngrok(HTTP) 터널은 WebRTC 소리(UDP)를 나르지 못한다 — 직접 연결이 안 되는 망(휴대폰 데이터망 등)을 위한 길.
import { ProtobufFrameSerializer, SmallWebRTCTransport, WebSocketTransport } from "./vendor/pipecat.js";

const $ = (id) => document.getElementById(id);
const STATE_TEXT = { closed: "닫힘", opening: "여는 중…", open: "열림", closing: "닫는 중…" };
const REASON_TEXT = { idle: "아무 일이 없어 저절로 닫혔어요", "ngrok-exited": "ngrok 이 끝나 닫혔어요", remote: "외부 화면에서 닫았어요", shutdown: "앞단을 꺼서 닫혔어요" };

function minutesLeft(secs) {
  if (secs >= 60) return `${Math.ceil(secs / 60)}분`;
  return `${Math.max(0, Math.round(secs))}초`;
}

export class TunnelPanel {
  constructor({ headers }) {
    this.headers = headers;
    this.st = null;
    this.fetchedAt = 0;
    this.timer = null;
    $("tunnelBtn").addEventListener("click", () => this.toggle());
    $("tunnelCopy").addEventListener("click", () => this.copy());
    $("tunnelBadge").addEventListener("click", (e) => { e.stopPropagation(); $("infoBtn").click(); });
    setInterval(() => this.renderLeft(), 1000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) this.refresh(); });
    window.__tunnel = this; // 시험용(화면 상태 읽기)
  }

  get remote() { return !!this.st?.remote; }

  async refresh() {
    if (this.localOnly) { $("tunnelBox").hidden = true; return null; }
    let r;
    try {
      r = await fetch("api/tunnel", { headers: this.headers(), cache: "no-store" });
    } catch {
      return this.st;
    }
    if (r.ok) this.apply(await r.json());
    else this.schedule();
    return this.st;
  }

  apply(st) {
    this.st = st;
    this.fetchedAt = performance.now();
    this.render();
    this.schedule();
  }

  schedule() {
    clearTimeout(this.timer);
    const st = this.st?.state;
    // 바뀌는 중이면 곧 다시, 열려 있으면 10초(남은 시간 맞춤), 닫혀 있으면 30초
    this.timer = setTimeout(() => this.refresh(), st === "opening" || st === "closing" ? 1500 : st === "open" ? 10000 : 30000);
  }

  async toggle() {
    const st = this.st || {};
    const btn = $("tunnelBtn");
    btn.disabled = true;
    try {
      if (st.state === "open") {
        const r = await fetch("api/tunnel/close", { method: "POST", headers: this.headers() });
        const d = await r.json().catch(() => ({}));
        this.apply(r.ok ? d : { ...st, error: d.detail || `HTTP ${r.status}` });
      } else {
        this.apply({ ...st, state: "opening", error: null, closed_reason: null });
        const r = await fetch("api/tunnel/open", { method: "POST", headers: this.headers() });
        const d = await r.json().catch(() => ({}));
        this.apply(r.ok ? d : { ...st, state: "closed", error: d.detail || `HTTP ${r.status}` });
      }
    } catch (e) {
      this.apply({ ...st, error: "앞단에 닿지 않아요" });
    } finally {
      btn.disabled = false;
    }
  }

  async copy() {
    if (!this.st?.link) return;
    try {
      await navigator.clipboard.writeText(this.st.link);
      $("tunnelCopy").textContent = "복사했어요";
    } catch {
      $("tunnelCopy").textContent = "복사 못 함 — 주소를 길게 눌러 복사";
    }
    setTimeout(() => { $("tunnelCopy").textContent = "링크 복사"; }, 1800);
  }

  remaining() {
    if (this.st?.state !== "open" || typeof this.st.remaining !== "number") return null;
    return Math.max(0, this.st.remaining - (performance.now() - this.fetchedAt) / 1000);
  }

  render() {
    const st = this.st;
    if (!st) return;
    const open = st.state === "open";
    const local = !st.remote;
    $("tunnelBox").hidden = false;
    $("tunnelBadge").hidden = !(open || st.state === "closing");
    $("tunnelState").textContent = STATE_TEXT[st.state] || st.state;
    $("tunnelBox").dataset.state = st.state;
    const btn = $("tunnelBtn");
    btn.hidden = !(open || (local && st.can_open && st.state !== "closing"));
    btn.textContent = open ? "외부 접속 닫기" : st.state === "opening" ? "여는 중…" : "외부 접속 열기";
    btn.disabled = st.state === "opening" || st.state === "closing";
    btn.classList.toggle("danger", open);
    $("tunnelOpen").hidden = !(open && local && st.link);
    if (open && local && st.link) {
      $("tunnelQr").src = st.qr || "";
      $("tunnelUrl").textContent = st.url || "";
      $("tunnelUrl").title = st.url || "";
    }
    let note = "";
    if (st.error) note = st.error;
    else if (!open && st.closed_reason && REASON_TEXT[st.closed_reason]) note = REASON_TEXT[st.closed_reason];
    else if (local && !open && !st.can_open) note = "ngrok 이 설치돼 있지 않아요.";
    else if (local && st.state === "closed") note = `휴대폰 등에서 잠깐 쓸 수 있게 공개 주소를 엽니다. 열 때마다 새 키 · 아무 일 없으면 ${minutesLeft(st.idle_minutes * 60)} 뒤 닫힘.`;
    else if (st.state === "opening") note = "ngrok 을 켜고 공개 주소로 닿는지 확인하고 있어요(보통 몇 초).";
    $("tunnelNote").textContent = note;
    $("tunnelNote").classList.toggle("err", !!st.error);
    $("tunnelDelegate").hidden = !(open && st.allow_delegate === false);
    this.renderLeft();
  }

  renderLeft() {
    const left = this.remaining();
    const text = left === null ? "" : `아무 일 없으면 ${minutesLeft(left)} 뒤 닫혀요`;
    $("tunnelLeft").textContent = text;
    $("tunnelLeft").hidden = left === null;
    $("tunnelBadge").title = text || "외부 접속 열림";
  }
}

const LINK_WAIT = 20000; // 연결 하나에 주는 시간(밀리초)
function withTimeout(p, ms) {
  let t;
  return Promise.race([p, new Promise((_, rej) => { t = setTimeout(() => rej(new Error("시간 초과")), ms); })])
    .finally(() => clearTimeout(t));
}

// tv = 저널 TV 모드에서 묻는 연결이면 그 화면의 번호(tvtalk.js) — 서버가 맞는 물음이 없으면 열지 않는다.
// 소리 길 고르기. makeClient(transport) 는 콜백을 단 PipecatClient 를 만든다. 주소 ?transport=ws|webrtc 는 시험 · 진단용.
export async function connectVoice({ makeClient, headers, tunnel, tv = "" }) {
  const st = tunnel.st || (await tunnel.refresh()) || {};
  const remote = !!st.remote;
  const force = new URLSearchParams(location.search).get("transport");
  if (force !== "ws") {
    const client = makeClient(new SmallWebRTCTransport(remote ? { iceServers: st.ice || [] } : {}));
    const started = performance.now();
    try {
      const p = client.connect({ webrtcRequestParams: { endpoint: new URL("api/offer" + (tv ? "?tv=" + encodeURIComponent(tv) : ""), location.href).toString(), headers: headers() } });
      await withTimeout(p, remote && force !== "webrtc" ? (st.webrtc_wait || 8) * 1000 : LINK_WAIT); // 끝내 답이 없는 연결을 붙들고 있지 않는다
      return { client, via: "webrtc", ms: Math.round(performance.now() - started), remote };
    } catch (e) {
      try { await withTimeout(client.disconnect(), 3000); } catch {}
      if (!remote || force === "webrtc") throw e;
    }
  }
  const r = await fetch("api/ws-ticket", { method: "POST", headers: headers() });
  if (!r.ok) throw new Error(`소리 길을 열지 못했어요(HTTP ${r.status})`);
  const { ticket } = await r.json();
  const ws = new URL("api/ws", location.href);
  ws.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  ws.search = "?t=" + encodeURIComponent(ticket) + (tv ? "&tv=" + encodeURIComponent(tv) : "");
  const started = performance.now();
  const client = makeClient(new WebSocketTransport({ serializer: new ProtobufFrameSerializer(), recorderSampleRate: 16000, playerSampleRate: 24000 }));
  try {
    await withTimeout(client.connect({ wsUrl: ws.toString() }), LINK_WAIT);
  } catch (e) {
    try { await withTimeout(client.disconnect(), 3000); } catch {}
    throw e;
  }
  return { client, via: "websocket", ms: Math.round(performance.now() - started), remote };
}
