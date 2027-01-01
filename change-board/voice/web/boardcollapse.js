// 칸반 접기 — 노트 앱 의 산출물 목록 접기(ArtifactList.vue 의 `.fold` 단추 · `.rail` 띠)와 같은 모양으로 맞춤.
// - 펼친 패널 머리: 30px 알약 안의 얇은 꺾쇠(16px · 선 1.8 · 둥근 끝) 하나(`.bp-fold`) — 노트 앱 의 `.fold` 와 같은 크기 · 배경(--chip = 노트 앱 --button-bg) · 색.
// - 접힌 띠: 56px 폭 유리 카드(둥근 모서리 24 · 같은 그림자), 맨 위에 꺾쇠 + 검수 대기 수를 세로로 쌓은 펼치기 단추(노트 앱 `.rail .fold` + `.rn`),
//   그 아래 단계마다 40px 타일(둥근 모서리 11 · 흰 글씨 · 작은 그림자 — 노트 앱 의 파일 타일 `.rail .tile`) — 이름 두 글자 + 수. 누르면 펼친다.
// - 폭은 .35s 스프링으로 바뀐다(노트 앱 `transition: width .35s var(--spring)`). 눌림은 scale .96(노트 앱 `.press:active`).
// - 접힌 상태는 localStorage 에 기억한다. 휴대폰(1000px 미만)은 「보드 · 대화」 탭 그대로 — 단추 · 띠가 보이지 않는다(boardcollapse.css).
// - 무대(.staged) · 영상 검토(.rv-review) · 전체 화면 보기(.stage-big) 가 칸반 자리를 덮는 동안은 접힘이 배치에 끼어들지 않는다(css 가 그 클래스를 뺌).
// - 띠의 타일은 칸반 데이터(boardpanel.refresh 가 건네는 data.data.columns)의 단계 · 수 그대로 — 뜻 판단 없음.
import { el, STAGE_CLS } from "./boardview.js";

const KEY = "voice.board.collapsed";
const SHORT = { "접수": "접수", "proposal 검토": "제안", "spec 검토": "스펙", "design 검토": "설계", "구현 중": "구현", "검수 대기": "검수", "판단 보류": "보류", "병합 실패": "실패", "스펙 반영 대기": "반영", "종료": "종료", "버림": "버림" };
const TILE_MAX = 6;
const SVGNS = "http://www.w3.org/2000/svg";

// 노트 앱 Icon.vue 와 같은 선 꺾쇠(viewBox 24 · 선 1.8 · 둥근 끝) — back = 왼쪽, chevron = 오른쪽
function chevron(dir, size = 16) {
  const s = document.createElementNS(SVGNS, "svg");
  for (const [k, v] of Object.entries({ width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "1.8", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) s.setAttribute(k, v);
  const p = document.createElementNS(SVGNS, "path");
  p.setAttribute("d", dir === "back" ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7");
  s.appendChild(p);
  return s;
}

export function installCollapse(panel) {
  const app = panel.app;
  const read = () => { try { return localStorage.getItem(KEY) === "1"; } catch { return false; } };
  const write = (v) => { try { localStorage.setItem(KEY, v ? "1" : "0"); } catch { /* 저장 못 해도 이번만 */ } };
  const fold = el("button", { type: "button", class: "bp-fold press", title: "칸반 접기", "aria-label": "칸반 접기", "data-bp": "fold" }, [chevron("back")]);
  const rn = el("b", { class: "rn", "data-bp": "count", hidden: true });
  const open = el("button", { type: "button", class: "bp-open press", title: "칸반 펼치기", "aria-label": "칸반 펼치기", "data-bp": "unfold" }, [chevron("next"), rn]);
  const tiles = el("div", { class: "bp-tiles", "data-bp": "tiles" });
  const strip = el("aside", { class: "bp-strip glass", "aria-label": "접힌 change 보드", "data-bp": "strip" }, [open, tiles]);
  const bar = panel.root.querySelector(".bp-bar");
  bar.insertBefore(fold, bar.firstChild);
  panel.root.after(strip);
  const set = (v, { save = true } = {}) => {
    app.classList.toggle("bp-collapsed", v);
    fold.setAttribute("aria-expanded", String(!v));
    open.setAttribute("aria-expanded", String(!v));
    if (save) write(v);
    if (save && !v) panel.refresh({ auto: true }); // 사람이 펼침 — 접힌 채로 시작했으면 처음 읽고, 폭이 바뀌었으니 칸을 다시 그림(시작할 때는 접속 키 확인 뒤 app.js 가 읽음)
  };
  fold.addEventListener("click", () => set(true));
  open.addEventListener("click", () => set(false));
  tiles.addEventListener("click", () => set(false));
  set(read(), { save: false });
  return {
    get collapsed() { return app.classList.contains("bp-collapsed"); },
    update(data) {
      const cols = data && data.data && Array.isArray(data.data.columns) ? data.data.columns : [];
      const n = (s) => (cols.find((c) => c.stage === s) || {}).n || 0;
      const review = n("검수 대기");
      rn.textContent = String(review);
      rn.hidden = !review; // 검수 대기 수 — 사람이 결정할 것
      const order = ["검수 대기", "병합 실패", "구현 중"].concat(cols.map((c) => c.stage));
      const shown = [...new Set(order)].filter((s) => n(s) > 0).slice(0, TILE_MAX);
      tiles.replaceChildren(...shown.map((s) => el("span", { class: `bp-tile st-${STAGE_CLS[s] || "work"}`, "data-stage": s, title: `${s} ${n(s)}건` },
        [el("i", { text: SHORT[s] || s.slice(0, 2) }), el("b", { text: String(n(s)) })])));
      const sum = shown.map((s) => `${s} ${n(s)}`).join(" · ") || (data && data.ok ? `열린 ${data.data.total ?? 0}건` : "change 보드");
      strip.title = `change 보드 펼치기 — ${sum}`;
      strip.dataset.review = String(review);
    },
  };
}
