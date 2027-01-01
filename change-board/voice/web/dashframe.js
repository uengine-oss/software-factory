// 대시보드 화면 끼우기(약속 v1.33) — 같은 앱의 /dash/ 를 무대 · 옆 보드에 끼우고, 그 화면이 쓸 자료를 대신 읽고 보낸다.
// - 접속 키는 여기(바깥 화면)에만 있다: 끼운 화면은 window.parent.__cbHost 를 부를 뿐, 주소에도 코드에도 키가 없다.
// - 무대와 옆 보드가 한 번 읽은 것을 나눠 쓴다. 바뀐 칸만 받는다(칸마다 지문 — voicefront/dash.py).
// - 보내기는 POST api/board/action 하나(voicefront/boardactions.py — 서버가 권한 · 단계 · 되돌리기 어려운 확인을 다시 본다).
const SHARE_MS = 5000; // 두 화면의 1분 읽기가 이 안에 겹치면 한 번만
const STALE_MS = 60000;
const PENDING_MS = 6000; // 보낸 줄이 처리될 때까지 짧게 다시 읽는 간격(길어야 PENDING_MAX 번 — 수집기가 꺼져 있으면 그 뒤는 1분마다)
const PENDING_MAX = 30;

export class DashHost {
  // fetchJson(path, {auto}) · postJson(path, body) — app.js 가 접속 키 머리글을 붙인다. onVideo(d) = 앞단의 영상 팝업. tv(이름 → 틀) = 저널 TV 모드가 쓰는 것(tvtalk.js)
  constructor({ fetchJson, postJson, onVideo, tv }) {
    Object.assign(this, { fetchJson, postJson });
    this.onPicture = null; // (이름, {id, name, i, n, key, req} | null) — 그림 보기에 띄운 그림이 바뀜(pictures.js)
    this.pic = null; // (번호, 원본까지, change) → 앞단이 찾아 준 그림(pictures.js)
    this.frames = {};
    this.parts = {};
    this.hashes = {};
    this.last = null;
    this.busy = null;
    this.reads = 0;
    const f = (name) => this.frames[name] || {};
    window.__cbHost = {
      read: () => this.read(),
      docs: async (key, auto) => this._ok(await fetchJson("api/dash/docs?key=" + encodeURIComponent(key), { auto })).docs,
      atlas: async (repo, name) => {
        const r = await fetchJson(`api/dash/atlas?repo=${encodeURIComponent(repo)}&name=${encodeURIComponent(name)}`);
        if (!r.ok && r.absent) throw Object.assign(new Error(r.summary), { code: "absent" }); // 아직 없는 것과 읽지 못한 것을 가른다(dashboard/sheets.js atlasDoc 과 같게)
        return this._ok(r).data;
      },
      send: async (ev) => {
        const r = this._ok(await postJson("api/board/action", { key: ev.key, kind: ev.kind, text: ev.text || "", confirmed: ev.confirmed === true }));
        this.last = null; // 방금 보낸 줄이 곧바로 보이게
        this._follow(PENDING_MAX);
        return { row: r.row };
      },
      idle: (name) => f(name).idle ? f(name).idle() : false,
      data: (name, counts) => f(name)._data?.(counts),
      opened: (name, key) => f(name).on?.onOpen?.(key),
      closed: (name, key) => f(name).on?.onClose?.(key),
      moved: (name, label) => f(name).on?.onMoved?.(label),
      escape: (name) => f(name).on?.onEscape?.(),
      pic: (id, original, key) => (this.pic ? this.pic(id, original, key) : Promise.resolve({ why: "none" })),
      picture: (name, st) => this.onPicture?.(name, st),
      video: (d) => (onVideo ? (onVideo(d), true) : false),
      tv: tv ? tv((name) => this.frames[name]) : null,
    };
  }

  _ok(r) {
    if (!r || r.ok !== true) throw new Error((r && (r.summary || r.detail)) || "앞단이 답하지 않아요.");
    return r;
  }

  // 보낸 줄에 결과가 적힐 때까지 보이는 화면을 짧게 다시 읽는다(사건 줄의 여섯째 칸 = 처리 시각)
  _follow(left) {
    clearTimeout(this.timer);
    if (left <= 0) return;
    this.timer = setTimeout(() => {
      if (this.last && !(this.last.d.events || []).some((row) => !row[5])) return;
      this.last = null;
      for (const fr of Object.values(this.frames)) if (!fr.idle()) fr.refresh();
      this._follow(left - 1);
    }, PENDING_MS);
  }

  read() {
    if (this.busy) return this.busy;
    if (this.last && Date.now() - this.last.at < SHARE_MS) return Promise.resolve(this.last.d);
    const have = Object.entries(this.hashes).map(([k, h]) => k + ":" + h).join(",");
    this.busy = this.fetchJson("api/dash/read?have=" + encodeURIComponent(have), { auto: true }).then((r) => {
      this._ok(r);
      this.reads++;
      const parts = {};
      for (const k of Object.keys(r.hashes)) parts[k] = k in r.parts ? r.parts[k] : this.parts[k];
      this.parts = parts;
      this.hashes = r.hashes;
      const d = { snapshot: parts, events: r.events, roles: r.roles, kinds: r.kinds, why: r.why, me: r.me };
      this.last = { at: Date.now(), d };
      return d;
    }).finally(() => { this.busy = null; });
    return this.busy;
  }
}

const theme = () => document.documentElement.dataset.theme || "light";

export class DashFrame {
  // on: onOpen(key) · onClose(key) · onMoved(보기 이름) · onEscape() · onData(단계마다 수) · busy()(가려져 있어도 읽을 까닭)
  constructor(name, host, mount, on = {}) {
    this.name = name;
    this.host = host;
    this.on = on;
    this.want = null;
    this.readAt = 0;
    this.hold = false; // 이 화면 위에 판서하는 동안 — 다시 읽지 않는다(marks.js)
    this.el = document.createElement("iframe");
    Object.assign(this.el, { name, className: "dash-frame", title: "change 보드" });
    mount.appendChild(this.el);
    this.ready = new Promise((ok) => { this._ready = ok; });
    host.frames[name] = this;
    new MutationObserver(() => this.embed?.theme(theme())).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    // 가려졌다가 다시 보이면 — 오래된 자료면 곧바로 다시 읽음
    if (window.IntersectionObserver) new IntersectionObserver((es) => {
      if (es.some((e) => e.isIntersecting) && this.readAt && Date.now() - this.readAt > STALE_MS) this.refresh();
    }).observe(this.el);
  }

  get embed() {
    try { return this.el.contentWindow?.__cbEmbed || null; } catch { return null; }
  }

  start() {
    if (!this.el.src) this.el.src = "dash/?theme=" + theme();
    return this.ready;
  }

  _data(counts) {
    this.readAt = Date.now();
    this._ready();
    this.on.onData?.(counts);
  }

  idle() {
    return this.hold || document.hidden || !(this.el.getClientRects().length || this.on.busy?.());
  }

  // 그 보기로 — 자료를 다 읽은 뒤에 돌아온다(읽지 못하면 끼운 화면이 까닭을 보인다)
  async show(view, filter) {
    this.want = { view, filter };
    this.start();
    await Promise.race([this.ready, new Promise((ok) => setTimeout(ok, 12000))]);
    if (this.want && this.want.view === view && this.want.filter === filter) this.embed?.show(view, filter || {});
  }

  mark(ids) { return this.embed ? this.embed.mark(ids) : { found: [], missing: ids }; }
  clear() { this.embed?.clear(); }
  pick(key) { this.embed?.pick(key); }
  zoom(k) { this.embed?.zoom(k); }
  get pictures() { return this.embed?.picture?.() || null; } // 그 화면의 그림 보기(dashboard/pics.js)
  where() { return this.embed?.where?.() || null; } // 지금 보고 있는 자리(보기 · 연 카드 · 아키텍처)
  close() { this.embed?.close(); }
  refresh() { if (this.hold) return; if (this.el.src) this.embed?.refresh(); else this.start(); }
}
