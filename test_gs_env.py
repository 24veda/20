import os, sys, tempfile, unittest, urllib.error, io
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gs_core, gs_ai

class T(unittest.TestCase):
    def test_load_env(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, ".env.gs")
        open(p, "w", encoding="utf-8-sig").write('# c\nGROQ_API_KEY=gsk_abc123456789\nexport GS_X="quoted value"\nGS_Y=plain # trailing\nGS_KEEP=file\nbad line\n')
        env = {"GS_KEEP": "real"}; gs_core.load_env([p, p], env)
        self.assertEqual(env["GROQ_API_KEY"], "gsk_abc123456789"); self.assertEqual(env["GS_X"], "quoted value")
        self.assertEqual(env["GS_Y"], "plain"); self.assertEqual(env["GS_KEEP"], "real")   # real environment wins
        self.assertEqual(gs_core.load_env([os.path.join(d, "missing")], {}), [])

    def test_provider_autodetect(self):
        self.assertEqual(gs_ai.config({"GROQ_API_KEY": "gsk_x" * 3})["provider"], "groq")
        self.assertEqual(gs_ai.config({"OPENAI_API_KEY": "sk-x" * 3})["provider"], "openai")
        self.assertEqual(gs_ai.config({"GS_AI_PROVIDER": "anthropic", "GROQ_API_KEY": "k" * 12})["provider"], "anthropic")
        c = gs_ai.config({"GROQ_API_KEY": " gsk_x \n"}); self.assertEqual(c["key"], "gsk_x"); self.assertEqual(c["model"], "openai/gpt-oss-120b")
        self.assertEqual(c["base"], "https://api.groq.com/openai")

    def test_provider_error_redacts_key(self):
        e = urllib.error.HTTPError("u", 401, "x", {}, io.BytesIO(b'{"error":{"message":"Invalid API Key gsk_SECRET123"}}'))
        m = gs_ai.provider_error(e); self.assertIn("Invalid API Key", m); self.assertNotIn("SECRET", m)
        self.assertEqual(gs_ai.provider_error(urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(b"<html>"))), "")

    def test_legacy_import_uri(self):
        import sqlite3
        d = tempfile.mkdtemp(); lp = os.path.join(d, "old db.sqlite")   # space in path
        c = sqlite3.connect(lp); c.execute("CREATE TABLE r(timestamp TEXT, water_level_cm REAL)"); c.execute("INSERT INTO r VALUES('2026-01-01T00:00:00',5.5)"); c.commit(); c.close()
        con = gs_core.connect(":memory:"); self.assertEqual(gs_core.legacy_import(con, lp), 1)

if __name__ == "__main__": unittest.main()
