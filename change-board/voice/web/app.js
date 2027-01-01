import { attachments } from "./attachments.js";
// AI CTO 와 대화하기 — PWA 한 쪽. Pipecat JS 클라이언트(SmallWebRTC)로 이 맥의 음성 앞단에 붙는다.
// 접속 키: 주소의 #k=… 를 처음 한 번 읽어 이 브라우저(localStorage)에 두고 주소에서 지운다.
// tailnet 신원은 tailscale serve 가 머리글로 붙이므로 페이지가 따로 하는 일은 없다.
import { PipecatClient, RTVIEvent } from "./vendor/pipecat.js";
import { WaitCue } from "./waitcue.js"; // 도구를 찾는 동안 「찾는 중」 표시 · 짧은 효과음(12-20)
import { TranscriptBubbles, redrawAll, renderMarkdown, setWideHandler } from "./render.js";
import { Stage } from "./stage.js";
import { CostChip, VideoDialog, openLink } from "./media.js";
import { Review } from "./review.js";
import { desk, openInPanel } from "./desktop.js";
import { TunnelPanel, connectVoice } from "./remote.js";
import { Dictation } from "./dictation.js";
import { DiscussionCards, ReadbackCards, sourcesLine } from "./talkcards.js"; // 되읽기 · 논의 기록 카드 · 답의 출처(12-27)
import { Persona } from "./persona.js"; // 가상 직원 얼굴 · 목소리(이 맥 화면만)
import { StageMarks } from "./marks.js"; // 왼편에 띄운 것 위에 판서
import { Pictures } from "./pictures.js"; // 크게 띄운 그림을 AI CTO 도 보게
import { TvTalk } from "./tvtalk.js"; // 저널 TV 모드 — 창 가득 넓히기 · 그 화면에서 묻기
import { ScreenReport } from "./screenreport.js"; // 지금 화면에 떠 있는 것을 앞단에

const $ = (id) => document.getElementById(id);
const DEBUG = new URLSearchParams(location.search).has("debug");
const debug = (...a) => { if (DEBUG) console.log("[voice]", ...a.map((x) => JSON.stringify(x))); };
const KEY = "voice-key";
const THEME = "voice-theme";

// ---- 밤 테마 ---------------------------------------------------------------
function applyTheme() {
  const saved = localStorage.getItem(THEME);
  const dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}
applyTheme();
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);
$("theme").addEventListener("click", () => {
  const now = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem(THEME, now);
  applyTheme();
  redrawAll($("lines")); // 그림을 새 테마로
  stage.redraw();
});

// ---- 접속 키 ---------------------------------------------------------------
// 주소의 #k=… 를 읽어 두고 주소에서 지운다. 이미 열린 화면에 새 키 링크를 열면 # 만 바뀌어 다시 읽히지 않으므로 hashchange 도 본다
// (외부 접속은 열 때마다 새 키 — Robo 노트 앱 원격 접속에서 겪은 함정).
function takeKeyFromHash() {
  const k = new URLSearchParams(location.hash.slice(1)).get("k");
  if (!k) return false;
  localStorage.setItem(KEY, k);
  history.replaceState(null, "", location.pathname + location.search);
  return true;
}
takeKeyFromHash();
window.addEventListener("hashchange", () => { if (takeKeyFromHash()) whoami(); });
const key = () => localStorage.getItem(KEY) || "";
// ngrok 무료판 첫 방문 경고 화면은 페이지에만 — 화면이 부르는 요청은 이 머리글로 건너뛴다(로컬에서는 쓰이지 않음)
const headers = () => new Headers({ "X-Voice-Local": "1", "X-Voice-Key": key(), "ngrok-skip-browser-warning": "1" });

$("keyForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("keyInput").value.trim();
  if (!v) return;
  localStorage.setItem(KEY, v);
  $("keyInput").value = "";
  whoami();
});

const showEngine = (d) => { $("engine").textContent = d.codexOnly ? "Codex · 작업 채팅에 직접 전달" : d.engine === "none" ? "실시간 대화는 쓸 수 없어요. 글과 음성 입력은 작업 채팅으로 보내요." : `${d.engine} · ${d.model} · 목소리 ${d.voice}`; };

async function whoami() {
  let r;
  try {
    r = await fetch("api/whoami", { headers: headers(), cache: "no-store" });
  } catch {
    $("who").textContent = "앞단에 닿지 않아요";
    setState("error", "앞단에 닿지 않아요");
    return false;
  }
  if (r.status === 401) return showGate(key() ? "접속 키가 맞지 않아요." : "");
  if (r.status === 403) return showGate("이 tailnet 계정은 허용 목록에 없어요.");
  if (r.status === 503) return showGate("앞단에 접속 키가 설정되지 않았어요.");
  const d = await r.json();
  $("keyGate").hidden = true;
  $("talk").disabled = false;
  $("who").textContent = d.localOnly ? "이 맥 전용" : { "access-key": "접속 키로 들어옴", "remote-key": "외부 접속 키로 들어옴" }[d.who] || d.who;
  showEngine(d);
  marks.drive = d.reviewDrive !== false;
  mediaQuestion.enable(d.localOnly);
  tunnel.localOnly = d.localOnly;
  tunnel.refresh(); // 외부 접속 상태(이 맥: 열기 단추 · 외부 화면: 「외부 열림」)
  await dictation.refresh(); // 방식(음성 입력 · 실시간 대화) — 사람마다 기억한 것
  persona.enable(!!d.persona); // 얼굴 · 목소리 고르기 — 이 맥에 차려져 있을 때만
  panel.refresh(); // 늘 보이는 칸반(boardpanel.js) — 접속 키를 확인한 뒤 읽음
  if (!$("lines").children.length) await loadHistory();
  if ((d.codexOnly || (d.directInbox && dictation.mode === "dictation")) && d.queued && !d.session) dictation.ensure();
  return true;
}

// ---- 대화 이어 붙이기(V-1219-08) — 새로 고침 · 다시 연결해도 앞 대화를 다시 그린다 ------------------------------
// 서버가 사람마다 남긴 기록(GET /api/history — 보관 시간 안)을 받아 말풍선 · 카드 · 그림 설명을 그대로 다시 그린다.
// 무대는 열지 않고 마지막 그림을 「그림 다시 열기」로 둔다. 엔진은 새 연결 지시문에 앞 대화 요약을 받는다(서버).
async function loadHistory() {
  let d;
  try {
    const r = await fetch("api/history", { headers: headers(), cache: "no-store" });
    if (!r.ok) return;
    d = await r.json();
  } catch {
    return;
  }
  const items = d.items || [];
  $("histNote").textContent = d.hours > 0 ? `대화는 연결이 끊겨도 이어져요(마지막 말 뒤 ${d.hours}시간까지)` : "대화를 남기지 않아요";
  if (!items.length) return;
  const drawn = [];
  for (const it of items) {
    const li = replayItem(it);
    if (li && li.rendered) drawn.push(li.rendered);
  }
  const last = items[items.length - 1].at;
  const hhmm = last ? new Date(last * 1000).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" }) : "";
  const mark = addLine("sys history-mark", `앞 대화${hhmm ? ` · ${hhmm}까지` : ""} — 이어서 말하면 AI CTO 가 앞 대화를 기억해요`);
  await Promise.allSettled(drawn); // 카드 · 그림을 다 그린 뒤 맨 아래(표시 줄 — 「그림 다시 열기」 아래 여백까지)로
  const log = mark.closest(".log");
  if (log) log.scrollTop = log.scrollHeight;
  else mark.scrollIntoView({ block: "end" });
}

function replayItem(it) {
  const t = it.type;
  if (it.hush) briefing.veil(it);
  if (t === "handed") return null; // 다른 곳에 물은 자리 — 앞단만 씀
  if (t === "handoff" && it.media) return receipt("질문 " + it.id, false, "첨부 질문을 저장했어요");
  if (t === "handoff") return receipt(`접수 ${it.id}`, false, "작업 채팅에 넘겼어요");
  if (t === "user") return addLine("me replay", it.text, it.via === "text" ? "나 · 글" : "나");
  if (t === "bot") { const li = addLine("bot replay", it.text, NAME); sourcesLine(li, it.sources); return li; }
  if (t === "discussion") return discussionCards.show(it, { replay: true });
  if (t === "doc") return addRich("doc replay", NAME + " · 화면에 띄움", it.title, it.md, "", { passive: true });
  if (t === "board") return boardLine(addLine, stage, it, { passive: true, name: NAME }); // 보드 보기 — 무대는 열지 않고 「그림 다시 열기」만
  if (t === "context") return panel.setContext(it); // 대화 맥락(칸반에서 고른 change) — 칩 · 고른 카드
  if (t === "notice") {
    return addRich("notice replay", noticeLabel(it), "", it.md, it.text, { passive: true });
  } else if (t === "asked") {
    askedChip(it);
  } else if (t === "plan") {
    const li = explainBubble(it);
    li.classList.add("replay");
    if (it.src) stage.offer(it.src, it.diagram_title || it.title, { passive: true });
  } else if (t === "receipt") receipt(`접수 ${it.id}`, false, "작업 목록에 넣었어요");
  else if (t === "open") linkCard(it.url, it.label, null);
  else if (t === "video") addLine("sys", `앞 대화에서 튼 영상 — ${[it.label, it.title || it.key].filter(Boolean).join(" · ")}`);
  else if (t === "review-moment") review.onMoment(it); // 영상 검토 장면 카드(같은 장면은 마지막 상태로)
}

// 「이 대화 지우기」 — 두 번 눌러야 지운다(서버 기록 · 연결 중이면 엔진 문맥도)
let clearArmed = null;
$("clearHistory").addEventListener("click", async (e) => {
  e.stopPropagation();
  const b = $("clearHistory");
  if (!clearArmed) {
    b.classList.add("armed");
    b.textContent = "한 번 더 누르면 지워요";
    clearArmed = setTimeout(() => { clearArmed = null; b.classList.remove("armed"); b.textContent = "이 대화 지우기"; }, 3000);
    return;
  }
  clearTimeout(clearArmed);
  clearArmed = null;
  b.classList.remove("armed");
  b.textContent = "이 대화 지우기";
  try {
    await fetch("api/history", { method: "DELETE", headers: headers() });
  } catch {}
  $("lines").innerHTML = "";
  explains.clear();
  readbackCards.drop();
  lastBot = null;
  stage.reset();
  panel.setContext(null, { passive: true }); // 대화 맥락도 지워짐(기록과 함께)
  document.querySelector(".app").classList.remove("has-lines");
  addLine("sys", "대화를 지웠어요 — AI CTO 도 앞 대화를 잊어요");
});

function showGate(msg) {
  $("keyGate").hidden = false;
  $("talk").disabled = true;
  $("who").textContent = "접속 키 필요";
  $("keyErr").hidden = !msg;
  $("keyErr").textContent = msg;
  return false;
}

// ---- 대화 줄 ---------------------------------------------------------------

function addLine(cls, text, meta) {
  const li = document.createElement("li");
  li.className = `line ${cls}`;
  if (meta) {
    const s = document.createElement("span");
    s.className = "meta";
    s.textContent = meta;
    li.appendChild(s);
  }
  const t = document.createElement("span");
  t.className = "text";
  t.textContent = text;
  li.appendChild(t);
  $("lines").appendChild(li);
  document.querySelector(".app").classList.add("has-lines");
  li.scrollIntoView({ block: "end", behavior: "smooth" });
  return li;
}

// 화면 본문(마크다운 · Mermaid) 말풍선. kind: doc(도구가 띄운 원문) · notice(오케스트레이터 알림).
// passive: 앞 대화를 다시 그릴 때 — 무대를 열지 않고 「그림 다시 열기」만
function addRich(cls, meta, title, md, spoken, { passive = false } = {}) {
  const li = addLine(cls, "", meta);
  li.querySelector(".text").remove();
  if (title) {
    const h = document.createElement("div");
    h.className = "doc-title";
    h.textContent = title;
    li.appendChild(h);
  }
  if (spoken) {
    const t = document.createElement("div");
    t.className = "text";
    t.textContent = spoken;
    li.appendChild(t);
  }
  if (md) {
    const body = document.createElement("div");
    body.className = "md-body";
    li.appendChild(body);
    // 그림이 든 답 — 말풍선을 그리는 것과 함께 곧바로 그림 무대에 크게(저절로 열기가 켜져 있으면). 여러 그림이면 첫 그림.
    const m = md.match(/^```[ \t]*mermaid[ \t]*\n([\s\S]*?)^```/m);
    if (m) stage.offer(m[1], title || (spoken ? spoken.slice(0, 60) : "그림"), { passive });
    li.rendered = renderMarkdown(body, md).then(() => { if (!passive) li.scrollIntoView({ block: "end" }); });
  }
  return li;
}

// ---- 그림 무대 · 실시간 포커스 -----------------------------------------------------
// 무대는 보드 보기도 띄운다(boardview.js — 원문이 board:… 이면 대시보드 화면을 그대로 끼움). 끼운 화면의 읽기 · 보내기는 dashHost 가 대신 한다
import { boardLine } from "./boardview.js";
import { BriefStage, Briefing } from "./briefing.js"; // 주간 보고 — 무대에 장면 한 종류를 더한 것
import { DashHost } from "./dashframe.js";
// o.auto: 저절로 다시 읽기(1분마다) — 외부 접속의 「일」로 세지 않게 머리글을 붙임
const fetchJson = async (path, o = {}) => { const h = headers(); if (o.auto) h.set("X-Voice-Auto", "1"); return (await fetch(path, { headers: h, cache: "no-store" })).json(); };
const postJson = async (path, body, o = {}) => { const h = headers(); h.set("Content-Type", "application/json"); if (o.auto) h.set("X-Voice-Auto", "1"); return (await fetch(path, { method: "POST", headers: h, body: JSON.stringify(body) })).json(); };
const tvTalk = new TvTalk({ headers, postJson, hangUp: () => hangUp(), connected: () => !!client,
  // 주간 보고가 빌린 대화를 돌려주거나 음성 입력의 연결이 열리는 중이면 그 뒤에 — 늦게 끝난 것이 이 연결을 끊거나 겹치지 않게
  connect: async () => { await Promise.allSettled([dictation.lending, dictation._conn]); if (tvTalk.on) await connect(true); },
  cover: () => briefing.cover(),
  sendText: (t) => client.sendText(t, { run_immediately: true, audio_response: true }), rest: (was) => { if (was && dictation.textOnly()) dictation.ensure(); }, note: (t) => { if (t) addLine("sys engine-end", t); } });
// 보드 카드에서 연 영상 — 팝업을 먼저 띄우고, 검토 묶음을 받아 「판서」를 켠다(엔진의 show_video 와 같은 검토). 못 받으면 영상만 본다
async function boardVideo(d) {
  if (!video.open(d)) return;
  review.onVideo(d);
  const n = video.shown.length;
  try {
    const r = await postJson("/api/review/video", { key: d.key, id: d.id });
    if (r.review && video.shown.length === n && !video.root.hidden) review.onVideo({ ...d, review: r.review });
  } catch (e) {
    console.warn("검토 묶음", e);
  }
}
const dashHost = new DashHost({ fetchJson, postJson, onVideo: (d) => boardVideo(d), tv: (frameOf) => tvTalk.host(frameOf, () => !!dictation.info?.dictation?.stt?.available) });
const stage = new BriefStage({
  app: document.querySelector(".app"),
  // 그림의 노드를 누르면 「이 부분 설명해 줘」(연결돼 있을 때)
  onAsk: (hit) => {
    const ask = `그림의 「${hit.label || hit.id}」 부분 설명해 줘`;
    if (dictation.textOnly()) { dictation.sendRaw(ask, "text"); return; } // 음성 입력 — 엔진 없이 작업 채팅으로(답은 say --steps)
    if (!client || briefing.keeps()) return;
    client.sendText(ask, { run_immediately: true, audio_response: true });
  },
  onChange: () => { briefing.guard(); screen.changed(); pictures.stageChanged(); marks.stageChanged(); }, // 무대를 열고 닫음 — 지금 화면
  onDrawn: () => { briefing.guard(); screen.changed(); marks.stageChanged(); }, // 다른 그림 · 보드로 바뀜 · 끼운 보드에서 옮겨 다님
  host: dashHost,
});
setWideHandler((fig) => {
  const li = fig.closest(".line");
  const title = li?.querySelector(".doc-title")?.textContent || li?.querySelector(".text")?.textContent || "그림";
  stage.offer(fig.dataset.src, title, { force: true });
});

// 영상 팝업 · 새 탭 · 비용 칩(media.js)
const video = new VideoDialog();
// 영상 검토 — 팝업 영상 위 판서 · 시점 · 검토 장면 카드(review.js)
const review = new Review({ video, headers, addLine: (cls, text, meta) => addLine(cls, text, meta), name: "AI CTO",
  renew: async (d) => (await postJson("/api/review/video", { key: d.key, id: d.id })).review,
  onKept: (m) => { marks.kept = { ...m, at: performance.now() }; } });
const cost = new CostChip();
function linkCard(url, label, opened) {
  const li = addLine("bot link", "", NAME + " · 페이지");
  li.querySelector(".text").remove();
  const t = document.createElement("div");
  t.className = "text";
  let host = url;
  try { host = new URL(url).host; } catch {}
  t.textContent = (label ? label + " — " : "") + host
    + (opened === null ? " · 앞 대화에서 연 페이지" : opened === "panel" ? " · 화면 안 「페이지」 칸에 띄웠어요"
      : opened ? " · 새 탭으로 열었어요" : desk ? " · 열지 못했어요" : " · 팝업이 막혀 여기서 열어 주세요");
  const a = document.createElement("a");
  a.className = "open-btn";
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.textContent = opened ? "다시 열기" : "열기";
  // 데스크톱 앱 — 「페이지」 칸으로 다시 연다(새 탭 대신)
  if (desk) a.addEventListener("click", (e) => { e.preventDefault(); openInPanel(url, label); });
  li.append(t, a);
  li.dataset.url = url;
  li.dataset.opened = opened === "panel" ? "panel" : opened ? "tab" : "card";
}

// 그림 설명 말풍선 하나 — 단계마다 한 줄, 지금 말하는 단계를 진하게
const explains = new Map(); // plan id → li
function explainBubble(d) {
  explains.forEach((x) => x.querySelectorAll(".steps li.now").forEach((y) => y.classList.remove("now"))); // 앞 설명의 「지금 단계」
  const li = addLine("bot explain", "", NAME + " · 그림 설명");
  li.querySelector(".text").remove();
  li.dataset.plan = d.id;
  if (d.title) {
    const h = document.createElement("div");
    h.className = "doc-title";
    h.textContent = d.title;
    li.appendChild(h);
  }
  const ol = document.createElement("ol");
  ol.className = "steps";
  (d.steps || []).forEach((s, i) => {
    const x = document.createElement("li");
    const b = document.createElement("b");
    b.textContent = `${i + 1}`;
    x.append(b, document.createTextNode(s.say));
    ol.appendChild(x);
  });
  li.appendChild(ol);
  sourcesLine(li, d.origin ? [d.origin] : []);
  explains.set(d.id, li);
  return li;
}
function explainStep(planId, i) {
  const li = explains.get(planId);
  if (!li) return;
  li.querySelectorAll(".steps li").forEach((x, j) => x.classList.toggle("now", j === i));
}

// 엔진 말 — 같은 응답(seq)이면 마지막 말풍선에 이어 붙인다
let lastBot = null;
function botLine(text, seq) {
  const last = $("lines").lastElementChild;
  if (lastBot && last === lastBot && seq !== undefined && lastBot.dataset.seq === String(seq)) {
    const t = lastBot.querySelector(".text");
    t.textContent = (t.textContent + " " + text).trim();
    return lastBot;
  }
  lastBot = addLine("bot", text, NAME);
  if (seq !== undefined) lastBot.dataset.seq = String(seq);
  return lastBot;
}

const NAME = "AI CTO";
const bubbles = new TranscriptBubbles((cls, text, meta) => addLine(cls, text, meta));
window.__voiceUI = { bubbles, botLine, addRich, stage, review }; // 시험용(화면 그리기만 — 서버와 상관없음)

function receipt(text, warn, note, cls = "") {
  const li = addLine("sys", note || "");
  const c = document.createElement("span");
  c.className = "receipt" + (warn ? " warn" : "") + (cls ? " " + cls : "");
  c.textContent = text;
  li.prepend(c);
}

// (12-20) 작업 채팅에 넘긴 질문 — 「접수」 칩이 아니라 번호만 작게(질문은 일 맡기기가 아님)
function askedChip(d) {
  receipt(d.id || "", false, d.want === "diagram" ? "작업 채팅에 그려 달라고 했어요" : "작업 채팅에 물어봤어요", "ask");
}

// 작업 채팅의 알림 카드 이름표 — 물어본 것의 답(asked)이면 번호만, 맡긴 일의 소식이면 「접수 V-…」
function noticeLabel(d) {
  const ref = d.ref ? (d.asked ? ` · ${d.ref}` : ` · 접수 ${d.ref}`) : "";
  return "작업 채팅에서 확인" + ref + (d.urgent ? " · 급함" : "");
}

// ---- 늘 보이는 칸반 · 대화 맥락(boardpanel.js) — PC 는 칸반 + 대화 나란히, 휴대폰은 「보드 · 대화」 탭 ------------------------
import { BoardPanel } from "./boardpanel.js";
const panel = new BoardPanel({ app: document.querySelector(".app"), deps: { host: dashHost, fetchJson, postJson, onMoved: () => screen.changed(),
  onBrief: () => briefing.open() } });
const readbackCards = new ReadbackCards({ addLine, bar: $("rbBar"), name: NAME });
// 주간 보고(briefing.js) — 무대에서 넘겨 보고, 보며 하는 말로도 넘긴다
const briefing = new Briefing({ stage, deps: { headers, fetchJson, postJson, video, addLine, openLink: (d) => openLink(d, linkCard), setTab: (t) => panel.setTab(t),
  sendRaw: (text, via, at) => (dictation.textOnly() ? dictation.sendRaw(text, via, { quiet: true, at }) : client ? (client.sendText(text, { run_immediately: true, audio_response: true }), true) : false),
  onChange: () => screen.changed(), persona: () => persona,
  // 읽는 이 · 보다가 묻기 — 실시간 대화가 켜져 있으면 그 목소리로 읽고, 음성 입력 방식이면 묻는 동안만 빌려 켠다(dictation.lend)
  live: () => !!client && !connecting && !tvTalk.on && !dictation.textOnly(), canTalk: () => dictation.modes.includes("realtime") && !dictation.info?.codexOnly,
  talk: async (on) => {
    if (!(await dictation.lend(on))) return false;
    if (!on) return true;
    if (!(await dictation.ensure()) || !dictation.wants) return false; // 여는 사이 돌려줌
    return (await screen.tell()) && !!client; // 지금 장면의 글이 엔진에 닿은 뒤에 묻는다
  },
  say: (text) => client?.sendText(text, { run_immediately: true, audio_response: true }) } });
const discussionCards = new DiscussionCards({ addLine, postJson, name: NAME });

// ---- 상태 ------------------------------------------------------------------
function setState(state, text) {
  $("state").dataset.state = state;
  $("state").title = text; // 글은 마우스 올림 · 화면 읽기 프로그램에만(기본 화면은 점)
  $("stateText").textContent = text;
}

// ---- 연결 ------------------------------------------------------------------
let client = null;
const screen = new ScreenReport({ postJson, connected: () => !!client && !tvTalk.on, stage, panel, briefing });
let connecting = false; // 소리 길을 고르는 동안(외부 화면 WebRTC → WebSocket) 앞 시도의 끊김은 화면에 알리지 않는다
const tunnel = new TunnelPanel({ headers });
// 음성 입력(이 맥에서 받아쓰고 글로 답함 · 기본) ↔ 실시간 대화 — 비용 칩 옆 방식 단추 · 마이크 단추(dictation.js)
const dictation = new Dictation({ headers, connect: () => connect(), hangUp, connected: () => !!client, addLine, receipt,
  // 보고 — 말하는 동안 나레이션을 멈추고, 받아쓴 글이 화면을 움직이는 말이면 보내지 않고 바로 움직인다
  onRec: () => briefing.pause(), hear: (text, via, was) => briefing.heard(text, via, was), briefing: () => briefing.active,
  brief: () => briefing.spot() });
// 도구를 찾는 동안 「찾는 중」 + 짧은 효과음(waitcue.js) — 효과음은 실시간 대화만 · 영상 팝업(영상 검토 포함)이 열려 있으면 안 냄
const mediaQuestion = attachments({ headers, dictation, addLine, receipt });
const waitcue = new WaitCue({ realtime: () => !dictation.textOnly(), mediaBusy: () => !$("videoDlg").hidden });

const persona = new Persona({ headers, addLine, dictation, connected: () => !!client, reconnect: async () => { await hangUp(); await connect(); } });
dictation.onQuiet = () => persona.hush(); // 녹음을 시작하거나 글을 보내면 읽던 말을 멈춤
const marks = new StageMarks({ review, stage, panel, addLine: (cls, text, meta) => addLine(cls, text, meta) });
dictation.beforeSend = () => Promise.all([review.beforeText(), marks.ready()]).then((ok) => ok.every(Boolean)); // 영상 검토 · 판서 중이면 그 장면에 붙임
dictation.onReviewed = (ids) => { review.reviewed(ids); marks.reviewed(ids); };
const pictures = new Pictures({ headers, postJson, host: dashHost, stage, panel, marks });

async function connect(forTv = false) {
  if (tvTalk.showing && !forTv) return; // TV 모드를 틀어 둔 동안에는 물을 때만 연결한다
  stage.resetAuto(); // 새 대화 — 그림이 든 답이면 다시 저절로 무대를 연다
  setState("connecting", "연결 중…");
  $("talk").setAttribute("aria-pressed", "true");
  $("talkLabel").textContent = "끊기";
  const makeClient = (transport) => {
    // 끊김 · 오류 · 상태는 지금 쓰는 연결의 것만(외부 화면에서 버린 WebRTC 시도의 끊김이 뒤늦게 와도 화면을 바꾸지 않음)
    let self = null;
    const mine = () => !connecting && client === self;
    self = new PipecatClient({
      transport,
      enableMic: !tvTalk.on && !dictation.textOnly(), // 음성 입력은 이 연결에 마이크를 싣지 않는다(녹음은 dictation.js 가 따로)
      enableCam: false,
      callbacks: {
        onTransportStateChanged: (s) => {
          if (!mine()) return;
          if (s === "ready") setState("listening", dictation.textOnly() ? "연결됨(음성 입력 — 작업 채팅의 답이 오는 길)" : "듣는 중");
          else if (s === "disconnected") setState("idle", "연결 안 됨");
          else if (s === "error") setState("error", "연결 오류");
        },
        onBotStartedSpeaking: () => { if (!mine()) return; waitcue.hide("audio"); persona.bot(true); if (!tvTalk.on) briefing.stir("bot", true); stage.noteBotSpeaking(); setState("speaking", "말하는 중"); },
        onBotStoppedSpeaking: () => { if (!mine()) return; persona.bot(false); if (!tvTalk.on) briefing.stir("bot", false); setState("listening", "듣는 중"); },
        // 사람이 말하기 시작 · 끝(앞단의 말 감지) — 영상 검토 중이면 그 시점을 장면으로(review.js)
        onUserStartedSpeaking: () => { if (!dictation.textOnly()) persona.cut(); review.userSpeaking(true); briefing.stir("user", true); },
        onUserStoppedSpeaking: () => { review.userSpeaking(false); briefing.stir("user", false); },
        // 사람 말 — 받아쓰기 조각은 그 차례 말풍선 하나에 이어 붙이고, 끝 받아쓰기로 바꾼다(빈 글이면 말풍선 없음)
        onUserInput: (d) => { debug("user-input", d); if (tvTalk.on) return; bubbles.input(d); briefing.listen(d); },
        // 엔진이 한 말은 앞단이 한 마디씩 모아 server-message 로 보낸다(엔진마다 다른 RTVI 글 사건에 기대지 않음).
        onServerMessage: (d) => {
          debug("server-message", d);
          if (!d || typeof d !== "object") return;
          if (tvTalk.message(d)) return; // TV 모드에서 물은 것의 답 — 그 화면에만
          if (d.hush) briefing.veil(d);
          if (persona.message(d)) return; // 끊긴 답 · 목소리 바뀜
          if (["readback", "asked", "receipt"].includes(d.type)) briefing.settle();
          if (d.type === "engine-end") { if (mine()) engineEnd(d); else if (connecting) early = { self, d }; return; } // 여는 도중에 끝났으면 다 열린 뒤에 보인다
          if (d.type === "engine-error") { errorLine(d.key, d.text, d.n); return; }
          if (d.type === "screen-look") { marks.peek(d.req); return; } // AI CTO 가 지금 화면을 본다
          if (pictures.onMessage(d)) return; // 띄운 그림 — AI CTO 가 보는지 · 말로 띄우기
          if (d.type === "wait") { waitcue.message(d); persona.thinking(!!d.on); }
          else if (d.type === "bot") {
            if (d.plan && (explains.has(d.plan) || briefing.reads(d.plan))) return; // 그림 설명 단계의 말 — 설명 말풍선에 이미 있음 · 보고의 문장은 자막으로
            sourcesLine(botLine(d.text, d.seq), d.sources);
            briefing.answer(d.text);
          } else if (d.type === "plan") {
            stage.setPlan(d);
            if (!(d.resume && explains.has(d.id))) explainBubble(d); // 끊긴 설명을 이으면 같은 말풍선(V-1219-11)
          } else if (d.type === "briefing") {
            briefing.moved(d.action, d.n).then((why) => { if (typeof why === "string") addLine("sys", why); }); // 보고 띄우기 · 넘기기(엔진 briefing 도구). 할 수 없으면 까닭
          } else if (d.type === "brief-plan" || d.type === "brief-step" || d.type === "brief-end") {
            briefing.fromLive(d); // 실시간 대화가 보고의 문장을 읽는 자리
          } else if (d.type === "stage-view") {
            stage.setView(d.mode, d); // 무대 크게 보기 · 원래대로(엔진 stage_view — 창 가득, stage.js)
          } else if (d.type === "focus") {
            stage.focus(d.plan, d.step);
            explainStep(d.plan, d.step);
          } else if (d.type === "focus-end") {
            stage.endPlan(d.plan, d.reason);
            explainStep(d.plan, -1);
          } else if (d.type === "video") {
            video.open(d);
          review.onVideo(d);
        } else if (d.type === "review-moment") {
          review.onMoment(d);
          marks.onMoment(d);
          } else if (d.type === "open") {
            openLink(d, linkCard);
          } else if (d.type === "usage") {
            cost.update(d);
          }
          if (d.type === "doc") addRich("doc", NAME + " · 화면에 띄움", d.title, d.md);
          else if (d.type === "board") boardLine(addLine, stage, d, { name: NAME }); // show_board · say --board — 보드를 무대에
          else if (d.type === "context") panel.setContext(d); // 대화 맥락이 바뀜(이 창 · 다른 창에서 고름)
          else if (d.type === "receipt") { readbackCards.done(d); receipt(`접수 ${d.id}`, false, "작업 목록에 넣었어요"); }
          else if (d.type === "asked") askedChip(d);
          else if (d.type === "not-delegated") receipt("맡기지 않음", true);
          else if (d.type === "readback") readbackCards.show(d);
    else if (d.type === "readback-cancelled") readbackCards.cancelled(d);
          else if (d.type === "discussion") discussionCards.show(d);
          else if (d.type === "discussion-removed") discussionCards.removed(d);
          else if (d.type === "notice") {
            dictation.answered(); // 작업 채팅의 답이 왔다 — 「넘겼어요」 안내를 처음 안내로
            addRich("notice", noticeLabel(d), "", d.md, d.text);
          }
        },
        onTrackStarted: (track, p) => {
          if (track.kind !== "audio" || (client !== self && !connecting)) return; // 이미 끝난 연결의 늦은 소리 길 — 얼굴을 다시 듣는 모습으로 돌리지 않는다
          if (!(p && p.local)) { const s = new MediaStream([track]); $("botAudio").srcObject = s; persona.track(s); }
          recorder.add(track);
        },
        onDisconnected: () => { if (mine()) disconnected(); },
        onError: (e) => { if (!mine()) return; waitcue.hide("error"); console.warn("[voice]", e); errorLine("client", "연결에서 오류가 났어요. 대화가 이어지지 않으면 끊었다가 다시 연결해 주세요."); },
      },
    });
    return self;
  };
  connecting = true;
  try {
    await review.announce(); // 장면 사진 길(데스크톱 앱 desktop · 브라우저 server)을 먼저 — 영상을 띄우기 전에(데스크톱이면 앞단이 받지 않게)
    const got = await connectVoice({ makeClient, headers, tunnel, tv: tvTalk.on ? tvTalk.id : "" });
    client = got.client;
    connecting = false;
    if (tvTalk.showing && !forTv) return await hangUp(); // 여는 사이 TV 모드를 켰다 — 뒤에 켜진 채 두지 않는다
    setState("listening", dictation.textOnly() ? "연결됨(음성 입력 — 작업 채팅의 답이 오는 길)" : "듣는 중");
    $("via").textContent = got.via === "websocket" ? "WebSocket(터널을 거침)" : got.remote ? "WebRTC(직접)" : "WebRTC(이 맥)";
    document.querySelector(".app").dataset.via = got.via;
    document.querySelector(".app").classList.add("connected");
    $("mute").disabled = false;
    $("typeInput").disabled = false;
    $("typeSend").disabled = false;
    if (early?.self === client) return engineEnd(early.d); // 엔진이 받아 주지 않음 — 「연결됨」이라고 하지 않는다
    if (tvTalk.on) return;
    addLine("sys", "연결됨");
    screen.send(true);
    pictures.send(true);
  } catch (e) {
    connecting = false;
    if (early) engineEnd(early.d);
    else if (!tvTalk.on) addLine("sys", "연결하지 못했어요: " + (e?.message || e));
    disconnected();
  } finally { early = null; }
}

function disconnected() {
  client = null;
  pictures.gone();
  tvTalk.gone();
  persona.gone();
  briefing.dropped();
  waitcue.hide("disconnected");
  readbackCards.drop();
  // 끊기면 돌던 그림 설명은 멈춘 것으로(서버도 멈춤) — 다시 열었을 때 옛 단계 강조가 남지 않게(V-1219-08 두 번째 녹화)
  if (stage.plan && !stage.plan.ended) {
    explainStep(stage.plan.id, -1);
    stage.endPlan(stage.plan.id, "disconnected");
  }
  document.querySelector(".app").classList.remove("connected");
  setState("idle", "연결 안 됨");
  $("talk").setAttribute("aria-pressed", "false");
  $("talkLabel").textContent = "눌러서 말하기";
  $("mute").disabled = true;
  setMuteLook(true);
  $("typeInput").disabled = true;
  $("typeSend").disabled = true;
  dictation.afterDisconnect(); // 음성 입력은 끊겨도 쓰고 보낼 수 있다(보낼 때 다시 붙음)
}

// ---- 오류 — 같은 것이 되풀이되면 한 줄에 수만 바꾼다 · 엔진 연결이 끝나면 까닭과 다음 할 일을 한 번 ----------------
const errorLines = new Map();
let early = null;
function errorLine(k, text, n = 0) {
  let e = errorLines.get(k);
  if (!e || !e.li.isConnected || e.text !== text) { e = { li: addLine("sys engine-error", text), text, n: 0 }; errorLines.set(k, e); }
  e.n = Math.max(n, e.n + 1);
  e.li.querySelector(".text").textContent = e.n > 1 ? `${text} (${e.n}번)` : text;
}

function engineEnd(d) {
  const li = addLine("sys engine-end", d.text + (d.dictation ? " 지금은 「음성 입력」으로 쓸 수 있어요." : ""));
  li.setAttribute("role", "alert");
  if (d.dictation) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "engine-end-switch";
    b.textContent = "음성 입력으로 바꾸기";
    b.addEventListener("click", async () => { await dictation.setMode("dictation"); if (dictation.mode === "dictation") b.remove(); });
    li.appendChild(b);
    li.scrollIntoView({ block: "end", behavior: "smooth" });
  }
  hangUp().catch(() => {});
}

async function hangUp() {
  if (!client) return;
  const c = client;
  disconnected();
  await c.disconnect();
}

$("talk").addEventListener("click", async () => {
  if (connecting) return; // 소리 길을 고르는 중(외부 화면은 최대 몇 초)
  if (client) {
    await hangUp();
  } else {
    await connect();
  }
});

$("mute").addEventListener("click", () => {
  if (!client) return;
  const on = !client.isMicEnabled;
  client.enableMic(on);
  setMuteLook(on);
});

function setMuteLook(micOn) {
  const label = micOn ? "마이크 끄기" : "마이크 켜기";
  $("mute").classList.toggle("off", !micOn);
  $("mute").setAttribute("aria-label", label);
  $("mute").title = label;
}

$("typeForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("typeInput").value.trim();
  if (mediaQuestion.has()) return mediaQuestion.send(text);
  if (!text) return;
  if (dictation.textOnly() && !briefing.lent) { // 음성 입력 — 리얼타임 엔진 없이 원문 그대로 작업 채팅(오케스트레이터)으로(받아쓴 글도 이 길)
    if (await dictation.hearFirst(text)) return; // 보고를 움직이는 말 — 넘기지 않고 화면이 움직였다
    if (await dictation.sendRaw(text)) $("typeInput").value = "";
    return;
  }
  if (!client && !briefing.lent) return;
  $("typeInput").value = "";
  persona.cut(); // 글로 끼어듦 — 앞단도 말을 멈춘다
  const ok = (await Promise.all([review.beforeText(), marks.ready()])).every(Boolean); // 영상 검토 중이면 그 시점 장면에 붙임
  if (!ok) { $("typeInput").value ||= text; return; } // 표시한 것이 없어짐 — 다시 표시한 뒤 보내게
  if (briefing.lent) return briefing.more(text); // 보고를 보다가 묻느라 빌린 대화 — 여는 중이어도 받아 두었다가 묻는다
  await client.sendText(text, { run_immediately: true, audio_response: true });
});

// 연결 정보(접속 방식 · 엔진) — 기본 화면에는 보이지 않고 「i」 단추 안에만
$("infoBtn").addEventListener("click", (e) => {
  e.stopPropagation();
  const open = $("infoPop").hidden;
  $("infoPop").hidden = !open;
  // 이어진 대화의 모델 · 목소리는 기본과 다를 수 있다(가상 직원 목소리 · 도중에 바뀐 목소리) — 열 때 다시 묻는다
  if (open) fetch("api/whoami", { headers: headers(), cache: "no-store" }).then(async (r) => { if (r.ok) showEngine(await r.json()); }).catch(() => {});
  if (open) $("costPop").hidden = true; // 두 작은 창이 겹치지 않게
  $("infoBtn").setAttribute("aria-expanded", String(open));
});
document.addEventListener("click", (e) => {
  if (!$("infoPop").hidden && !$("infoPop").contains(e.target)) {
    $("infoPop").hidden = true;
    $("infoBtn").setAttribute("aria-expanded", "false");
  }
});

if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}

// ---- 녹화(데모 영상용 · 주소에 ?record=1 일 때만) ---------------------------------
// 사람이 듣는 소리(엔진 목소리)와 마이크를 한 줄로 섞어 녹음한다. Playwright 가 window.__voiceRecord.stop() 으로 받아 간다.
const recorder = (() => {
  if (!new URLSearchParams(location.search).has("record")) return { add() {} };
  let ctx, dest, rec, chunks = [], startedAt = null;
  const ensure = () => {
    if (rec) return;
    ctx = new AudioContext();
    dest = ctx.createMediaStreamDestination();
    rec = new MediaRecorder(dest.stream, { mimeType: "audio/webm;codecs=opus" });
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.start(250);
    startedAt = performance.now();
  };
  window.__voiceRecord = {
    startedAt: () => startedAt,
    stop: () => new Promise((resolve) => {
      if (!rec) return resolve(null);
      rec.onstop = async () => {
        const buf = new Uint8Array(await new Blob(chunks, { type: "audio/webm" }).arrayBuffer());
        let bin = "";
        for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000));
        resolve({ startedAt, base64: btoa(bin) });
      };
      rec.stop();
    }),
  };
  return {
    add(track) {
      ensure();
      ctx.createMediaStreamSource(new MediaStream([track])).connect(dest);
    },
  };
})();

whoami();
