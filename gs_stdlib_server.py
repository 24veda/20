"""gs_stdlib_server.py - zero-dependency server (Python stdlib only). Same API as gs_api.py.

    python gs_stdlib_server.py [port]        (default 8000)

Serves static/index.html and the JSON API, runs the alert loop, streams AI answers (SSE).
Use this if you cannot install FastAPI. For production-style serving prefer gs_api.py + uvicorn.
"""
from __future__ import annotations
import hmac, json, mimetypes, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import gs_ai, gs_alerts, gs_core, gs_features

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
LIMIT = gs_ai.RateLimiter(20, 60)
MAX_BODY = 20000

class H(BaseHTTPRequestHandler):
    server_version = "GRAMSURAKSHA/4.0"
    def log_message(self, *a): pass
    def _ip(self):
        """Client IP. Behind Render's proxy every connection comes from the proxy, so use X-Forwarded-For there."""
        if os.environ.get("RENDER") or os.environ.get("GS_TRUST_PROXY") == "1":
            xf = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if xf: return xf[:64]
        return self.client_address[0]
    def _cors(self):
        o = os.environ.get("GS_CORS_ORIGIN", "").strip()   # only needed if the page is hosted on a different URL than this server
        if o:
            self.send_header("Access-Control-Allow-Origin", o); self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Admin-Token, X-Device-Id, X-Device-Token")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, HEAD, OPTIONS")
    def _send(self, code, obj, ctype="application/json"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj, default=str).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store"); self._cors(); self.end_headers()
        if self.command != "HEAD": self.wfile.write(b)
    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.send_header("Content-Length", "0"); self.end_headers()
    def do_HEAD(self): self.do_GET()   # uptime monitors and some proxies probe with HEAD
    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY: raise ValueError("body too large")
        if n < 0: raise ValueError("bad length")
        b = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(b, dict): raise ValueError("JSON object expected")
        return b
    def _admin(self):
        want = os.environ.get("GS_ADMIN_TOKEN")
        if not want: self._send(503, {"detail": "GS_ADMIN_TOKEN is not set"}); return False
        if not hmac.compare_digest(self.headers.get("X-Admin-Token", ""), want): self._send(401, {"detail": "bad admin token"}); return False
        return True
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path
        try:
            if p == "/api/health": return self._send(200, {"service": "gramsuraksha", "version": "4.0", "time": gs_core.now_iso(), "alerts_mode": gs_alerts.make_sender().mode})
            if p == "/api/ai/status":
                con = gs_core.connect(); gs_features.init(con)
                try: return self._send(200, gs_ai.status(con=con))
                finally: con.close()
            if p == "/api/ai/providers":
                if not self._admin(): return
                con = gs_core.connect(); gs_features.init(con)
                try: return self._send(200, {"providers": gs_ai.providers_list(con)})
                finally: con.close()
            if p == "/api/weather/all":
                try: return self._send(200, gs_core.weather_all())
                except Exception: return self._send(502, {"detail": "weather service unavailable"})
            if p == "/api/weather":
                try: return self._send(200, gs_core.weather(q.get("city", "chennai")))
                except KeyError: return self._send(404, {"detail": "unknown city"})
                except Exception: return self._send(502, {"detail": "weather service unavailable"})
            if p.startswith("/api/"):
                con = gs_core.connect(); gs_features.init(con)
                try:
                    if p == "/api/calibration": return self._send(200, gs_features.calibration_get(con,q.get("device","")))
                    if p == "/api/locations": return self._send(200, {"locations":gs_features.locations(con)})
                    if p == "/api/latest": return self._send(200, {"reading": gs_core.latest(con, q.get("device"))})
                    if p == "/api/history": return self._send(200, {"readings": gs_core.history(con, q.get("device"), int(q.get("limit", 100)))})
                    if p == "/api/devices": return self._send(200, {"devices": gs_core.devices(con)})
                    if p == "/api/alerts":
                        rows = con.execute("SELECT id,ts,device_id,level,message,sent,detail,ack_at,ack_by FROM gs_alerts ORDER BY id DESC LIMIT ?", (max(1, min(int(q.get("limit", 10)), 100)),)).fetchall()
                        return self._send(200, {"alerts": [dict(r) for r in rows]})
                finally: con.close()
                return self._send(404, {"detail": "not found"})
            rel = "index.html" if p in ("", "/") else p.lstrip("/")
            f = os.path.normpath(os.path.join(STATIC, rel))
            if not (f == STATIC or f.startswith(STATIC + os.sep)) or not os.path.isfile(f): return self._send(404, {"detail": "not found"})
            with open(f, "rb") as fh: data = fh.read()
            self._send(200, data, mimetypes.guess_type(f)[0] or "application/octet-stream")
        except ValueError: self._send(422, {"detail": "bad query value"})
        except Exception as e: self._send(500, {"detail": type(e).__name__})
    def do_POST(self):
        p = urlparse(self.path).path
        try: b = self._body()
        except Exception: return self._send(400, {"detail": "body must be JSON (max 20 kB)"})
        con = gs_core.connect(); gs_features.init(con)
        try:
            if p == "/api/calibration":
                if not self._admin(): return
                try: return self._send(200, gs_features.calibration_put(con,b.get("device_id"),b.get("settings")))
                except ValueError as e: return self._send(422, {"detail":str(e)})
            if p == "/api/calibration/reset":
                if not self._admin(): return
                gs_features.calibration_delete(con,b.get("device_id","")); return self._send(200,{"ok":True})
            if p == "/api/locations/assign":
                if not self._admin(): return
                try: gs_features.assign_location(con,int(b.get("location_id")),b.get("device_id")); return self._send(200,{"ok":True})
                except (ValueError,TypeError) as e: return self._send(422,{"detail":str(e)})
            if p.startswith("/api/alerts/") and p.endswith("/ack"):
                if not self._admin(): return
                try: aid=int(p.split("/")[-2]); return self._send(200,gs_features.acknowledge(con,aid,b.get("ack_by","admin")))
                except (ValueError,TypeError) as e: return self._send(422,{"detail":str(e)})
            if p == "/api/ingest":
                if not gs_core.verify_device(con, self.headers.get("X-Device-Id", ""), self.headers.get("X-Device-Token", "")): return self._send(401, {"detail": "unknown device or bad token"})
                source = b.pop("source", "hardware") if isinstance(b, dict) else "hardware"
                if source not in gs_core.SOURCES: return self._send(422, {"detail": "bad source"})
                clean, errors, warnings = gs_core.validate(b)
                if errors: return self._send(422, {"detail": {"errors": errors}})
                clean = gs_features.apply_calibration(con, clean, self.headers["X-Device-Id"])
                rid, ts = gs_core.insert_reading(con, self.headers["X-Device-Id"], clean, source); return self._send(201, {"id": rid, "ts": ts, "warnings": warnings})
            if p == "/api/ai/chat": return self._chat(con, b)
            if p in ("/api/ai/keys", "/api/ai/keys/delete", "/api/ai/active", "/api/ai/test"):
                if not LIMIT.allow("admin-" + self._ip()): return self._send(429, {"detail": "too many requests, slow down"})
                if not self._admin(): return
                try:
                    if p == "/api/ai/keys": gs_ai.save_provider(con, b.get("provider"), b.get("key"), b.get("model", ""), b.get("base", ""), b.get("activate", True) is not False)
                    elif p == "/api/ai/keys/delete": gs_ai.remove_provider(con, b.get("provider"))
                    elif p == "/api/ai/active": gs_ai.set_active(con, b.get("provider"))
                    else:
                        ok, msg = gs_ai.test_provider(con); return self._send(200, {"ok": ok, "message": msg})
                except ValueError as e: return self._send(422, {"detail": str(e)})
                return self._send(200, {"ok": True, "providers": gs_ai.providers_list(con)})
            if p == "/api/ai/clear":
                if isinstance(b.get("session"), str) and gs_ai.SESSION_RE.match(b["session"]): gs_ai.history_clear(con, b["session"])
                return self._send(200, {"ok": True})
            if p == "/api/devices/register":
                if not self._admin(): return
                try: return self._send(201, {"id": b["id"], "token": gs_core.register_device(con, b.get("id", ""), b.get("name", ""), b.get("kind", "arduino-uno"), b.get("city", ""))})
                except Exception as e: return self._send(400, {"detail": str(e)})
            if p == "/api/alerts/test":
                if not self._admin(): return
                sender = gs_alerts.make_sender(); n = 0
                for r in con.execute("SELECT channel,phone FROM gs_recipients WHERE active=1"):
                    n += bool(sender.send(r["channel"], r["phone"], gs_alerts.build_message("test", "warning", "this is a test message")).get("ok"))
                return self._send(200, {"mode": sender.mode, "delivered": n})
            if p == "/api/alerts/recipients":
                if not self._admin(): return
                try: gs_alerts.add_recipient(con, b.get("name", ""), b.get("channel", ""), b.get("phone", ""), bool(b.get("consent"))); return self._send(201, {"ok": True})
                except ValueError as e: return self._send(422, {"detail": str(e)})
            self._send(404, {"detail": "not found"})
        except Exception as e: self._send(500, {"detail": type(e).__name__})
        finally: con.close()
    def _chat(self, con, b):
        ip = self._ip()
        if not LIMIT.allow(ip): return self._send(429, {"detail": "too many requests, slow down"})
        try:
            msg = gs_ai.clean_message(b.get("message")); session = b.get("session", "")
            if not isinstance(session, str) or not gs_ai.SESSION_RE.match(session): raise ValueError("bad session id")
        except ValueError as e: return self._send(422, {"detail": str(e)})
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Cache-Control", "no-store"); self.send_header("X-Accel-Buffering", "no"); self._cors(); self.end_headers()
        def w(o): self.wfile.write(("data: " + json.dumps(o) + "\n\n").encode()); self.wfile.flush()
        try:
            role = b.get("role"); city = b.get("city")
            role = role if isinstance(role, str) and role in gs_ai.ROLES else "analyst"
            city = city if isinstance(city, str) and city in gs_core.CITIES else "chennai"
            ctx = b.get("client_context", ""); ctx = ctx if isinstance(ctx, str) else ""
            for t in gs_ai.chat_stream(con, session, role, msg, city, ctx, weather_fn=gs_core.weather_city): w({"t": t})
            w({"done": True})
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception as e:   # headers are already sent, so report inside the stream instead of a second HTTP response
            try: w({"t": "\nThe server hit an error (%s)." % type(e).__name__}); w({"done": True})
            except Exception: pass

def alert_loop(interval=30):
    sender = gs_alerts.make_sender()
    while True:
        try:
            con = gs_core.connect(); gs_features.init(con)
            try: gs_alerts.run_cycle(con, sender)
            finally: con.close()
        except Exception as e: print("alert cycle failed:", type(e).__name__)
        time.sleep(interval)

def serve(port=8000, host="0.0.0.0", alerts=True):
    loaded = gs_core.load_env()
    if loaded: print("loaded settings from", ", ".join(loaded))
    if not os.environ.get("GS_ADMIN_TOKEN"): print("note: GS_ADMIN_TOKEN is not set, so admin routes (save keys, register devices) return 503")
    c0 = gs_core.connect(); gs_features.init(c0)
    try:
        dev = gs_core.bootstrap_device(c0)
        if dev: print("device ready from environment:", dev)
    except ValueError as e: print("device bootstrap skipped:", e)
    finally: c0.close()
    if alerts: threading.Thread(target=alert_loop, args=(int(os.environ.get("GS_ALERT_INTERVAL", "30")),), daemon=True).start()
    srv = ThreadingHTTPServer((host, port), H); c = gs_core.connect(); ai = gs_ai.status(con=c); c.close(); print("GRAMSURAKSHA on http://%s:%d  (AI: %s)" % (host, port, ai)); srv.serve_forever()

if __name__ == "__main__":
    # Render (and most hosts) tell the app which port to use through the PORT environment variable.
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT") or 8000))
