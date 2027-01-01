"""(weekly-briefing-by-persona) 주간 보고 — 고르기 · 엮기 · 시간 맞추기 · 비공개 나누기 · 그 자리에서 읽기 · 큐카드 쓰기 · 한가할 때 준비.

지어낸 노트 앱 장부와 임시 상태 폴더로만 돈다. 모델은 정해 둔 답을 주는 가짜 명령, 목소리 서버는 가짜 서버로 바꾼다.
"""
import importlib.util
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import wave
from unittest import mock

import helpers as H  # 수집기 자리도 sys.path 에 넣는다
from changeboard import briefing as b, briefmake as mk, briefvoice as bv, config
from changeboard.core import iso

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOW = 1798600000.0


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def change(key, stage="종료", days=1.0, title="", **kw):
    at = iso(NOW - days * 86400)
    when = {"reviewRequest": at} if stage == b.REVIEW else {"pr": {"mergedAt": at}}
    return {"key": key, "repoShort": key.split("/")[0], "stage": stage, "title": title or key, "videos": [], "results": {"items": [{"kind": "결과"}] if stage == b.REVIEW else []}, **when, **kw}


def val(user, time_=3, risk=3, **kw):
    return {"ai": {"scores": {"user": user, "time": time_, "risk": risk}, "why": {"user": "찾는 시간이 줄어든다"}}, **kw}


def card(key, fp="a" * 12, n=5, core=3, levels=("sum",), say=None, **kw):
    beats = lambda c: [{"id": "%s%d" % (c, i + 1), "cap": "%s 문장 %d 입니다 " % (key, i) + "가" * 30, "say": (say or "%s 읽는 글 %d ") % (key, i) + "가" * 30, "show": None, "focus": [], "core": i < core} for i in range(n)]  # noqa: E731
    return {"v": 1, "key": key, "fp": fp, "madeAt": iso(NOW), "title": "제목 " + key, "line": "", "sources": [], "levels": {x: {"beats": beats(x[0]), "shows": [], "points": [], "diagram": None} for x in levels}, **kw}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.repos = os.path.join(self.dir, "repos.json")
        with open(self.repos, "w") as f:
            json.dump({"repos": [{"short": "notes"}, {"short": "vault", "customer_private": True}]}, f)
        for k, v in {"STATE_DIR": self.dir, "REPOS_FILE": self.repos, "SNAPSHOT_FILE": os.path.join(self.dir, "snapshot.json")}.items():
            p = mock.patch.object(config, k, v)
            p.start()
            self.addCleanup(p.stop)

    def deck(self, changes, vals, minutes=10, local=True, **kw):
        pub = b.parts(changes, vals, NOW)
        prv = b.parts(changes, vals, NOW, private=True) if local else None
        return b.deck(pub, prv, 0 if local else b.hidden_count(changes, vals, NOW), minutes, {c["key"]: c["stage"] for c in changes}, **kw)

    def ids(self, d):
        return [s["id"] for s in d["scenes"]]


class PickTest(Base):
    def test_week_and_order(self):
        cs = [change("notes/old", days=8), change("notes/small", days=2), change("notes/big", days=5), change("notes/wait", b.REVIEW, days=0.1), change("notes/doing", "구현 중", days=1),
              change("notes/late-record", days=20, archivedAt=iso(NOW - 3600)), change("notes/nothing-yet", b.REVIEW, results={"items": []})]
        vs = {"notes/small": val(2), "notes/big": val(13), "notes/wait": val(8), "notes/nothing-yet": val(21)}
        got = b.pool(cs, vs, NOW)
        self.assertEqual([x["key"] for x in got], ["notes/big", "notes/wait", "notes/small"])     # 이레 밖 · 하는 중 · 기록만 늦게 닫은 옛일 · 검수를 기다리지만 볼 결과가 없는 일은 빠진다
        self.assertEqual(got[0]["bv"], 19)

    def test_same_score_newer_first(self):
        cs = [change("notes/a", days=3), change("notes/b", days=1)]
        self.assertEqual([x["key"] for x in b.pool(cs, {k["key"]: val(5) for k in cs}, NOW)], ["notes/b", "notes/a"])

    def test_follow_up_folds_into_the_bigger(self):
        cs = [change("notes/share"), change("notes/share-fix"), change("notes/x")]
        vs = {"notes/share": val(13), "notes/share-fix": val(3, chain=["notes/share"]), "notes/x": val(5)}
        big, _ = b.arrange(b.pool(cs, vs, NOW), {})
        self.assertEqual([x["key"] for x in big], ["notes/share", "notes/x"])
        self.assertEqual([x["key"] for x in big[0]["folds"]], ["notes/share-fix"])

    def test_plan_meets_the_ledger(self):
        """짜 둔 차례 뒤에 끝난 큰 일은 점수로 자리를 찾고, 이레를 벗어난 일은 빠진다."""
        cs = [change("notes/a"), change("notes/b"), change("notes/new"), change("notes/tiny")]
        vs = {"notes/a": val(13), "notes/b": val(8), "notes/new": val(12), "notes/tiny": val(1)}
        plan = {"v": 1, "known": ["notes/a", "notes/b", "notes/gone"], "big": [{"key": "notes/a"}, {"key": "notes/gone"}, {"key": "notes/b"}], "rest": [{"name": "글", "items": [{"key": "notes/gone", "line": "-"}]}]}
        big, rest = b.arrange(b.pool(cs, vs, NOW), plan)
        self.assertEqual([x["key"] for x in big], ["notes/a", "notes/new", "notes/b"])
        self.assertEqual([(g["name"], [r["key"] for r in g["items"]]) for g in rest], [("이어서 끝난 일", ["notes/tiny"])])

    def test_plan_is_drawn_again_when_a_seen_work_turns_private(self):
        """차례를 짤 때 본 일이 나중에 고객 비공개가 되면 다시 짠다 — 여는 말에 그 일의 내용이 남아 있을 수 있다. 그때 모델이 골라 가린 일은 까닭이 아니다(끝없이 다시 짜지 않게)."""
        plan = {"v": 1, "at": mk.iso(NOW), "known": ["notes/a", "notes/b"], "customer": []}
        items = [{"key": "notes/a"}]
        self.assertEqual(mk.plan_due(items, plan, NOW), "")
        b.hush(["notes/b"])
        self.assertIn("비공개", mk.plan_due(items, plan, NOW))
        self.assertEqual(mk.plan_due(items, {**plan, "customer": ["notes/b"]}, NOW), "")

    def test_every_work_appears_once(self):
        cs = [change("notes/w%02d" % i) for i in range(30)]
        vs = {c["key"]: val(1 + i % 13) for i, c in enumerate(cs)}
        d = self.deck(cs, vs)
        seen = [s["key"] for s in d["scenes"] if s["kind"] == "work"] + [r["key"] for s in d["scenes"] if s["kind"] == "rest" for g in s["groups"] for r in g["items"]]
        self.assertEqual(sorted(seen), sorted(c["key"] for c in cs))


class DeckTest(Base):
    def some(self, n=8, beats=8):
        cs = [change("notes/w%d" % i) for i in range(n)]
        vs = {c["key"]: val(13 - i) for i, c in enumerate(cs)}
        b.write_json(os.path.join(b.root(), "plan.json"), {"v": 1, "known": [c["key"] for c in cs], "big": [{"key": c["key"]} for c in cs], "rest": []})
        for c in cs:
            b.save_card(card(c["key"], n=beats, core=5), False, NOW)
        return cs, vs

    def test_time_budget(self):
        cs, vs = self.some()
        long, short, tiny = (self.deck(cs, vs, m) for m in (15, 5, 2))
        works = lambda d: [s for s in d["scenes"] if s["kind"] == "work"]  # noqa: E731
        self.assertEqual(len(works(long)), 8)
        self.assertLessEqual(short["secs"], 5 * 60)
        self.assertTrue(all(x["core"] for x in works(short)[-1]["levels"]["sum"]["beats"]))          # 뒤의 일은 꼭 남길 문장만
        self.assertGreaterEqual(len(works(short)[0]["levels"]["sum"]["beats"]), len(works(short)[-1]["levels"]["sum"]["beats"]))
        self.assertEqual(len(works(tiny)), b.KEEP_SCENES)
        cut = next(s for s in tiny["scenes"] if s["kind"] == "rest")["groups"][0]
        self.assertEqual((cut["name"], len(cut["items"])), ("시간에 맞춰 줄인 일", 5))                   # 줄여도 사라지지 않는다

    def test_group_words_point_at_their_own_group(self):
        """묶음 말은 차례를 짤 때의 묶음을 짚는다 — 시간을 줄여 앞에 묶음이 끼거나, 비어서 빠진 묶음이 있어도."""
        cs, vs = self.some()
        cs += [change("notes/x"), change("notes/y")]
        vs.update({"notes/x": val(1), "notes/y": val(1)})
        plan = b.load_plan()
        b.write_json(os.path.join(b.root(), "plan.json"), {**plan, "known": plan["known"] + ["notes/x", "notes/y"], "rest": [
            {"name": "화면", "items": [{"key": "notes/x", "line": "화면"}]}, {"name": "사라진 묶음", "items": [{"key": "notes/gone", "line": "-"}]}, {"name": "동기화", "items": [{"key": "notes/y", "line": "동기화"}]}]})
        groups = next(s for s in self.deck(cs, vs, 2)["scenes"] if s["kind"] == "rest")["groups"]
        self.assertEqual([(g["name"], g["n"]) for g in groups], [("시간에 맞춰 줄인 일", None), ("화면", 0), ("동기화", 2)])

    def test_no_card_yet_uses_the_ledger(self):
        cs = [change("notes/a", b.REVIEW, videos=[{"id": "abc123", "label": "데모"}, {"id": "def456", "label": "설명"}])]
        d = self.deck(cs, {"notes/a": val(8)})
        s = d["scenes"][1]
        self.assertFalse(s["ready"])
        self.assertEqual((s["about"], s["stageNote"], s["levels"]["detail"]["video"]["id"], s["levels"]["how"]["video"]["id"]), ("찾는 시간이 줄어든다", "아직 반영 전", "abc123", "def456"))
        self.assertEqual(s["levels"]["sum"]["shows"][0], {"kind": "yt", "video": "abc123", "from": 0, "to": 0, "alt": "데모"})
        self.assertEqual(b.say_of(*s["levels"]["sum"]["beats"][0]["voice"].split("/")), (b.LINES["wait"][1], False))

    def test_merge_that_stopped_is_told_as_such(self):
        """병합하다 멈춘 일 — 병합한 때가 없으니 검수를 요청한 때로 세고, 아직 반영되지 않았다고 보인다."""
        c = change("notes/a", b.REVIEW, days=2)
        d = self.deck([{**c, "stage": "병합 실패", "pr": {"state": "OPEN"}}, {**c, "key": "notes/none", "stage": "병합 실패", "results": {}}], {"notes/a": val(8)})
        self.assertEqual([(s["id"], s["stageNote"]) for s in d["scenes"] if s["kind"] == "work"], [("notes/a", "병합하다 멈춤")])

    def test_video_kind_is_the_ledgers_last_word(self):
        """「데모(설명 자막)」처럼 두 말이 다 든 이름표 — 수집기가 가르는 대로(뒤에 온 말이 종류)."""
        vs = [{"id": "h1", "label": "데모 뒤 구현 설명"}, {"id": "d1", "label": "설명을 곁들인 데모"}]
        self.assertEqual([b.pick_video(vs, k)["id"] for k in ("데모", "설명")], ["d1", "h1"])
        self.assertIsNone(b.pick_video([{"id": "x", "label": "영상"}], "데모"))

    def test_facts_come_from_the_ledger_not_the_card(self):
        cs = [change("notes/a", b.REVIEW)]
        b.save_card(card("notes/a"), False, NOW)
        pub = b.parts(cs, {"notes/a": val(8)}, NOW)
        now, later = b.deck(pub, stages={"notes/a": b.REVIEW}), b.deck(pub, stages={"notes/a": "종료"})
        self.assertEqual([d["scenes"][1]["stageNote"] for d in (now, later)], ["아직 반영 전", ""])

    def test_past_edition(self):
        cs, vs = self.some(3)
        b.save_edition(b.parts(cs, vs, NOW), None, NOW)
        b.save_card(card("notes/w0", fp="b" * 12, say="고친 글 %s %d "), False, NOW + 9)           # 그 뒤 새로 쓴 큐카드
        day = b.editions()[0]
        old = b.deck(b.load_edition(day), edition=day)
        self.assertNotIn("고친 글", json.dumps(old, ensure_ascii=False))                            # 지난 보고는 그때의 글 그대로
        self.assertIn("고친 글", json.dumps(self.deck(cs, vs), ensure_ascii=False))
        self.assertIsNone(b.load_edition("../../plan"))


class PrivateTest(Base):
    def setUp(self):
        super().setUp()
        self.cs = [change("notes/a", title="노트 찾기"), change("notes/b", title="휴지통"), change("vault/big", title="고객 금고"), change("vault/low", title="고객 표")]
        self.vs = {"notes/a": val(13), "notes/b": val(5), "vault/big": val(8), "vault/low": val(1)}
        b.save_card(card("vault/big"), True, NOW)

    def test_local_sees_in_order_and_low_ones_fold(self):
        d = self.deck(self.cs, self.vs)
        self.assertEqual(self.ids(d), ["open", "notes/a", "vault/big", "notes/b", "rest", "close"])
        self.assertTrue(d["scenes"][2]["private"])
        self.assertEqual([(g["private"], [r["key"] for r in g["items"]]) for g in d["scenes"][4]["groups"]], [(True, ["vault/low"])])     # 공개 큰 일보다 점수가 낮은 비공개 일은 큰 일 자리에 오르지 않는다

    def test_outside_gets_only_the_count(self):
        out = json.dumps(self.deck(self.cs, self.vs, local=False), ensure_ascii=False)
        self.assertNotIn("vault", out)
        self.assertNotIn("고객", out)
        self.assertEqual(json.loads(out)["scenes"][0]["hidden"], 2)

    def test_files_apart(self):
        self.assertTrue(os.path.isdir(os.path.join(self.dir, "briefing", "private", "cards", "vault--big")))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "briefing", "cards", "vault--big")))

    def test_customer_work_in_an_open_repo(self):
        """공개 저장소의 일이라도 특정 고객의 일이면 비공개로 — 밖에서는 건수만, 모델이 고른 이름은 남기지 않는다."""
        b.write_json(os.path.join(b.root(), "plan.json"), {"v": 1, "known": ["notes/a", "notes/b"], "big": [{"key": "notes/a"}, {"key": "notes/b"}], "customer": ["notes/b"]})
        d = self.deck(self.cs, self.vs, local=False)
        self.assertNotIn("휴지통", json.dumps(d, ensure_ascii=False))
        self.assertEqual(d["scenes"][0]["hidden"], 3)

    def test_who_is_private(self):
        b.write_json(os.path.join(b.root(), "plan.json"), {"v": 1, "customer": ["notes/for-one-customer"]})
        self.assertEqual([b.is_private(k) for k in ("vault/unlock", "notes/for-one-customer", "notes/a", "open", "")], [True, True, False, False, False])

    def test_past_report_hides_what_was_hushed_later(self):
        """남길 때는 공개였지만 나중에 특정 고객의 일로 가려진 것 — 지난 보고를 열어도 비공개로 다루고, 차례를 다시 짜도 그대로다."""
        k = "notes/for-one-customer"
        cs = [change("notes/a", days=1), change(k, days=2)]
        b.save_card(card(k), False, NOW)
        b.save_card(card(b.OPEN, say="여는 말에 고객 이야기 %s %d"), False, NOW)
        b.save_edition(b.parts(cs, {"notes/a": val(8), k: val(13)}, NOW), None, NOW)
        old = b.load_edition(b.editions()[0])
        self.assertIs(b.hushed(old, None)[0], old)
        b.hush([k])
        b.write_json(os.path.join(b.root(), "plan.json"), {"v": 1, "customer": []})        # 그 뒤에 다시 짠 차례에는 그 일이 없다
        pub, prv = b.hushed(old, None)
        out = b.deck(pub, None, prv["total"])
        self.assertEqual((prv["total"], self.ids(out)), (1, ["open", "notes/a", "rest", "close"]))
        self.assertFalse([x for x in ("for-one-customer", "고객 이야기") if x in json.dumps(out, ensure_ascii=False)])
        mine = b.deck(pub, prv)                                                            # 이 맥에서는 비공개 장면으로
        s = next(x for x in mine["scenes"] if x["id"] == k)
        self.assertTrue(s["private"] and s["ready"])
        v = s["levels"]["sum"]["beats"][0]["voice"]
        self.assertEqual((v[:4], b.say_of(*v.split("/"))[1]), ("prv/", True))
        self.assertEqual(b.say_of(*v.replace("prv/", "pub/").split("/")), (None, True))    # 공개 쪽에는 남지 않는다

    def test_card_written_with_a_hushed_work_is_taken_back(self):
        """큰 일의 원고는 묶은 일의 문서까지 보고 쓴다 — 묶은 일이 나중에 가려지면 그 원고도 지금 보고 · 지난 보고 · 읽기에서 거둔다."""
        k, fix = "notes/a", "notes/a-for-customer"
        cs = [change(k, days=2), change(fix, days=1)]
        vs = {k: val(13), fix: val(3, chain=[k])}
        b.save_card({**card(k, fp="b" * 12, say="고객 이야기 %s %d"), "folds": [fix]}, False, NOW)
        b.save_card(card("notes/other"), False, NOW)
        day = b.save_edition(b.parts(cs, vs, NOW), None, NOW)
        at = next(s for s in self.deck(cs, vs, local=False)["scenes"] if s["id"] == k)["levels"]["sum"]["beats"][0]["voice"]
        self.assertTrue(b.say_of(*at.split("/"))[0])
        b.hush([fix])
        for d in (self.deck(cs, vs, local=False), b.deck(*b.hushed(b.load_edition(day), None))):
            s = next(s for s in d["scenes"] if s["id"] == k)
            self.assertFalse(s["ready"] or "고객 이야기" in json.dumps(d, ensure_ascii=False))
        self.assertIsNone(b.say_of(*at.split("/"))[0])
        self.assertTrue(b.now_of("notes/other"))

    def test_card_that_does_not_say_what_it_was_written_from_is_not_used(self):
        b.save_card(card("notes/a", fp="b" * 12), False, NOW)
        self.assertEqual(b.load_card("notes/a", "b" * 12)["folds"], [])
        p = os.path.join(b.root(), "cards", b.slug("notes/a"), "b" * 12 + ".json")
        d = b.read_json(p)
        d.pop("folds")
        b.write_json(p, d)
        self.assertIsNone(b.load_card("notes/a", "b" * 12))

    def test_broken_private_list_stops_everything(self):
        """무엇이 비공개인지 읽지 못하면 아무것도 내주지 않고, 깨진 목록을 덮어쓰지도 않는다."""
        cs, vs = [change("notes/a")], {"notes/a": val(5)}
        b.hush(["notes/a"])
        p = os.path.join(b.root(), "hushed.json")
        for broken in ("[\"notes/a\"", "{}"):
            with open(p, "w", encoding="utf-8") as f:
                f.write(broken)
            for go in (lambda: self.deck(cs, vs, local=False), lambda: b.hush(["notes/b"]), lambda: b.is_private("notes/a")):
                self.assertRaises(ValueError, go)
            with open(p, encoding="utf-8") as f:
                self.assertEqual(f.read(), broken)

    def test_two_people_keep_their_own_place(self):
        with mock.patch.object(b, "read_json", side_effect=lambda p, d=None, real=b.read_json: (time.sleep(0.02), real(p, d))[1]):   # 읽고 쓰는 사이를 벌려
            ts = [threading.Thread(target=b.note_seen, args=("p%d" % i, {"scene": "s%d" % i}, NOW)) for i in range(6)]
            [t.start() for t in ts]
            [t.join() for t in ts]
        self.assertEqual([b.seen("p%d" % i)["scene"] for i in range(6)], ["s%d" % i for i in range(6)])

    def test_say_of_only_reads_cards(self):
        self.assertEqual(b.say_of("prv", "vault--big", "a" * 12, "s1")[1], True)
        for bad in (("pub", "vault--big", "a" * 12, "s1"), ("prv", "../private/cards/vault--big", "a" * 12, "s1"), ("prv", "vault--big", "../x", "s1"), ("zzz", "vault--big", "a" * 12, "s1"), ("line", "-", "-", "아무 글")):
            self.assertIsNone(b.say_of(*bad)[0], bad)


class ChannelTest(unittest.TestCase):
    def test_no_channel_asks_nothing(self):
        """받을 채널이 없으면(비움 · none) 영상의 채널을 바깥에 묻지도 않는다."""
        for v in ("", "none"):
            with mock.patch.dict(os.environ, {"VOICE_REVIEW_CHANNELS": v}), mock.patch.object(mk, "env", return_value=""), mock.patch.object(mk, "run") as run:
                self.assertRaises(mk.Fail, mk.fetch, "demoVideo01", tempfile.gettempdir())
            run.assert_not_called()


class VoiceTest(Base):
    def setUp(self):
        super().setUp()
        self.srv = load("persona_stub", "voice/tests/fixtures/persona_stub.py").PersonaStub(cps=60)
        self.addCleanup(self.srv.close)
        p = mock.patch.dict(os.environ, {"VOICE_PERSONA_TTS_URL": self.srv.url})
        p.start()
        self.addCleanup(p.stop)
        bv._up["at"] = 0.0

    def test_once_per_text(self):
        with mock.patch.object(bv, "WAIT", 5):
            ts = [threading.Thread(target=bv.speak, args=("같은 문장입니다",)) for _ in range(3)]
            [t.start() for t in ts], [t.join() for t in ts]
        self.assertEqual(self.srv.said, ["같은 문장입니다"])
        with wave.open(bv.speak("같은 문장입니다")) as w:
            self.assertEqual((w.getframerate(), w.getnchannels(), w.getsampwidth()), (24000, 1, 2))

    def test_private_sound_stays_apart(self):
        self.assertIn(os.path.join("briefing", "private", "voice"), bv.speak("비공개 문장", True))

    def test_leaving_stops_the_sentence_and_the_next_one_goes_on(self):
        self.srv.delay = 5
        q, t0, got = bv.Quit(), time.time(), []

        def say():
            try:
                bv.speak("오래 걸리는 문장입니다.", quit=q)
            except bv.NoVoice as e:
                got.append(str(e))
        th = threading.Thread(target=say)
        th.start()
        time.sleep(0.4)
        q()
        th.join(3)
        self.assertTrue(got and time.time() - t0 < 3)
        self.srv.delay = 0
        self.assertTrue(os.path.isfile(bv.speak("다음 문장입니다.")))
        self.assertFalse(os.path.isfile(bv.path_of("오래 걸리는 문장입니다.")))

    def test_broken_leaves_nothing(self):
        self.srv.broken = True
        with self.assertRaises(bv.NoVoice):
            bv.speak("끊기는 문장입니다")
        self.assertEqual(os.listdir(os.path.join(b.root(), "voice")), [])

    def test_down_and_not_this_mac(self):
        self.srv.up = False
        self.assertFalse(bv.alive())
        with self.assertRaises(bv.NoVoice):
            bv.speak("꺼진 서버")
        with mock.patch.dict(os.environ, {"VOICE_PERSONA_TTS_URL": "http://tts.example.com:7862"}):
            bv._up["at"] = 0.0
            self.assertFalse(bv.alive())
            with self.assertRaises(bv.NoVoice):
                bv.speak("밖으로 보내지 않는다")
        self.assertEqual(self.srv.said, [])

    def test_prune(self):
        p, q = bv.speak("오래된 문장"), bv.speak("새 문장")
        os.utime(p, (NOW - bv.KEEP - 9, NOW - bv.KEEP - 9))
        os.utime(q, (NOW, NOW))
        bv.prune(NOW)
        self.assertEqual((os.path.exists(p), os.path.exists(q)), (False, True))


# ---- 큐카드 쓰기 --------------------------------------------------------------------------------------------

DOCS = {"proposal": "# 빠른 찾기\n노트가 많아지면 목록을 내려가며 찾는 데 시간이 걸린다.\n이제 어느 화면에서든 찾기 창을 연다.\n제목과 본문을 함께 찾는다.",
        "record": "## 결과\n가까운 노트부터 보인다. 오타가 있으면 찾지 못한다.\n\n## 승인\n승인함 — 이 절은 재료가 아니다", "design": "", "specs": ""}


def beat(i, cap, quote, src="proposal", **kw):
    return {"cap": cap, "say": cap, "point": 0, "core": True, "from": src, "quote": quote, **kw}


GOOD = [beat(0, "노트가 많아지면 찾는 데 시간이 걸렸습니다.", "목록을 내려가며 찾는 데 시간이 걸린다."), beat(1, "이제 어느 화면에서든 찾기 창을 엽니다.", "이제 어느 화면에서든 찾기 창을 연다."),
        beat(2, "제목과 본문을 함께 찾습니다.", "제목과 본문을 함께 찾는다."), beat(3, "가까운 노트부터 보입니다.", "가까운 노트부터 보인다.", "record")]
MODEL = r'''
import json, os, sys
prompt = sys.stdin.read()
d = os.path.dirname(os.path.abspath(__file__))
kind = "check" if "틀린 문장만 골라" in prompt else "fix" if "고칠 문장" in prompt and '"fix"' in prompt else "plan" if "차례를 짭니다" in prompt else "write"
with open(os.path.join(d, "calls.jsonl"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"kind": kind, "prompt": prompt}, ensure_ascii=False) + "\n")
p = os.path.join(d, kind + ".json")
seq = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else [{"bad": []}]
out = seq.pop(0) if len(seq) > 1 else seq[0]
json.dump(seq, open(p, "w", encoding="utf-8"), ensure_ascii=False)
print(json.dumps({"result": json.dumps(out, ensure_ascii=False), "total_cost_usd": 0.5, "is_error": False}, ensure_ascii=False))
'''


class MakeBase(Base):
    def setUp(self):
        super().setUp()
        self.Book = mk.Book
        self.fake = os.path.join(self.dir, "fake")
        os.makedirs(self.fake)
        exe = H.write_exe(os.path.join(self.fake, "claude"), "#!/usr/bin/env python3\n" + MODEL)
        p = mock.patch.dict(os.environ, {"BRIEFING_%s_CLAUDE" % k: exe for k in ("PLAN", "WRITE", "FIX", "CHECK")})
        p.start()
        self.addCleanup(p.stop)
        self.docs = dict(DOCS)
        self.changes = [change("notes/quick-search", title="빠른 찾기"), change("notes/b", title="휴지통"), change("notes/c", title="그림"), change("vault/big", title="고객 금고")]
        self.vals = {"notes/quick-search": val(13), "notes/b": val(8), "notes/c": val(5), "vault/big": val(8)}

    def answer(self, kind, *seq):
        with open(os.path.join(self.fake, kind + ".json"), "w", encoding="utf-8") as f:
            json.dump(list(seq), f, ensure_ascii=False)

    def calls(self, kind=None):
        try:
            with open(os.path.join(self.fake, "calls.jsonl"), encoding="utf-8") as f:
                rows = [json.loads(x) for x in f]
        except OSError:
            rows = []
        return [r for r in rows if kind in (None, r["kind"])]

    def book(self, now=None):
        return self.Book(now or time.time(), read=lambda c, d: self.docs[d], snap={"changes": [dict(c, pr={"mergedAt": iso(time.time() - 3600)}) for c in self.changes]}, vals=self.vals)

    def written(self, beats):
        return {"title": "어디서나 바로 찾기", "line": "모든 노트를 한 창에서 찾습니다", "shots": [], "sum": {"points": ["한 창에서 찾기"], "beats": beats}}

    def make(self, *seq, checks=({"bad": []},), key="notes/quick-search", **kw):
        self.answer("write", *seq)
        self.answer("check", *checks)
        self.log = []
        return mk.make(self.book(), only=(key,), force=True, log=self.log.append, **kw)

    def now_card(self, key="notes/quick-search", prv=False):
        return b.load_card(key, b.now_of(key, prv).get("fp"), prv)


class MakeTest(MakeBase):
    def test_writes_a_card_with_sources(self):
        self.assertEqual(self.make(self.written(GOOD)), ["notes/quick-search"])
        c = self.now_card()
        self.assertEqual([x["cap"] for x in c["levels"]["sum"]["beats"]], [x["cap"] for x in GOOD])
        self.assertEqual([x["label"] for x in c["sources"]], ["제안서", "기록"])
        self.assertTrue(all(x["quote"] and x["from"] for x in c["levels"]["sum"]["beats"]) and c["madeAt"] and c["folds"] == [])
        self.assertNotIn("이 절은 재료가 아니다", self.calls("write")[0]["prompt"])

    def test_sentence_without_a_real_quote_is_dropped(self):
        made_up = beat(4, "찾는 시간이 절반으로 줄었습니다.", "찾는 시간이 절반으로 줄었다", "record")
        self.answer("fix", {"fix": [], "drop": ["s5"]})
        self.make(self.written(GOOD + [made_up]))
        self.assertNotIn("절반", json.dumps(self.now_card(), ensure_ascii=False))
        self.assertIn("찾는 시간이 절반으로 줄었습니다.", self.calls("fix")[0]["prompt"])

    def test_unsupported_sentence_is_fixed_then_checked_again(self):
        fixed = {"id": "s4", "cap": "오타가 있으면 아직 찾지 못합니다.", "say": "오타가 있으면 아직 찾지 못합니다.", "from": "record", "quote": "오타가 있으면 찾지 못한다."}
        self.answer("fix", {"fix": [fixed], "drop": []})
        self.make(self.written(GOOD), checks=({"bad": [{"id": "s4", "why": "근거에 없음"}]}, {"bad": []}))
        self.assertEqual(self.now_card()["levels"]["sum"]["beats"][3]["cap"], fixed["cap"])
        self.assertEqual(len(self.calls("check")), 2)

    def test_too_few_sentences_keeps_the_old_card(self):
        self.make(self.written(GOOD))
        old = b.now_of("notes/quick-search")["fp"]
        self.docs["proposal"] += "\n고친 줄."
        self.assertEqual(self.make(self.written(GOOD[:1])), [])
        self.assertEqual(b.now_of("notes/quick-search")["fp"], old)
        m = self.book().material(self.book().cards()[0][1])
        self.assertIn("기다림", mk.failed("notes/quick-search", m["fp"], False, time.time()))

    def test_only_changed_work_is_written_again(self):
        self.make(self.written(GOOD))
        n = len(self.calls("write"))
        self.make(self.written(GOOD))
        self.assertEqual(len(self.calls("write")), n)
        self.docs["record"] += "\n## 더한 결과\n본문도 찾는다."
        self.make(self.written(GOOD))
        self.assertEqual(len(self.calls("write")), n + 1)

    def test_waits_until_the_papers_are_still(self):
        t = time.time()
        self.assertEqual(self.book(t).todo(), [])
        self.assertEqual(self.book(t + mk.QUIET - 60).todo(), [])
        self.assertEqual(len(self.book(t + mk.QUIET + 60).todo()), 4)

    def test_daily_limit(self):
        self.answer("write", self.written(GOOD))
        for x in (0, mk.QUIET + 60):
            bk = self.book(time.time() + x)
            bk.todo()
        with mock.patch.dict(os.environ, {"BRIEFING_DAILY_USD": "1"}):
            mk.make(bk, limit=3, log=lambda s: None)                 # 글 0.5 + 확인 0.5 = 1달러 — 둘째부터 쉰다
        self.assertEqual(len(self.calls("write")), 1)

    def test_talk_cost_is_kept_apart(self):
        """사람이 말해서 부른 비용은 남기되, 저절로 쓰는 원고의 하루 한도를 깎지 않는다."""
        mk.note_use("write", "notes/a", {"total_cost_usd": 0.5}, NOW)
        with open(os.path.join(b.root(), "usage.jsonl"), "a", encoding="utf-8") as f:
            f.write('{"at": "2026\n[]\n')                             # 쓰다 끊긴 줄 — 그 뒤의 비용도 센다
        mk.note_use("check", "notes/a", {"total_cost_usd": 0.25}, NOW)
        mk.note_use("say", "", {"total_cost_usd": 0.01, "model": "haiku"}, NOW)
        self.assertEqual((mk.used(NOW + 1), mk.used(NOW + 1, talk=True)), (0.75, 0.01))

    def test_secrets_are_masked_before_the_model(self):
        """모델에 보내는 문서에서 메일 · 비밀값을 가린다. 지문은 원문으로 — 가리는 규칙이 바뀌어도 다시 쓰지 않는다."""
        m = mk.material({"key": "notes/a", "title": "가", "private": False, "videos": []}, {"notes/a": change("notes/a", request="kim@example.com 에게 보내 줘")}, {},
                        lambda c, name: "연락 kim@example.com" if name == "proposal" else "")
        self.assertIn("[메일 가림]", m["docs"]["proposal"])
        self.assertNotIn("kim@example.com", json.dumps(m, ensure_ascii=False))

    def test_old_run_folders_go(self):
        for private in (False, True):
            root = mk.asker("write", private).runs_root()
            old, new = os.path.join(root, "20260101-000000-write-notes--a"), os.path.join(root, "20261230-000000-plan")
            for d in (old, new):
                os.makedirs(d)
            os.utime(old, (NOW - 31 * 86400,) * 2)
            os.utime(new, (NOW,) * 2)
        mk.prune_runs(NOW)
        self.assertEqual([sorted(os.listdir(mk.asker("write", p).runs_root())) for p in (False, True)], [["20261230-000000-plan"]] * 2)

    def test_customer_work_leaves_no_trace_in_the_opening(self):
        """모델이 특정 고객의 일을 골라내면 그 일을 빼고 한 번 더 짠다 — 여는 말이 그 일을 말하지 않게. 다음부터는 아예 주지 않는다."""
        big = [{"key": k, "lift": ""} for k in ("notes/quick-search", "notes/b", "notes/c")]
        said = lambda x: {"open": [{"cap": x, "say": x}], "close": [], "restSay": []}  # noqa: E731
        self.changes.append(change("notes/d", title="표"))
        self.vals["notes/d"] = val(3)
        self.answer("plan", {"big": big, "customer": ["notes/b"], **said("어느 고객의 휴지통을 만들었습니다.")}, {"big": [big[0], big[2], {"key": "notes/d", "lift": ""}], "customer": [], **said("찾기를 만들었습니다.")})
        bk = self.book()
        plan = mk.make_plan(bk.open_items(), time.time(), log=lambda *_: None)
        first, second = [c["prompt"] for c in self.calls("plan")]
        self.assertTrue("휴지통" in first and "휴지통" not in second.split("목록(JSON")[1])
        self.assertEqual((plan["say"]["open"][0]["cap"], b.hushed_keys()), ("찾기를 만들었습니다.", {"notes/b"}))
        self.assertNotIn("notes/b", [x["key"] for x in bk.open_items()])

    def test_opening_falls_back_when_customers_keep_turning_up(self):
        big = [{"key": k, "lift": ""} for k in ("notes/quick-search", "notes/b", "notes/c")]
        say = {"open": [{"cap": "고객 이야기", "say": "고객 이야기"}], "close": [], "restSay": []}
        b.save_card(card(b.OPEN), False, NOW)
        self.answer("plan", {"big": big, "customer": ["notes/b"], **say}, {"big": big[:1] + big[2:], "customer": ["notes/c"], **say})
        bk = self.book()
        mk.make_plan(bk.open_items(), time.time(), log=lambda *_: None)
        self.assertEqual((bk.edges(), b.now_of(b.OPEN)), ([], {}))

    def test_private_work_is_never_in_the_plan_prompt(self):
        self.answer("plan", {"big": [{"key": k} for k in ("notes/quick-search", "notes/b", "notes/c")], "rest": [], "open": [{"cap": "여는 말입니다.", "say": "여는 말입니다."}]})
        bk = self.book()
        mk.make_plan(bk.open_items(), bk.now, lambda s: None)
        self.assertNotIn("vault", self.calls("plan")[0]["prompt"])
        self.assertNotIn("고객 금고", self.calls("plan")[0]["prompt"])
        mk.make(bk, limit=0, log=lambda s: None)
        self.assertEqual(self.now_card(b.OPEN)["levels"]["sum"]["beats"][0]["cap"], "여는 말입니다.")

    def test_private_card_and_run_folder_apart(self):
        self.make(self.written(GOOD), key="vault/big")
        self.assertIsNotNone(self.now_card("vault/big", True))
        self.assertIsNone(self.now_card("vault/big"))
        self.assertTrue(os.listdir(os.path.join(self.dir, "briefing-private")))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "briefing", "write")))

    def test_bad_plan_is_not_used(self):
        self.answer("plan", {"big": [{"key": "없는/일"}]})
        bk = self.book()
        with self.assertRaises(mk.Fail):
            mk.make_plan(bk.open_items(), bk.now, lambda s: None)
        self.assertEqual(b.load_plan(), {})

    def test_shots_and_focus_outside_the_material_are_dropped(self):
        sheets = [{"file": "x.jpg", "video": "abc123", "secs": 40}]
        j = self.written([dict(GOOD[0], shot=0), dict(GOOD[1], shot=1), dict(GOOD[2], shot=2, point=9), GOOD[3]])
        j["shots"] = [{"video": "abc123", "from": 5, "to": 12, "alt": "찾기 창"}, {"video": "abc123", "from": 90, "to": 99, "alt": "영상 밖"}, {"video": "zzz", "from": 30, "to": 100, "alt": "끝"}]
        m = {"title": "t", "docs": self.docs, "folds": [], "request": ""}
        d, bad = mk.shape(m, j, sheets, [])
        self.assertEqual([(s["from"], s["to"]) for s in d["shots"]], [(5.0, 12.0), (30.0, 40)])
        self.assertEqual([x["shot"] for x in d["levels"]["sum"]["beats"]], [0, None, 1, None])
        c = mk.cue("notes/x", "c" * 12, d, NOW, [])
        self.assertEqual([x["show"] for x in c["levels"]["sum"]["beats"]], [0, 0, 1, 1])                       # 화면이 없는 문장은 앞 화면을 이어 간다
        self.assertEqual(c["levels"]["sum"]["beats"][2]["focus"], [])

    def test_first_lines_are_read_first(self):
        """미리 받아 둘 소리 — 장면의 첫 문장, 요약의 나머지, 내려가서 볼 문장 차례. 빠지는 문장은 없다."""
        deep = [beat(0, "찾는 데 걸리던 시간을 먼저 쟀습니다.", GOOD[0]["quote"]), beat(1, "찾기 창은 어느 화면에서나 같은 모습입니다.", GOOD[1]["quote"])]
        self.make({**self.written(GOOD), "detail": {"points": ["같은 찾기 창"], "beats": deep}})
        got = [t for t, _ in mk.lines_ahead(self.book())]
        self.assertEqual(got[1], GOOD[0]["say"])
        self.assertLess(got.index(deep[0]["say"]), got.index(GOOD[1]["say"]))
        self.assertIn(GOOD[3]["say"], got[2:])
        self.assertEqual(got[-1], deep[1]["say"])


class FetchTest(MakeBase):
    def test_only_our_channel_and_no_local_settings(self):
        """우리 채널의 영상만 받고, 이 맥의 yt-dlp 설정(쿠키 등)을 쓰지 않는다."""
        seen = []

        def run(args, timeout, **kw):
            seen.append(args)
            return "UCother\n" if "--print" in args else ""
        with mock.patch.object(mk, "run", run), mock.patch.dict(os.environ, {"BRIEFING_FILM": "", "VOICE_REVIEW_CHANNELS": "UCmine"}):
            self.assertRaises(mk.Fail, mk.fetch, "abc123def45", "/tmp")
            self.assertEqual(len(seen), 1)
            with mock.patch.dict(os.environ, {"VOICE_REVIEW_CHANNELS": "UCmine, UCother"}):
                mk.fetch("abc123def45", "/tmp")
        self.assertEqual(len(seen), 3)
        self.assertTrue(all("--ignore-config" in a for a in seen))


class ToolTest(MakeBase):
    """tools/briefing.py — 한가할 때만, 한 번에 하나."""

    def setUp(self):
        super().setUp()
        self.t = load("briefing_tool", "tools/briefing.py")
        self.out = []
        for tgt, name, new in ((self.t, "say", self.out.append), (self.t, "crowd", lambda: []), (self.t, "rendering", lambda: False), (self.t, "load", lambda: 1.0), (self.t.bv, "alive", lambda *a: False)):
            p = mock.patch.object(tgt, name, new)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(self.t.mk, "Book", self.book)
        p.start()
        self.addCleanup(p.stop)

    def tick(self):
        self.out.clear()
        return self.t.main(["tick"]), " ".join(self.out)

    def test_steps_one_at_a_time(self):
        self.answer("plan", {"big": [{"key": k} for k in ("notes/quick-search", "notes/b", "notes/c")], "rest": [], "open": [{"cap": "여는 말입니다.", "say": "여는 말입니다."}]})
        self.answer("write", self.written(GOOD))
        self.assertIn("차례", self.tick()[1])
        self.assertEqual(len(self.calls("write")), 0)
        self.assertEqual(self.tick(), (0, "모두 준비됨"))                                                    # 문서가 방금 바뀐 것으로 보여 기다린다
        with mock.patch.object(mk, "QUIET", 0):
            for n in range(1, 5):
                self.assertEqual(self.tick()[0], 0)
                self.assertEqual(len(self.calls("write")), n)
            self.assertEqual(self.tick()[1], "모두 준비됨")

    def test_plan_that_times_out_costs_money_and_waits(self):
        """차례 짜기가 시간 초과로 거듭 실패해도 하루 한도를 지키고, 5분마다 다시 부르지 않으며, 그동안 가치 차례로 큐카드를 쓴다."""
        self.answer("write", self.written(GOOD))
        real, planned = self.t.mk.judge.Asker.ask, []

        def ask(this, prompt, cwd, timeout, tools=()):
            if "차례를 짭니다" not in prompt:
                return real(this, prompt, cwd, timeout, tools)
            planned.append(1)
            return False, "", {"error": "시간 초과(900초)", "took": 900, "late": True}
        with mock.patch.object(self.t.mk.judge.Asker, "ask", ask), mock.patch.object(mk, "QUIET", 0):
            self.assertEqual(self.tick()[0], 1)
            self.assertEqual(mk.used(time.time() + 1), b.GUESS["plan"])
            self.tick()                                                  # 문서를 처음 본 회차
            code, said = self.tick()
            self.assertEqual((code, len(planned)), (0, 1))
            self.assertIn("기다림", said)
            self.assertGreaterEqual(len(self.calls("write")), 1)
            self.assertIn("기다림", mk.plan_wait(time.time()))
            self.assertEqual(mk.plan_wait(time.time() + mk.FAIL_WAIT + 60), "")

    def test_steps_back(self):
        for tgt, name, new, word in ((b, "watching", lambda now: True, "보는 사람"), (self.t, "load", lambda: 9999.0, "바쁨"), (self.t, "crowd", lambda: ["늦은 일 3건"], "늦은 일 3건")):
            with mock.patch.object(tgt, name, new):
                code, said = self.tick()
            self.assertEqual(code, 0)
            self.assertIn(word, said)
        self.assertEqual(self.calls(), [])

    def test_idle_without_load_or_lock_reader(self):
        """부하를 볼 수 없는 Windows, 잠금을 보는 도구가 없는 판에서도 한가한지 안다 — 밀린 일은 그대로 본다."""
        t = load("briefing_tool_bare", "tools/briefing.py")
        cg = t._congestion()
        cg.RW = os.path.join(self.dir, "없음.py")
        rows = [{"key": "notes/%d" % i, "stage": "구현 중", "createdAt": iso(NOW - 9 * 86400)} for i in range(3)]
        with mock.patch.object(t.os, "getloadavg", None, create=True), mock.patch.object(t, "_congestion", lambda: cg):
            self.assertIsNone(t.load())
            self.assertFalse(t.rendering())
            self.assertEqual(t.busy(), "")
            with open(config.SNAPSHOT_FILE, "w", encoding="utf-8") as f:
                json.dump({"changes": rows}, f, ensure_ascii=False)
            self.assertEqual(t.busy(), "작업 밀림: 밀림")

    def test_one_run_at_a_time(self):
        os.makedirs(b.root(), exist_ok=True)
        with self.t.filelock.held(os.path.join(b.root(), "make.lock")):
            self.assertEqual(self.t.main(["tick"]), 3)

    def test_warm(self):
        self.make(self.written(GOOD))
        srv = load("persona_stub", "voice/tests/fixtures/persona_stub.py").PersonaStub(cps=90)
        self.addCleanup(srv.close)
        with mock.patch.dict(os.environ, {"VOICE_PERSONA_TTS_URL": srv.url}), mock.patch.object(self.t.bv, "alive", lambda *a: True):
            self.assertEqual(self.t.warm(self.book()), 5)                # 정해 둔 한마디 + 네 문장
            self.assertEqual(self.t.warm(self.book()), 0)                # 받아 둔 것은 다시 읽히지 않는다
            with mock.patch.object(self.t, "rendering", lambda: True):
                shutil.rmtree(os.path.join(b.root(), "voice"))
                self.assertEqual(self.t.warm(self.book()), 0)

    def test_plist(self):
        d = self.t.plist()
        self.assertEqual((d["Label"], d["StartInterval"], d["ProgramArguments"][-1], d["RunAtLoad"]), ("local.changeboard.briefing", 300, "tick", False))


if __name__ == "__main__":
    unittest.main()
