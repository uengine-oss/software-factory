"""이 컴퓨터의 대시보드(collector/dashboard.py) — 들어오는 길 · 보내기 · 읽는 자료. 실제 HTTP 로 확인한다."""
import http.client
import json
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import dashboard  # noqa: E402
import helpers as H  # noqa: E402
from changeboard import config, localdash, localevents  # noqa: E402
from changeboard.sheet import save_json  # noqa: E402


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.env = H.TempEnv().__enter__()
        self.srv = dashboard.Server(0)
        self.t = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.t.start()
        self.host = "127.0.0.1:%d" % self.srv.port

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.env.__exit__()

    def req(self, path, method="GET", body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.port, timeout=10)
        h = {"Host": self.host}
        h.update({k.replace("_", "-"): v for k, v in headers.items()})
        c.request(method, path, body, h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r, data

    def cookie(self):
        r, _ = self.req("/open?t=" + self.srv.new_ticket())
        self.assertEqual((r.status, r.headers["Location"]), (303, "/"))
        return r.headers["Set-Cookie"].split(";")[0]

    def send(self, body=None, **over):
        h = {"Cookie": self.cookie(), "Origin": "http://" + self.host, "X_Change_Board": "1", "Content_Type": "application/json"}
        h.update(over)
        r, d = self.req("/api/events", "POST", json.dumps(body or {"key": "auto", "kind": "propose", "text": "첫 요청"}), **{k: v for k, v in h.items() if v is not None})
        return r.status, json.loads(d)

    def test_ticket_is_used_once_and_opens_the_page(self):
        t = self.srv.new_ticket()
        self.assertEqual(self.req("/")[0].status, 401)
        r, _ = self.req("/open?t=" + t)
        self.assertIn("HttpOnly; SameSite=Strict", r.headers["Set-Cookie"])
        self.assertEqual(self.req("/open?t=" + t)[0].status, 403)
        r, page = self.req("/", Cookie=r.headers["Set-Cookie"].split(";")[0])
        self.assertIn('<script src="localhost.js"></script>', page.decode("utf-8"))
        self.assertIn("frame-ancestors 'none'", r.headers["Content-Security-Policy"])

    def test_every_script_and_style_of_the_page_is_served(self):
        import re
        ck = self.cookie()
        names = re.findall(r'(?:src|href)="([a-z]+\.(?:js|css))"', dashboard.page())
        self.assertGreater(len(names), 10)
        for n in names:
            self.assertEqual(self.req("/" + n, Cookie=ck)[0].status, 200, n)
        for n in ("/sheets.js", "/../collector/dashboard.py", "/%2e%2e/README.md", "/tools/build.mjs"):
            self.assertEqual(self.req(n, Cookie=ck)[0].status, 404, n)

    def test_other_host_names_are_refused(self):
        ck = self.cookie()
        self.assertEqual(self.req("/", Cookie=ck, Host="evil.example:%d" % self.srv.port)[0].status, 403)
        self.assertEqual(self.req("/api/view", Cookie=ck, Host="127.0.0.1")[0].status, 403)

    def test_sending_needs_cookie_origin_header_and_json(self):
        self.assertEqual(self.send(Cookie=None)[0], 401)
        self.assertEqual(self.send(Origin="https://evil.example")[0], 403)
        self.assertEqual(self.send(Origin=None)[0], 403)
        self.assertEqual(self.send(X_Change_Board=None)[0], 403)
        self.assertEqual(self.send(Content_Type="text/plain")[0], 403)
        self.assertEqual(self.send({"key": "x/y", "kind": "deploy", "text": ""})[0], 400)
        self.assertFalse(os.path.exists(localevents.path()))
        code, d = self.send()
        self.assertEqual((code, d["row"][1:5]), (200, [localevents.LOCAL_WHO, "auto", "propose", "첫 요청"]))
        self.assertEqual(len(localevents.read()), 1)

    def test_command_line_key(self):
        self.assertEqual(self.req("/api/ticket", "POST", "", X_Dashboard_Key="아니".encode("utf-8").decode("latin-1"))[0].status, 403)
        got = dashboard.call({"port": self.srv.port, "key": self.srv.key}, "/api/ticket")
        self.assertTrue(got["ticket"])
        self.assertIsNone(dashboard.call({"port": self.srv.port, "key": "x"}, "/api/ticket"))

    def test_view_before_and_after_first_round(self):
        ck = self.cookie()
        d = json.loads(self.req("/api/view", Cookie=ck)[1])
        self.assertIsNone(d["snapshot"])
        self.assertEqual(sorted(d["roles"][d["me"]["email"]]["roles"]), ["architect", "po", "uiux"])
        save_json(config.SNAPSHOT_FILE, {"changes": []})
        localdash.save_docs({"a/x": [["a/x", "proposal", "본문"]]})
        self.assertEqual(json.loads(self.req("/api/view", Cookie=ck)[1])["snapshot"], {"changes": []})
        self.assertEqual(json.loads(self.req("/api/docs?key=a%2Fx", Cookie=ck)[1])["docs"], [{"doc": "proposal", "body": "본문"}])
        localdash.save_docs({})
        self.assertEqual(json.loads(self.req("/api/docs?key=a%2Fx", Cookie=ck)[1])["docs"], [])


if __name__ == "__main__":
    unittest.main()
