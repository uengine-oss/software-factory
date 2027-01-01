// 영상 팝업 · 새 탭 열기 · 비용 칩 — 앞단이 보낸 것만 띄운다(주소 · 영상 ID 는 장부 · 도구 결과에서 앞단이 고른 것).
// - 영상: 「○○ 데모 영상 보여 줘」 → 유튜브 퍼가기(youtube-nocookie) 팝업 · 자동 재생 · 닫기 · 크게 보기.
//   (재생 중 마이크 막기 · 소리 줄이기는 넣지 않음)
// - 주소: 먼저 새 탭(window.open), 막히면 「열기」 단추가 있는 카드.
// - 데스크톱 앱(voice/desktop · desktop.js): 영상은 iframe 대신 앱의 보기로, 주소는 새 탭 대신 화면 안 「페이지」 칸으로.
// - 비용: 머리 오른쪽 칩 「이번 대화 $… · 오늘 $…」 → 누르면 자세히(토큰 종류별 · 분당 · 이번 달 · 추정 · 단가 확인 날짜). 원화 병기 없음.
//   방식별(음성 입력 · 실시간 대화 — dictation.js)로 오늘 · 이번 달을 나눠 보이고, 음성 입력의 받아쓰기는 이 맥(0원) 횟수로 보인다.
import { DesktopVideo, desk, openInPanel } from "./desktop.js";

const $ = (id) => document.getElementById(id);
const YT_ID = /^[A-Za-z0-9_-]{2,32}$/;

export function videoSrc(id) {
  if (!YT_ID.test(String(id || ""))) return null;
  // enablejsapi · origin — 재생 시점을 postMessage 로 받는다(영상 검토 review.js · 12-19)
  return `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&rel=0&playsinline=1&modestbranding=1&enablejsapi=1&origin=${encodeURIComponent(location.origin)}`;
}

// ---- 영상 팝업 ------------------------------------------------------------------
export class VideoDialog {
  constructor() {
    this.root = $("videoDlg");
    this.frame = $("videoFrame");
    this.title = $("videoTitle");
    this.shown = [];
    this.onClose = null; // 영상 검토(review.js) — 닫힐 때 열린 장면을 닫음
    this.closed = []; // 닫힌 뒤 알릴 곳(주간 보고 — 보던 장면으로)
    this.desk = desk ? new DesktopVideo(this.frame) : null; // 데스크톱 앱 — iframe 자리에 앱의 보기
    $("videoClose").addEventListener("click", () => this.close());
    $("videoBig").addEventListener("click", () => this.toggleBig());
    this.root.addEventListener("click", (e) => { if (e.target === this.root) this.close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !this.root.hidden) this.close(); });
    window.__media = this;
  }

  open(d) {
    const src = videoSrc(d.id);
    if (!src) return false;
    this.title.textContent = [d.label, d.title || d.key].filter(Boolean).join(" · ");
    this.root.hidden = false;
    if (this.desk) this.desk.open(d.id);
    else this.frame.src = src;
    this.root.classList.remove("big");
    $("videoBig").textContent = "크게";
    this.shown.push({ id: d.id, at: performance.now() });
    return true;
  }

  close() {
    const was = !this.root.hidden;
    if (this.onClose && was) this.onClose();
    if (this.desk) this.desk.close();
    this.frame.src = "about:blank"; // 소리까지 멈춤
    this.root.hidden = true;
    if (was) this.closed.forEach((f) => f());
  }

  toggleBig() {
    const big = this.root.classList.toggle("big");
    $("videoBig").textContent = big ? "작게" : "크게";
  }
}

// ---- 새 탭으로 열기(막히면 카드) -------------------------------------------------------
export function openLink(d, addCard) {
  let url;
  try {
    url = new URL(d.url);
  } catch {
    return "bad";
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") return "bad";
  if (desk) { // 데스크톱 앱 — 화면 안 「페이지」 칸(앱의 보기)
    openInPanel(url.href, d.label || "").then((ok) => addCard(url.href, d.label || "", ok ? "panel" : false));
    return "panel";
  }
  let w = null;
  try {
    w = window.open(url.href, "_blank", "noopener,noreferrer");
  } catch {
    w = null;
  }
  // noopener 면 열려도 null 을 돌려주는 브라우저가 있어, 카드는 늘 남긴다(열렸으면 「다시 열기」)
  addCard(url.href, d.label || "", !!w);
  return w ? "tab" : "card";
}

// ---- 비용 칩 ----------------------------------------------------------------------
export function money(v) {
  const x = Number(v) || 0;
  if (x === 0) return "$0";
  if (x < 0.1) return "$" + x.toFixed(3);
  if (x < 100) return "$" + x.toFixed(2);
  return "$" + Math.round(x).toLocaleString("en-US");
}

export class CostChip {
  constructor() {
    this.chip = $("costChip");
    this.pop = $("costPop");
    this.last = null;
    this.chip.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = this.pop.hidden;
      this.pop.hidden = !open;
      if (open && $("infoPop")) $("infoPop").hidden = true; // 두 작은 창이 겹치지 않게
      this.chip.setAttribute("aria-expanded", String(open));
    });
    document.addEventListener("click", (e) => {
      if (!this.pop.hidden && !this.pop.contains(e.target) && e.target !== this.chip) {
        this.pop.hidden = true;
        this.chip.setAttribute("aria-expanded", "false");
      }
    });
    window.__cost = this;
  }

  update(u) {
    this.last = u;
    this.chip.hidden = false;
    $("costSession").textContent = money(u.session_usd);
    $("costToday").textContent = money(u.today_usd);
    $("costShort").textContent = money(u.session_usd);
    const t = u.tokens || {};
    const n = (x) => (Number(x) || 0).toLocaleString("ko-KR");
    $("costRows").innerHTML = "";
    const dict = u.mode === "dictation";
    this.chip.dataset.mode = u.mode || "";
    const bm = u.by_mode || null;
    const rows = [
      ["이번 대화" + (u.mode ? ` · ${dict ? "음성 입력" : "실시간 대화"}` : ""), money(u.session_usd) + (u.minutes ? ` · ${u.minutes.toFixed(1)}분` : "")],
      ["분당 · 10분당", u.per_minute_usd != null ? `${money(u.per_minute_usd)} · ${money(u.per_10min_usd)}` : "—"],
      ["오늘", money(u.today_usd)],
      ["이번 달", money(u.month_usd)],
      // 방식별 — 음성 입력은 받아쓰기가 이 맥이라 0원, 엔진 글 토큰만
      ...(bm ? [
        ["음성 입력 · 오늘", `${money(bm.dictation?.today_usd)} · 받아쓰기 ${n(bm.dictation?.today_stt)}회 0원`],
        ["실시간 대화 · 오늘", money(bm.realtime?.today_usd)],
        ["이번 달 입력 · 대화", `${money(bm.dictation?.month_usd)} · ${money(bm.realtime?.month_usd)}`],
      ] : []),
      // 음성 입력은 리얼타임 엔진을 쓰지 않는다(글을 작업 채팅으로 바로) — 엔진 차례 0 · 0원
      ...(dict ? [["엔진(리얼타임)", `쓰지 않음 · ${n(u.responses)}차례 · $0`]] : [
        ["소리 입력 · 출력", `${n(t.audio_in)} · ${n(t.audio_out)} 토큰`],
        ["글 입력 · 출력", `${n(t.text_in)} · ${n(t.text_out)} 토큰`],
        ...(t.image_in ? [["그림 입력", `${n(t.image_in)} 토큰${u.image_usd != null ? ` · ${money(u.image_usd)}` : ""}`]] : []),
        ...(u.reads ? [["그림 속 글 읽기", `${n(u.reads)}회 · ${money(u.read_usd)}`]] : []),
        ["캐시된 입력", `${n(t.cached_in)} 토큰`],
      ]),
      dict ? ["받아쓰기", `이 맥 ${n(u.local_stt?.session)}회 · 0원`] : ["받아쓰기", `${(Number(u.transcribe_min) || 0).toFixed(2)}분`],
      // 가상 직원 목소리 — 이 맥이 만든 소리 길이(0원)
      ...(u.local_tts?.session_secs ? [["가상 직원 목소리", `이 맥 ${n(Math.round(u.local_tts.session_secs))}초 · 0원`]] : []),
    ];
    for (const [k, v] of rows) {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.textContent = k;
      const td = document.createElement("td");
      td.textContent = v;
      tr.append(th, td);
      if (k.includes(" · 오늘") || k.startsWith("이번 달 입력")) tr.className = "by-mode";
      $("costRows").appendChild(tr);
    }
    if (dict) {
      $("costNote").textContent = "음성 입력 — 리얼타임 엔진을 쓰지 않아 엔진 비용 0 · 받아쓰기도 이 맥(0원). 실시간 대화로 바꾸면 비용이 들어요";
      return;
    }
    $("costNote").textContent = `추정 — 실제 청구와 다를 수 있음 · ${u.model || ""} · 단가 확인 ${u.price_checked || "-"}(OpenAI 가격표)` +
      (u.priced === false ? " · 이 모델의 단가가 없어 0 으로 셈" : "");
  }
}
