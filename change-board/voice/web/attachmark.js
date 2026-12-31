// 질문에 붙인 그림 위에 판서(aicto-github-editions) — 화면 캡처나 시안을 붙이고, 고칠 곳을 표시해서 보낸다.
// - 그리는 층 · 도구 줄은 영상 검토(review.js)의 것을 그대로 쓴다. 여기서는 그림 하나를 띄우고, 끝내면 표시를 겹친 PNG 를 돌려준다.
// - 표시한 획은 돌려준 쪽이 들고 있다가 다시 열 때 넘긴다. 그래서 다시 열어 지우거나 더할 수 있고, 원본 그림은 바뀌지 않는다.
// - 음성 엔진도 구글 드라이브도 필요 없다. 그림은 질문을 보낼 때만 이 컴퓨터의 AI CTO 로 간다.
import { Ink, inkTools } from "./review.js";

const MAX_SIDE = 4096; // 겹친 그림의 긴 쪽 상한(캔버스가 감당하는 크기)
let ui = null;

function build() {
  const dlg = Object.assign(document.createElement("dialog"), { id: "attachMark", className: "am-dlg" });
  dlg.setAttribute("aria-labelledby", "amTitle");
  const bar = Object.assign(document.createElement("div"), { className: "am-bar" });
  const title = Object.assign(document.createElement("strong"), { id: "amTitle" });
  const cancel = Object.assign(document.createElement("button"), { type: "button", id: "amCancel", className: "vbtn", textContent: "취소" });
  const done = Object.assign(document.createElement("button"), { type: "button", id: "amDone", className: "vbtn close", textContent: "완료" });
  bar.append(title, cancel, done);
  const box = Object.assign(document.createElement("div"), { className: "am-box" });
  const img = Object.assign(document.createElement("img"), { alt: "" });
  box.appendChild(img);
  const me = { dlg, title, box, img, cancel, done };
  me.tools = inkTools("am", () => me.ink);
  me.tools.row.hidden = false;
  dlg.append(bar, box, me.tools.row);
  document.body.appendChild(dlg);
  me.ink = new Ink(box, () => {}, {});
  return me;
}

/** 그림 하나에 표시한다. m = {file, url, marks?: {url, strokes}} → {file, strokes} · 취소하면 null */
export async function markImage(m) {
  ui ||= build();
  const { dlg, img, ink } = ui, src = m.marks?.url || m.url, name = m.marks?.name || m.file.name;
  if (dlg.open) return null;
  img.src = src;
  try { await img.decode(); } catch { return null; }
  ui.title.textContent = name;
  dlg.showModal();
  ink.aspect = img.naturalWidth / img.naturalHeight;
  const v = ink.rect();
  Object.assign(ink, { thick: Math.max(1, 720 / v.w), textSize: Math.max(18, Math.min(26, v.w / 34)) / v.h, t0: performance.now(), strokes: (m.marks?.strokes || []).map((s) => ({ ...s })) });
  ui.tools.setTool("pen");
  ink.setOn(true);
  ink.fit();
  const ok = await new Promise((res) => {
    const end = (x) => { ui.done.onclick = ui.cancel.onclick = dlg.oncancel = null; res(x); };
    ui.done.onclick = () => { ink.dropText(); end(true); };
    ui.cancel.onclick = () => end(false);
    dlg.oncancel = (e) => { e.preventDefault(); end(false); };
  });
  const strokes = ink.strokes.map((s) => ({ ...s }));
  let file = null;
  if (ok && strokes.length) file = await bake(img, strokes, ink, name);
  ink.setOn(false);
  ink.clear(false);
  dlg.close();
  if (!ok) return null;
  return { file, strokes, name };
}

async function bake(img, strokes, ink, name) {
  const k = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
  const W = Math.max(1, Math.round(img.naturalWidth * k)), H = Math.max(1, Math.round(img.naturalHeight * k));
  const c = Object.assign(document.createElement("canvas"), { width: W, height: H }), ctx = c.getContext("2d");
  ctx.fillStyle = "#fff"; // 투명한 그림도 표시가 보이게
  ctx.fillRect(0, 0, W, H);
  ctx.drawImage(img, 0, 0, W, H);
  const over = new Image();
  over.src = ink.png(W, H);
  await over.decode();
  ctx.drawImage(over, 0, 0);
  const blob = await new Promise((r) => c.toBlob(r, "image/png"));
  return blob && new File([blob], name.replace(/\.[^.]+$/, "") + "-판서.png", { type: "image/png" });
}
