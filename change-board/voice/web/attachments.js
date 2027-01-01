// 파일은 질문을 보낼 때만 이 맥의 AI CTO에 전송한다.
import { markImage } from "./attachmark.js"; // 붙인 그림 위에 판서

const $ = id => document.getElementById(id);
const LIMIT = 300 * 1024 * 1024;

export function attachments({ headers, dictation, addLine, receipt }) {
  const input = $("typeInput"), picker = $("mediaFiles"), btn = $("mediaAdd");
  const tray = $("mediaTray"), list = $("mediaList"), note = $("mediaNote");
  let files = [], enabled = false, sending = false, sid, lastText;
  function render(message = "") {
    list.replaceChildren();
    for (const [i, m] of files.entries()) {
      const item = document.createElement("div");
      const preview = document.createElement(m.video ? "video" : "img");
      preview.src = m.url;
      if (m.video) { preview.muted = true; preview.preload = "metadata"; preview.playsInline = true; }
      const name = document.createElement("span");
      name.textContent = (m.video ? "영상 · " : "") + m.file.name;
      item.title = name.textContent;
      const remove = document.createElement("button");
      remove.type = "button"; remove.textContent = "×"; remove.disabled = sending;
      remove.setAttribute("aria-label", m.file.name + " 첨부 삭제");
      remove.onclick = () => {
        drop(m); files.splice(i, 1); sid = null; render();
      };
      item.append(preview, name);
      if (!m.video) {
        const pen = Object.assign(document.createElement("button"), { type: "button", className: "mk-btn", disabled: sending, innerHTML: '<i aria-hidden="true"></i><span></span>' });
        pen.querySelector("span").textContent = m.marks ? "판서 수정" : "판서";
        pen.setAttribute("aria-label", m.file.name + "에 판서하기");
        pen.onclick = () => mark(m);
        item.appendChild(pen);
      }
      item.append(remove); list.appendChild(item);
    }
    note.textContent = message || (files.length ? "첨부 " + files.length + "개 · 질문과 함께 작업 채팅으로 보냅니다" : "");
    tray.hidden = !note.textContent;
    if (files.length) { input.disabled = false; $("typeSend").disabled = sending; }
    else if (enabled && document.querySelector(".app.connected")) $("typeSend").disabled = false; // 이어진 채 보냈으면 다음 글도 보낼 수 있게
    else if (enabled) dictation.afterDisconnect();
    btn.disabled = sending;
    input.readOnly = sending;
  }
  // 표시를 겹친 그림이 붙인 그림을 대신한다. 원본은 다시 열 때 쓰려고 이 화면에만 둔다
  async function mark(m) {
    dictation.cancelPending();
    const got = await markImage(m);
    if (!got || !files.includes(m) || sending) return;
    const orig = m.marks || { file: m.file, url: m.url, name: m.file.name };
    if (m.url !== orig.url) URL.revokeObjectURL(m.url);
    if (got.file) Object.assign(m, { file: got.file, url: URL.createObjectURL(got.file), marks: { ...orig, strokes: got.strokes } });
    else Object.assign(m, { file: orig.file, url: orig.url, marks: null });
    const over = files.reduce((n, x) => n + x.file.size, 0) > LIMIT;
    if (over) Object.assign(m, { file: orig.file, url: orig.url, marks: null });
    sid = null; render(over ? "판서 후 첨부 용량이 합계 300MB를 넘어 원래 그림으로 되돌렸어요. 첨부를 줄이고 다시 판서해 주세요." : ""); input.focus();
  }
  const drop = m => { URL.revokeObjectURL(m.url); if (m.marks) URL.revokeObjectURL(m.marks.url); };
  function add(incoming) {
    if (!enabled || sending) return;
    dictation.cancelPending();
    const added = Array.from(incoming);
    if (added.some(f => !f.size || !/^(image\/(png|jpeg|gif|webp)|video\/(mp4|quicktime|webm|x-m4v))$/i.test(f.type) && !/\.(png|jpe?g|gif|webp|mp4|mov|m4v|webm)$/i.test(f.name)))
      return render("PNG, JPG, GIF, WebP, MP4, MOV, M4V, WebM 파일을 선택하세요.");
    if (files.length + added.length > 5 || [...files.map(m=>m.file), ...added].reduce((n,f)=>n+f.size,0) > LIMIT)
      return render("첨부는 최대 5개, 합계 300MB까지 가능합니다.");
    for (const file of added) files.push({file, url:URL.createObjectURL(file), video:file.type.startsWith("video/") || /\.(mp4|mov|m4v|webm)$/i.test(file.name)});
    sid = null; render(); input.focus();
  }
  btn.onclick = () => { dictation.cancelPending(); picker.click(); };
  picker.onchange = () => { add(picker.files); picker.value = ""; };
  document.addEventListener("paste", e => {
    if (!enabled || !e.clipboardData?.files.length || document.querySelector("dialog[open]")) return;
    e.preventDefault(); add(e.clipboardData.files);
  });
  for (const type of ["dragover", "drop"]) document.addEventListener(type, e => {
    if (!enabled || !e.dataTransfer?.types.includes("Files")) return;
    e.preventDefault(); if (type === "drop") add(e.dataTransfer.files);
  });
  async function send(text) {
    if (sending || !files.length) return;
    if (!sid || lastText !== text) sid = crypto.randomUUID();
    lastText = text;
    sending = true; render("첨부 파일을 확인하고 있어요…");
    if ((await dictation.beforeSend?.()) === false) { sending = false; render(); return; } // 표시한 것이 없어짐 — 글과 첨부는 그대로
    const data = new FormData();
    const question = text || "첨부 자료를 살펴보고 설명해 주세요.";
    data.set("text", question); data.set("sid", sid);
    data.set("via", dictation.heard ? "voice" : "text");
    data.set("heard", dictation.heard || "");
    if (dictation.spot()) data.set("brief", JSON.stringify(dictation.spot()));
    files.forEach(m => data.append("media", m.file));
    const marked = files.flatMap((m, i) => m.marks ? [i] : []);
    if (marked.length) data.set("marked", JSON.stringify(marked));
    try {
      const r = await fetch("api/question/media", {method:"POST", headers:headers(), body:data});
      const d = await r.json();
      if (!r.ok || !d.id) throw new Error(d.detail || "질문을 저장하지 못했어요.");
      const count = files.length;
      files.forEach(drop);
      files = []; sid = null; input.value = ""; dictation.heard = null;
      sending = false; render();
      addLine("me", question + " · 첨부 " + count + "개", "나");
      receipt("질문 " + d.id, false, "AI CTO 질문함에 저장했어요");
      dictation.onReviewed?.(d.reviewed || []);
      dictation.showSites(d);
      dictation.setWaiting(true);
      if (dictation.textOnly()) $("relayNoteText").textContent = "첨부 질문을 저장했어요 · 작업 채팅에서 답이 오면 여기에 표시합니다";
      if (dictation.textOnly()) dictation.ensure();
    } catch (err) {
      sending = false; render(err.message + " 첨부를 확인한 뒤 다시 보내세요.");
    }
  }
  return { enable(on) { enabled = !!on; btn.hidden = !enabled; }, has: () => files.length > 0, send };
}
