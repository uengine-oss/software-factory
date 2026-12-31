// 그 순간의 모습 찍기(aicto-sees-open-picture) — 무대 · 끼운 보드를 화면 공유나 허락 창 없이 그림 한 장으로 그린다.
// - 같은 출처의 화면이라 요소의 자리 · 색 · 글자를 읽을 수 있다. 부른 순간 모두 읽어 두고(그 뒤 화면이 바뀌어도 그대로) 캔버스에 다시 그린다.
// - 다른 출처의 그림(구글 드라이브)은 캔버스에 담을 수 없다 → 자리(holes)만 알리고, 앞단이 공개해도 되는 것만 채운다(voicefront/review.py).
//   화면에 다시 깔 때는(marks.js) 그 자리에 같은 주소의 그림을 놓는다 — 이미 보이던 사람에게만 보인다.
// - 똑같이 베끼는 것이 아니라 무엇이 어디 있는지 알아볼 만큼 그린다: 배경 · 테두리 · 둥근 모서리 · 그림자 · 글자 · SVG · 그림. 꾸밈용 가상 요소와 복잡한 배경은 빠진다.
const AREA = 1_900_000, LONG = 2000; // 엔진에 보낼 크기와 같게
const SVG_PROPS = ["fill", "stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "stroke-linejoin", "opacity", "fill-opacity", "stroke-opacity", "font-size", "font-family", "font-weight",
  "font-style", "text-anchor", "dominant-baseline", "display", "visibility", "marker-start", "marker-end", "paint-order", "letter-spacing", "transform", "transform-origin", "stop-color", "stop-opacity"];
const px = (v) => parseFloat(v) || 0;
const seenColor = (c) => c && c !== "transparent" && !/(,|\/)\s*0(\.0+)?\)$/.test(c);
export const driveId = (src) => (/^https:\/\/drive\.google\.com\/thumbnail\?id=([\w-]+)/.exec(src || "") || [])[1] || "";

export async function takeStill(box) {
  const R = box.getBoundingClientRect(), ops = [], holes = [];
  const W = Math.max(1, R.width), H = Math.max(1, R.height);
  const view = { x: 0, y: 0, w: W, h: H };
  const ground = backdrop(box);
  walk(box, { ox: -R.left, oy: -R.top, zoom: 1, view, seen: view, from: 0, skip: true });
  const k = Math.min(2, Math.sqrt(AREA / (W * H)), LONG / Math.max(W, H));
  const c = document.createElement("canvas");
  c.width = Math.round(W * k);
  c.height = Math.round(H * k);
  await Promise.all(ops.filter((o) => o.src).map(async (o) => { o.img = await image(o.src); }));
  const g = c.getContext("2d");
  g.scale(k, k);
  const draw = (list) => {
    g.fillStyle = dark() ? "#101014" : "#fff";
    g.fillRect(0, 0, W, H);
    g.fillStyle = ground;
    g.fillRect(0, 0, W, H);
    for (const o of list) paint(g, o);
    return c.toDataURL("image/jpeg", 0.9);
  };
  const jpg = draw(ops);
  const send = ops.some((o) => o.back) ? draw(ops.filter((o) => !o.back)) : jpg; // 창 뒤에 흐려진 화면의 글과 그림은 넘기지 않는다 — 비공개 카드가 비쳐 보일 수 있다
  // 카드 밖에 적힌 비공개 제목(알림 줄 등)을 앞단이 덮는다. 다른 것에 가려 보이지 않는 줄까지 알리면 그 위의 글을 덮게 된다
  const lines = ops.map((o, i) => (o.t === "text" && !o.back ? [o, left(i, cross(o.seen, o))] : null)).filter((x) => x && x[1]).slice(0, 1500).map(([o, v]) => ({ n: o.str, ...ratio(v) }));
  const open = holes.filter((h) => !h.back).map(({ at, v, back, ...h }) => ({ ...h, v: left(at - 1, v) })).filter((h) => h.v && h.v.w > 8 && h.v.h > 8).map((h) => ({ ...h, ...ratio(h), v: ratio(h.v) }));
  return { jpg, send, w: c.width, h: c.height, holes: open, lines };

  function ratio(q) { return { x: q.x / W, y: q.y / H, w: q.w / W, h: q.h / H }; }

  // i 번째보다 나중에 그린 불투명한 칸에 가려지고 남은 자리. 다 가려지면 null
  function left(i, v) {
    for (let j = i + 1; j < ops.length && v.w > 0 && v.h > 0; j++) {
      const o = ops[j];
      if (!o.solid) continue;
      const b = cross(o.solid, v), e = 1;
      if (!b.w || !b.h) continue;
      const wide = b.w >= v.w - e, tall = b.h >= v.h - e;
      if (wide && tall) return null;
      if (tall && b.x <= v.x + e) v = { ...v, x: b.x + b.w, w: v.x + v.w - b.x - b.w };
      else if (tall && b.x + b.w >= v.x + v.w - e) v = { ...v, w: b.x - v.x };
      else if (wide && b.y <= v.y + e) v = { ...v, y: b.y + b.h, h: v.y + v.h - b.y - b.h };
      else if (wide && b.y + b.h >= v.y + v.h - e) v = { ...v, h: b.y - v.y };
    }
    return v.w > 0 && v.h > 0 ? v : null;
  }

  // 화면을 통째로 덮은 막(자세히 · 그림 보기 창의 뒤) — 그 앞에 그린 것은 뒤에 비치는 화면이다
  function veil(from) {
    for (let j = from; j < ops.length; j++) if (ops[j].t === "text" || ops[j].t === "img") ops[j].back = true;
    holes.forEach((h) => { if (h.at >= from) h.back = true; });
  }

  // ---- 읽기 ------------------------------------------------------------------------------
  function walk(el, s) {
    if (/^rv-/.test(el.getAttribute("class") || "")) return; // 판서 층 · 붙들어 둔 그림
    if (el.id === "toast") return; // 잠깐 뜨는 알림 줄 — 비공개일 수 있는 새 물음 · 요청의 제목이 뜨고, 고칠 곳도 아니다
    const doc = el.ownerDocument, cs = doc.defaultView.getComputedStyle(el);
    if (cs.display === "none" || cs.opacity === "0") return;
    const b = el.getBoundingClientRect();
    const r = { x: b.left + s.ox, y: b.top + s.oy, w: b.width, h: b.height };
    const out = r.x > s.view.x + s.view.w || r.y > s.view.y + s.view.h || r.x + r.w < s.view.x || r.y + r.h < s.view.y;
    if (out && b.width && b.height && el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1) return; // 밖으로 넘친 것이 없을 때만 통째로 건너뛴다(스크롤한 화면의 body 등)
    const shown = cs.visibility === "visible", tag = el.localName, z = s.zoom * (el.currentCSSZoom ? el.currentCSSZoom / (s.cz || 1) : 1);
    const t = { ...s, zoom: z, cz: el.currentCSSZoom || s.cz, skip: false };
    const fade = Number(cs.opacity) < 1;
    if (fade) { ops.push({ t: "fade", a: Number(cs.opacity) }); t.faint = true; }
    if (shown && !s.skip) face(cs, r, t);
    const clip = cs.overflowX !== "visible" || cs.overflowY !== "visible" || tag === "iframe";
    if (clip) {
      ops.push({ t: "clip", ...r, rad: radius(cs, r) });
      t.seen = cross(s.seen, r);
    }
    if (tag === "svg") svg(el, r, t);
    else if (tag === "img") { if (shown) picture(el, cs, r, t.seen); }
    else if (tag === "canvas") { if (!el.classList.contains("rv-ink")) ops.push({ t: "img", img: el, ...r }); }
    else if (tag === "iframe") frame(el, cs, r, t);
    else if (tag === "input" || tag === "textarea" || tag === "select") {
      const v = tag === "select" ? el.selectedOptions[0]?.textContent : el.type === "checkbox" || el.type === "radio" ? (el.checked ? "✓" : "") : el.value || el.placeholder;
      if (v && shown && el.type !== "password") ops.push(line(cs, v.trim(), { x: r.x + px(cs.paddingLeft) + 1, y: r.y + (r.h - px(cs.fontSize) * z * 1.3) / 2, w: r.w - px(cs.paddingLeft) - px(cs.paddingRight), h: px(cs.fontSize) * z * 1.3 }, t));
    } else {
      if (cs.display === "list-item" && cs.listStyleType !== "none" && shown) ops.push(line(cs, "•", { x: r.x - 14 * z, y: r.y, w: 12, h: px(cs.lineHeight) * z || 20 }, t));
      const later = [];
      for (const n of el.childNodes) {
        if (n.nodeType === 3) { if (shown) text(n, cs, t); }
        else if (n.nodeType === 1 && !(n.localName === "dialog" && n.matches(":modal"))) {
          const p = doc.defaultView.getComputedStyle(n);
          if (p.position === "static" || p.zIndex === "-1") walk(n, t);
          else later.push([px(p.zIndex), n]);
        }
      }
      later.sort((a, b2) => a[0] - b2[0]).forEach(([, n]) => walk(n, t));
    }
    if (clip) ops.push({ t: "end" });
    if (fade) ops.push({ t: "end" });
  }

  function frame(el, cs, r, s) {
    let d = null;
    try { d = el.contentDocument; } catch {}
    if (!d || !d.body) return;
    const win = d.defaultView, bg = [win.getComputedStyle(d.documentElement), win.getComputedStyle(d.body)].map((x) => x.backgroundColor).find(seenColor);
    if (bg) ops.push({ t: "box", ...r, fill: bg, rad: 0, sides: [] });
    const t = { ox: r.x + el.clientLeft, oy: r.y + el.clientTop, zoom: 1, view: { x: Math.max(0, r.x), y: Math.max(0, r.y), w: Math.min(W, r.w), h: Math.min(H, r.h) }, seen: cross(s.seen, r), from: ops.length, faint: s.faint, skip: true };
    walk(d.body, t);
    d.querySelectorAll("dialog[open]").forEach((x) => { // 가장 위에 뜨는 창
      if (!x.matches(":modal")) return;
      const back = win.getComputedStyle(x, "::backdrop").backgroundColor;
      if (seenColor(back)) { veil(t.from); ops.push({ t: "box", ...r, fill: back, rad: 0, sides: [] }); }
      walk(x, { ...t, skip: false });
    });
  }

  function face(cs, r, s) {
    const sides = ["Top", "Right", "Bottom", "Left"].map((n) => (cs[`border${n}Style`] === "none" || !seenColor(cs[`border${n}Color`]) ? null : { w: px(cs[`border${n}Width`]), c: cs[`border${n}Color`] }));
    const grad = /^linear-gradient/.test(cs.backgroundImage) ? cs.backgroundImage.match(/rgba?\([^)]+\)/g) : null;
    const fill = grad ? null : seenColor(cs.backgroundColor) ? cs.backgroundColor : null;
    const shadow = cs.boxShadow === "none" ? null : /^(rgba?\([^)]+\)) (-?[\d.]+)px (-?[\d.]+)px ([\d.]+)px (-?[\d.]+)px( inset)?/.exec(cs.boxShadow);
    if (!fill && !grad && !shadow && !sides.some((x) => x && x.w)) return;
    const on = cross(s.seen, r), solid = fill && /^rgb\(/.test(fill) && !s.faint;
    if (fill && !solid && on.w >= s.view.w * 0.95 && on.h >= s.view.h * 0.95) veil(s.from);
    ops.push({ t: "box", ...r, solid: solid ? on : null, fill, grad, sides, rad: radius(cs, r), shadow: shadow && seenColor(shadow[1]) ? { c: shadow[1], x: +shadow[2], y: +shadow[3], b: +shadow[4], s: +shadow[5], inset: !!shadow[6] } : null });
  }

  function radius(cs, r) {
    const v = cs.borderTopLeftRadius;
    return Math.min(/%/.test(v) ? (px(v) / 100) * r.w : px(v), r.w / 2, r.h / 2) || 0;
  }

  function line(cs, str, r, s) {
    const z = s.zoom;
    return { t: "text", seen: s.seen, str: cs.textTransform === "uppercase" ? str.toUpperCase() : str, ...r, font: `${cs.fontStyle} ${cs.fontWeight} ${px(cs.fontSize) * z}px ${cs.fontFamily}`, fill: cs.webkitTextFillColor || cs.color,
      sp: cs.letterSpacing === "normal" ? "0px" : cs.letterSpacing, deco: cs.textDecorationLine };
  }

  // 글 한 덩이 → 화면에 놓인 줄마다
  function text(n, cs, s) {
    const all = n.data;
    if (!/\S/.test(all)) return;
    const range = n.ownerDocument.createRange(), keep = cs.whiteSpace.startsWith("pre");
    const tidy = (x) => (keep ? x.replace(/\s+$/, "") : x.replace(/\s+/g, " ").trim());
    const at = (a, b) => { range.setStart(n, a); range.setEnd(n, b); return [...range.getClientRects()].filter((q) => q.width > 0); };
    const push = (a, b, q) => {
      const r = { x: q.left + s.ox, y: q.top + s.oy, w: q.width, h: q.height }, str = tidy(all.slice(a, b));
      if (str && r.y < s.view.y + s.view.h && r.y + r.h > s.view.y && r.x < s.view.x + s.view.w && r.x + r.w > s.view.x) ops.push(line(cs, str, r, s));
    };
    const from = keep ? 0 : all.search(/\S/), to = all.trimEnd().length; // 앞뒤 빈칸의 폭까지 재면 글이 밀린다
    const whole = at(from, to);
    if (!whole.length) return;
    if (new Set(whole.map((q) => Math.round(q.top))).size === 1) { push(from, to, { left: whole[0].left, top: whole[0].top, width: whole[whole.length - 1].right - whole[0].left, height: whole[0].height }); return; }
    let cur = null; // {a, b, q}
    const add = (a, b, q) => {
      if (cur && Math.abs(cur.q.top - q.top) < q.height / 2) { cur.b = b; cur.q = { left: cur.q.left, top: cur.q.top, height: cur.q.height, width: q.right - cur.q.left }; return; }
      if (cur) push(cur.a, cur.b, cur.q);
      cur = { a, b, q: { left: q.left, top: q.top, height: q.height, width: q.width } };
    };
    for (const m of all.matchAll(/\S+/g)) {
      const a = m.index, b = a + m[0].length, qs = at(a, b);
      if (qs.length === 1) add(a, b, qs[0]);
      else if (qs.length) for (let i = a; i < b; i++) { const q = at(i, i + 1)[0]; if (q) add(i, i + 1, q); }
    }
    if (cur) push(cur.a, cur.b, cur.q);
  }

  function picture(el, cs, r, seen) {
    const src = el.currentSrc || el.src;
    if (!src) return;
    let same = /^(data|blob):/.test(src);
    try { same = same || new URL(src).origin === location.origin; } catch {}
    const fit = cs.objectFit === "cover" ? "cover" : cs.objectFit === "contain" || cs.objectFit === "scale-down" ? "contain" : "fill";
    if (same) { ops.push({ t: "img", src, fit, ...r }); return; }
    const a = el.closest("[data-pic]"), id = driveId(src) || (a && a.getAttribute("data-pic")) || "";
    const v = cross(seen, r);
    if (v.w > 8 && v.h > 8 && holes.length < 24) holes.push({ id, fit, src, ...r, v, at: ops.length });
  }

  function svg(el, r, s) {
    if (r.w < 1 || r.h < 1) return;
    const c = el.cloneNode(true), from = [el, ...el.querySelectorAll("*")], to = [c, ...c.querySelectorAll("*")], win = el.ownerDocument.defaultView;
    from.forEach((n, i) => {
      if (n.localName === "style" || n.closest("foreignObject")) return;
      const cs = win.getComputedStyle(n);
      to[i].removeAttribute("class");
      if (i) to[i].setAttribute("style", SVG_PROPS.map((p) => { const v = cs.getPropertyValue(p); return v && v !== "none" && v !== "normal" || p === "fill" || p === "display" ? `${p}:${v}` : ""; }).filter(Boolean).join(";").replace(/url\("?[^"#)]*#([^")]+)"?\)/g, "url(#$1)"));
    });
    c.querySelectorAll("style, foreignObject, script").forEach((n) => n.remove());
    if (!c.getAttribute("viewBox")) c.setAttribute("viewBox", `0 0 ${el.clientWidth || r.w} ${el.clientHeight || r.h}`);
    const own = win.getComputedStyle(el);
    c.setAttribute("style", `fill:${own.fill};stroke:${own.stroke};stroke-width:${own.strokeWidth};stroke-linecap:${own.strokeLinecap};stroke-linejoin:${own.strokeLinejoin};font-family:${own.fontFamily.replace(/"/g, "'")};font-size:${own.fontSize}`);
    c.setAttribute("width", r.w);
    c.setAttribute("height", r.h);
    c.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    ops.push({ t: "img", src: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(c)), fit: "fill", ...r });
    const scale = el.getScreenCTM?.()?.a || 1; // 그림 안의 글 상자(HTML)는 위에 따로
    el.querySelectorAll("foreignObject").forEach((f) => { for (const n of f.children) walk(n, { ...s, zoom: scale }); });
  }
}

const dark = () => document.documentElement.dataset.theme === "dark" || (!document.documentElement.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);

// 판서 칸 뒤에 비치는 색 — 칸이 투명하면 바깥 칸에서
function backdrop(el) {
  for (let n = el; n; n = n.parentElement) {
    const cs = getComputedStyle(n), grad = /gradient/.test(cs.backgroundImage) ? (cs.backgroundImage.match(/rgba?\([^)]+\)/g) || []).find(seenColor) : null;
    if (grad || seenColor(cs.backgroundColor)) return grad || cs.backgroundColor;
  }
  return "transparent";
}

// 두 자리가 겹치는 곳
function cross(a, b) {
  const x = Math.max(a.x, b.x), y = Math.max(a.y, b.y);
  return { x, y, w: Math.max(0, Math.min(a.x + a.w, b.x + b.w) - x), h: Math.max(0, Math.min(a.y + a.h, b.y + b.h) - y) };
}

const loaded = new Map();
function image(src) {
  if (loaded.has(src)) return loaded.get(src);
  const p = new Promise((ok) => {
    const im = new Image();
    im.onload = () => ok(im);
    im.onerror = () => ok(null);
    im.src = src;
  });
  loaded.set(src, p);
  if (loaded.size > 300) loaded.delete(loaded.keys().next().value);
  return p;
}

// ---- 그리기 --------------------------------------------------------------------------------
function shape(g, o, d = 0) {
  g.beginPath();
  if (g.roundRect) g.roundRect(o.x + d, o.y + d, Math.max(0, o.w - 2 * d), Math.max(0, o.h - 2 * d), Math.max(0, (o.rad || 0) - d));
  else g.rect(o.x + d, o.y + d, o.w - 2 * d, o.h - 2 * d);
}

function paint(g, o) {
  if (o.t === "clip") { g.save(); shape(g, o); g.clip(); }
  else if (o.t === "fade") { g.save(); g.globalAlpha *= o.a; }
  else if (o.t === "end") g.restore();
  else if (o.t === "img") {
    if (!o.img) return;
    const nw = o.img.naturalWidth || o.img.width, nh = o.img.naturalHeight || o.img.height;
    if (!nw || !nh) return;
    if (!o.fit || o.fit === "fill") { g.drawImage(o.img, o.x, o.y, o.w, o.h); return; }
    const k = o.fit === "cover" ? Math.max(o.w / nw, o.h / nh) : Math.min(o.w / nw, o.h / nh), w = nw * k, h = nh * k;
    g.save();
    g.beginPath();
    g.rect(o.x, o.y, o.w, o.h);
    g.clip();
    g.drawImage(o.img, o.x + (o.w - w) / 2, o.y + (o.h - h) / 2, w, h);
    g.restore();
  } else if (o.t === "box") {
    g.save();
    const s = o.shadow;
    if (s && s.b === 0 && s.s) { shape(g, o, s.inset ? s.s / 2 : -s.s / 2); g.lineWidth = Math.abs(s.s); g.strokeStyle = s.c; g.stroke(); }
    let fill = o.fill;
    if (o.grad && o.grad.length) {
      fill = g.createLinearGradient(o.x, o.y, o.x, o.y + o.h);
      o.grad.forEach((c, i) => fill.addColorStop(o.grad.length > 1 ? i / (o.grad.length - 1) : 0, c));
    }
    if (fill) {
      if (s && s.b && !s.inset) { g.shadowColor = s.c; g.shadowBlur = s.b; g.shadowOffsetX = s.x; g.shadowOffsetY = s.y; }
      g.fillStyle = fill;
      shape(g, o);
      g.fill();
      g.shadowColor = "transparent";
    }
    const [a, b, c, d] = o.sides, even = o.sides.length && a && b && c && d && a.w === b.w && a.w === c.w && a.w === d.w && a.c === c.c && a.c === d.c && a.c === b.c;
    if (even && a.w) { shape(g, o, a.w / 2); g.lineWidth = a.w; g.strokeStyle = a.c; g.stroke(); }
    else o.sides.forEach((x, i) => {
      if (!x || !x.w) return;
      g.fillStyle = x.c;
      if (i === 0) g.fillRect(o.x, o.y, o.w, x.w);
      if (i === 1) g.fillRect(o.x + o.w - x.w, o.y, x.w, o.h);
      if (i === 2) g.fillRect(o.x, o.y + o.h - x.w, o.w, x.w);
      if (i === 3) g.fillRect(o.x, o.y, x.w, o.h);
    });
    g.restore();
  } else if (o.t === "text") {
    g.font = o.font;
    if ("letterSpacing" in g) g.letterSpacing = o.sp;
    g.fillStyle = o.fill;
    const m = g.measureText(o.str), up = m.fontBoundingBoxAscent || o.h * 0.8, down = m.fontBoundingBoxDescent || o.h * 0.2, y = o.y + (o.h - up - down) / 2 + up;
    g.fillText(o.str, o.x, y, Math.max(4, o.w + 1));
    if (o.deco && o.deco !== "none") g.fillRect(o.x, o.deco.includes("through") ? y - up * 0.32 : y + down * 0.35, Math.min(o.w, m.width), 1);
  }
}
