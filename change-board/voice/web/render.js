// 화면 본문 그리기 — 마크다운(제목 · 목록 · 표 · 코드 · 링크)과 Mermaid 그림. 모두 로컬 묶음(vendor/)이고 CDN 을 쓰지 않는다.
// HTML 은 DOMPurify 로 소독한다. Mermaid 는 그림이 있을 때만 불러온다(2.6MB). PlantUML 은 범위 밖 — 코드 블록으로만 보인다.
import { DOMPurify, marked } from "./vendor/md.js";

let mermaidMod = null;
async function mermaidLib() {
  if (!mermaidMod) mermaidMod = (await import("./vendor/mermaid.js")).mermaid;
  return mermaidMod;
}

let seq = 0;
const COLLAPSE_PX = 360; // 이보다 길면 접어 두고 「펼치기」

function isDark() {
  return document.documentElement.dataset.theme === "dark";
}

// Mermaid 색 — 노트 앱 화면(하늘 · 흰 둥근 카드 · 짙은 글)에 맞춘 base 테마(stage-ui · 12-19).
// 원천: notes-app src/styles/base.css(글꼴 · 글색) · src/sky/palette.js(하늘 색) · android SetupLook.kt(낮 · 밤 하늘 세 칸)
const FONT = "'Pretendard Variable', Pretendard, -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Noto Sans KR', system-ui, sans-serif";
export function mermaidConfig() {
  const dark = isDark();
  const v = dark
    ? { darkMode: true, background: "#0b1026", primaryColor: "#1f2640", primaryBorderColor: "#7d93cf", primaryTextColor: "#f5f5f7",
        secondaryColor: "#262d4a", tertiaryColor: "#161c33", lineColor: "#a9b6d8", textColor: "#f5f5f7", mainBkg: "#1f2640",
        nodeBorder: "#7d93cf", clusterBkg: "#151b31", clusterBorder: "#3a4670", edgeLabelBackground: "#1a2036",
        titleColor: "#f5f5f7", actorBkg: "#1f2640", actorBorder: "#7d93cf", actorTextColor: "#f5f5f7", actorLineColor: "#6f7fa8",
        signalColor: "#d5dcf0", signalTextColor: "#f5f5f7", labelBoxBkgColor: "#1f2640", labelTextColor: "#f5f5f7",
        noteBkgColor: "#3a3220", noteTextColor: "#f5f5f7", noteBorderColor: "#a8873a" }
    : { background: "#ffffff", primaryColor: "#ffffff", primaryBorderColor: "#7f98cc", primaryTextColor: "#1d1d1f",
        secondaryColor: "#eef3fb", tertiaryColor: "#f6f8fc", lineColor: "#56627e", textColor: "#1d1d1f", mainBkg: "#ffffff",
        nodeBorder: "#7f98cc", clusterBkg: "#f3f6fc", clusterBorder: "#bfcde8", edgeLabelBackground: "#ffffff",
        titleColor: "#1d1d1f", actorBkg: "#ffffff", actorBorder: "#7f98cc", actorTextColor: "#1d1d1f", actorLineColor: "#9aa7c4",
        signalColor: "#3c4660", signalTextColor: "#1d1d1f", labelBoxBkgColor: "#ffffff", labelTextColor: "#1d1d1f",
        noteBkgColor: "#fff4d6", noteTextColor: "#1d1d1f", noteBorderColor: "#e9c46a" };
  return { startOnLoad: false, securityLevel: "strict", theme: "base", themeVariables: { fontFamily: FONT, fontSize: "15px", ...v },
           flowchart: { curve: "basis", padding: 14 } };
}

// 그림 하나를 새 id 로 그린다(무대 · 넓게 보기가 씀) — 소독한 SVG 글
export async function renderSvg(src, prefix = "mmd-x") {
  const mermaid = await mermaidLib();
  mermaid.initialize(mermaidConfig());
  const { svg } = await mermaid.render(`${prefix}-${++seq}`, src || "");
  return cleanSvg(svg);
}

// 「크게 보기」 단추를 누르면 부를 곳(app.js 가 그림 무대로 돌림 — phase1 의 덮개 창 「넓게 보기」를 대신함)
let wideHandler = null;
export function setWideHandler(fn) {
  wideHandler = fn;
}

// 마크다운 → 소독한 HTML 을 el 에 넣고, mermaid 코드 블록은 그림으로 바꾼다.
export async function renderMarkdown(el, md) {
  const html = marked.parse(md || "", { gfm: true, breaks: false });
  el.innerHTML = DOMPurify.sanitize(html, { ADD_ATTR: ["target"] });
  el.classList.add("md");
  // 링크는 새 창, 표는 옆으로 밀 수 있는 틀 안에
  el.querySelectorAll("a[href]").forEach((a) => { a.target = "_blank"; a.rel = "noopener noreferrer"; });
  el.querySelectorAll("table").forEach((t) => {
    const wrap = document.createElement("div");
    wrap.className = "table-wrap";
    t.replaceWith(wrap);
    wrap.appendChild(t);
  });
  const blocks = [...el.querySelectorAll("pre > code.language-mermaid")];
  for (const code of blocks) {
    const fig = document.createElement("figure");
    fig.className = "mermaid-fig";
    fig.dataset.src = code.textContent || "";
    code.parentElement.replaceWith(fig);
    await drawMermaid(fig);
  }
  collapseIfLong(el);
}

async function drawMermaid(fig) {
  const src = fig.dataset.src || "";
  try {
    const mermaid = await mermaidLib();
    mermaid.initialize(mermaidConfig());
    const { svg } = await mermaid.render(`mmd-${++seq}`, src);
    fig.innerHTML = cleanSvg(svg);
    fig.classList.remove("mermaid-error");
    // 넓은 화면은 틀 너비에 맞춰 그림 전체를, 좁은 화면(휴대폰)은 글자가 읽히게 최소 560px — 그림 틀 안에서 옆으로 민다
    // (쪽 전체는 넘치지 않음). 자세히는 「크게 보기」(그림 무대).
    sizeSvg(fig.querySelector("svg"), Math.max(fig.clientWidth - 18, 560));
    if (!fig.nextElementSibling || !fig.nextElementSibling.classList.contains("wide-btn")) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "wide-btn";
      btn.textContent = "크게 보기";
      btn.addEventListener("click", () => wideHandler && wideHandler(fig));
      fig.after(btn); // 그림 틀 밖 — 옆으로 밀리는 틀 안에 두면 가려진다
    }
  } catch (e) {
    // 그림으로 그리지 못하면 원문을 코드 블록으로 그대로 보인다
    if (fig.nextElementSibling && fig.nextElementSibling.classList.contains("wide-btn")) fig.nextElementSibling.remove();
    fig.classList.add("mermaid-error");
    fig.innerHTML = "";
    const pre = document.createElement("pre");
    pre.textContent = src;
    fig.appendChild(pre);
  }
}

function cleanSvg(svg) {
  return DOMPurify.sanitize(svg, { USE_PROFILES: { svg: true, svgFilters: true }, ADD_TAGS: ["foreignObject"] });
}

// 그림의 viewBox 너비로 크기를 정한다(cap 이 있으면 그 이하). mermaid 가 넣은 max-width 는 푼다.
export function sizeSvg(el, cap, atLeast = 0) {
  const vb = el && el.viewBox && el.viewBox.baseVal;
  if (!vb || !vb.width) return;
  const w = Math.max(cap ? Math.min(vb.width, cap) : vb.width, atLeast);
  el.removeAttribute("height");
  el.style.maxWidth = "none";
  el.style.width = `${Math.round(w)}px`;
  el.style.height = "auto";
}

// 밤 테마를 바꾸면 그림을 그 테마로 다시 그린다
export async function redrawAll(root) {
  for (const fig of root.querySelectorAll("figure.mermaid-fig")) await drawMermaid(fig);
}

function collapseIfLong(el) {
  requestAnimationFrame(() => {
    if (el.scrollHeight <= COLLAPSE_PX + 40 || el.parentElement?.querySelector(":scope > .fold-btn")) return;
    el.classList.add("folded");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "fold-btn";
    btn.textContent = "펼치기";
    btn.addEventListener("click", () => {
      const folded = el.classList.toggle("folded");
      btn.textContent = folded ? "펼치기" : "접기";
    });
    el.after(btn);
  });
}

// 사람 말 받아쓰기 — 조각(final=false)은 그 차례 말풍선 하나에 이어 붙이고, 끝(final)이 오면 그 글로 바꾼다.
// 빈 글이면 말풍선을 만들지 않는다(12-19 사용자: 낱말마다 말풍선 · 빈 말풍선).
export class TranscriptBubbles {
  constructor(addLine) {
    this.addLine = addLine; // (cls, text, meta) → li
    this.open = null; // 지금 받아쓰는 「나」 말풍선
  }

  text(li) {
    return li.querySelector(".text");
  }

  input(d) {
    if (!d || d.input_type === "backchannel") return null;
    const text = d.text || "";
    if (d.input_type === "chat") {
      this.close();
      return text.trim() ? this.addLine("me", text, "나 · 글") : null;
    }
    if (d.final === false) {
      if (!text) return this.open;
      if (!this.open) this.open = this.addLine("me", "", "나");
      this.text(this.open).textContent += text;
      return this.open;
    }
    // 끝 받아쓰기
    const li = this.open;
    this.open = null;
    if (!text.trim()) {
      if (li && !this.text(li).textContent.trim()) li.remove();
      return li && li.isConnected ? li : null;
    }
    if (li) {
      this.text(li).textContent = text;
      return li;
    }
    return this.addLine("me", text, "나");
  }

  close() {
    if (this.open && !this.text(this.open).textContent.trim()) this.open.remove();
    this.open = null;
  }
}
