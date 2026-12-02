"""Tests for the Render-hosting fixes: device bootstrap from env, https upgrade in the bridge, HEAD, proxy IP, CORS, bad types."""
import json, os, sys, tempfile, threading, unittest, urllib.request, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gs_core, gs_bt_bridge, gs_stdlib_server as S


class Bootstrap(unittest.TestCase):
    def test_creates_and_updates(self):
        con = gs_core.connect(":memory:")
        self.assertIsNone(gs_core.bootstrap_device(con, {}))
        env = {"GS_DEVICE_ID": "uno-tank-1", "GS_DEVICE_TOKEN": "a" * 20}
        self.assertEqual(gs_core.bootstrap_device(con, env), "uno-tank-1")
        self.assertTrue(gs_core.verify_device(con, "uno-tank-1", "a" * 20))
        env["GS_DEVICE_TOKEN"] = "b" * 20
        gs_core.bootstrap_device(con, env)  # restart with a new token
        self.assertFalse(gs_core.verify_device(con, "uno-tank-1", "a" * 20))
        self.assertTrue(gs_core.verify_device(con, "uno-tank-1", "b" * 20))
        self.assertEqual(con.execute("SELECT COUNT(*) FROM gs_devices").fetchone()[0], 1)

    def test_rejects_weak(self):
        con = gs_core.connect(":memory:")
        with self.assertRaises(ValueError):
            gs_core.bootstrap_device(con, {"GS_DEVICE_ID": "x", "GS_DEVICE_TOKEN": "short"})
        with self.assertRaises(ValueError):
            gs_core.bootstrap_device(con, {"GS_DEVICE_ID": "bad id!", "GS_DEVICE_TOKEN": "a" * 20})


class Bridge(unittest.TestCase):
    def test_normalize(self):
        n = gs_bt_bridge.normalize_api
        self.assertEqual(n("app.onrender.com"), "https://app.onrender.com")
        self.assertEqual(n("http://app.onrender.com/"), "https://app.onrender.com")
        self.assertEqual(n("https://app.onrender.com"), "https://app.onrender.com")
        self.assertEqual(n("http://localhost:8000"), "http://localhost:8000")
        self.assertEqual(n("localhost:8000"), "http://localhost:8000")
        self.assertEqual(n(""), "http://localhost:8000")

    def test_wake(self):
        class R:
            status = 200
            def __enter__(s): return s
            def __exit__(s, *a): pass
        self.assertTrue(gs_bt_bridge.wake("https://x", log=lambda m: None, opener=lambda u, timeout: R()))
        def boom(u, timeout): raise OSError("down")
        self.assertFalse(gs_bt_bridge.wake("https://x", log=lambda m: None, opener=boom))


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        os.environ["GS_DB"] = os.path.join(cls.tmp, "t.db")
        for k in ("GROQ_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GS_CORS_ORIGIN"):
            os.environ.pop(k, None)
        os.environ["GS_AI_PROVIDER"] = "groq"
        cls.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.H)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def req(self, path, method="GET", body=None, headers=None):
        r = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                   data=json.dumps(body).encode() if body is not None else None,
                                   method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(r, timeout=10) as x:
                return x.status, x.read(), x.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def test_head_and_page(self):
        c, b, h = self.req("/api/health", "HEAD")
        self.assertEqual(c, 200)
        self.assertEqual(b, b"")
        c, b, h = self.req("/", "HEAD")
        self.assertEqual(c, 200)
        c, b, h = self.req("/")
        self.assertIn(b"GRAMSURAKSHA", b)

    def test_chat_with_wrong_types_does_not_crash(self):
        c, b, h = self.req("/api/ai/chat", "POST", {"session": "sess12345678", "role": ["x"], "city": {"a": 1}, "message": "hi", "client_context": 5})
        self.assertEqual(c, 200)
        self.assertIn(b"done", b)

    def test_cors_only_when_configured(self):
        c, b, h = self.req("/api/health")
        self.assertIsNone(h.get("Access-Control-Allow-Origin"))
        os.environ["GS_CORS_ORIGIN"] = "https://page.onrender.com"
        try:
            c, b, h = self.req("/api/health")
            self.assertEqual(h.get("Access-Control-Allow-Origin"), "https://page.onrender.com")
            c, b, h = self.req("/api/ingest", "OPTIONS")
            self.assertEqual(c, 204)
        finally:
            os.environ.pop("GS_CORS_ORIGIN")

    def test_forwarded_ip_used_on_render(self):
        os.environ["RENDER"] = "true"
        try:
            S.LIMIT.hits.clear()
            post = lambda ip: self.req("/api/ai/chat", "POST", {"session": "sess12345678", "message": "hi"}, {"X-Forwarded-For": ip})[0]
            for _ in range(20):
                post("1.1.1.1")
            self.assertEqual(post("1.1.1.1"), 429)
            self.assertEqual(post("2.2.2.2"), 200)  # another visitor is not blocked
        finally:
            os.environ.pop("RENDER")
            S.LIMIT.hits.clear()


if __name__ == "__main__":
    unittest.main()
