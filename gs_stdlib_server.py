
"""gs_stdlib_server.py - zero-dependency server (Python stdlib only).
Same API as gs_api.py.

python gs_stdlib_server.py [port] (default 8000)

Serves the frontend and JSON API, runs the alert loop,
and streams AI answers (SSE).
"""
from __future__ import annotations

import hmac
import json
import mimetypes
import os
import sys
import threading
import time

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import gs_ai
import gs_alerts
import gs_core
import gs_features

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(ROOT, "static")

LIMIT = gs_ai.RateLimiter(20, 60)
MAX_BODY = 20000


class H(BaseHTTPRequestHandler):
    server_version = "GRAMSURAKSHA/4.0"

    def log_message(self, *args):
        pass

    def _ip(self):
        if os.environ.get("RENDER") or os.environ.get("GS_TRUST_PROXY") == "1":
            xf = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            if xf:
                return xf[:64]
        return self.client_address[0]

    def _cors(self):
        origin = os.environ.get("GS_CORS_ORIGIN", "").strip()
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Content-Type, X-Admin-Token, X-Device-Id, X-Device-Token"
            )
            self.send_header(
                "Access-Control-Allow-Methods",
                "GET, POST, HEAD, OPTIONS"
            )

    def _send(self, code, obj, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()

        if self.command != "HEAD":
            self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)

        if length > MAX_BODY:
            raise ValueError("body too large")
        if length < 0:
            raise ValueError("bad length")

        body = json.loads(self.rfile.read(length) or b"{}")

        if not isinstance(body, dict):
            raise ValueError("JSON object expected")

        return body

    def _admin(self):
        wanted = os.environ.get("GS_ADMIN_TOKEN")

        if not wanted:
            self._send(503, {"detail": "GS_ADMIN_TOKEN is not set"})
            return False

        if not hmac.compare_digest(
            self.headers.get("X-Admin-Token", ""),
            wanted
        ):
            self._send(401, {"detail": "bad admin token"})
            return False

        return True

    def _serve_frontend(self, path):
        """
        Serve files from static/ safely.

        For the homepage only, fall back to root index.html
        or gramsuraksha.html if static/index.html is absent.
        """
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        file_path = os.path.normpath(os.path.join(STATIC, relative))

        # Prevent directory traversal.
        if not (
            file_path == STATIC
            or file_path.startswith(STATIC + os.sep)
        ):
            return self._send(404, {"detail": "not found"})

        # Homepage fallback for this repository's root-level HTML files.
        if not os.path.isfile(file_path) and path in ("", "/"):
            candidates = [
                os.path.join(ROOT, "index.html"),
                os.path.join(ROOT, "gramsuraksha.html"),
            ]

            file_path = next(
                (candidate for candidate in candidates
                 if os.path.isfile(candidate)),
                ""
            )

        if not file_path or not os.path.isfile(file_path):
            return self._send(404, {"detail": "not found"})

        with open(file_path, "rb") as file:
            data = file.read()

        content_type = (
            mimetypes.guess_type(file_path)[0]
            or "application/octet-stream"
        )

        return self._send(200, data, content_type)

    def do_GET(self):
        parsed = urlparse(self.path)
        query = {
            key: values[0]
            for key, values in parse_qs(parsed.query).items()
        }
        path = parsed.path

        try:
            if path == "/api/health":
                return self._send(200, {
                    "service": "gramsuraksha",
                    "version": "4.0",
                    "time": gs_core.now_iso(),
                    "alerts_mode": gs_alerts.make_sender().mode
                })

            if path == "/api/ai/status":
                con = gs_core.connect()
                gs_features.init(con)
                try:
                    return self._send(200, gs_ai.status(con=con))
                finally:
                    con.close()

            if path == "/api/ai/providers":
                if not self._admin():
                    return

                con = gs_core.connect()
                gs_features.init(con)
                try:
                    return self._send(
                        200,
                        {"providers": gs_ai.providers_list(con)}
                    )
                finally:
                    con.close()

            if path == "/api/weather/all":
                try:
                    return self._send(200, gs_core.weather_all())
                except Exception:
                    return self._send(
                        502,
                        {"detail": "weather service unavailable"}
                    )

            if path == "/api/weather":
                try:
                    return self._send(
                        200,
                        gs_core.weather(query.get("city", "chennai"))
                    )
                except KeyError:
                    return self._send(404, {"detail": "unknown city"})
                except Exception:
                    return self._send(
                        502,
                        {"detail": "weather service unavailable"}
                    )

            if path.startswith("/api/"):
                con = gs_core.connect()
                gs_features.init(con)

                try:
                    if path == "/api/calibration":
                        return self._send(
                            200,
                            gs_features.calibration_get(
                                con, query.get("device", "")
                            )
                        )

                    if path == "/api/locations":
                        return self._send(
                            200,
                            {"locations": gs_features.locations(con)}
                        )

                    if path == "/api/latest":
                        return self._send(
                            200,
                            {"reading": gs_core.latest(
                                con, query.get("device")
                            )}
                        )

                    if path == "/api/history":
                        return self._send(
                            200,
                            {"readings": gs_core.history(
                                con,
                                query.get("device"),
                                int(query.get("limit", 100))
                            )}
                        )

                    if path == "/api/devices":
                        return self._send(
                            200,
                            {"devices": gs_core.devices(con)}
                        )

                    if path == "/api/alerts":
                        rows = con.execute(
                            """
                            SELECT id,ts,device_id,level,message,sent,
                                   detail,ack_at,ack_by
                            FROM gs_alerts
                            ORDER BY id DESC LIMIT ?
                            """,
                            (
                                max(
                                    1,
                                    min(int(query.get("limit", 10)), 100)
                                ),
                            )
                        ).fetchall()

                        return self._send(
                            200,
                            {"alerts": [dict(row) for row in rows]}
                        )

                finally:
                    con.close()

                return self._send(404, {"detail": "not found"})

            # Non-API requests are frontend/static files.
            return self._serve_frontend(path)

        except ValueError:
            return self._send(422, {"detail": "bad query value"})
        except Exception as error:
            return self._send(
                500,
                {"detail": type(error).__name__}
            )

    def do_POST(self):
        path = urlparse(self.path).path

        try:
            body = self._body()
        except Exception:
            return self._send(
                400,
                {"detail": "body must be JSON (max 20 kB)"}
            )

        con = gs_core.connect()
        gs_features.init(con)

        try:
            if path == "/api/calibration":
                if not self._admin():
                    return

                try:
                    return self._send(
                        200,
                        gs_features.calibration_put(
                            con,
                            body.get("device_id"),
                            body.get("settings")
                        )
                    )
                except ValueError as error:
                    return self._send(
                        422,
                        {"detail": str(error)}
                    )

            if path == "/api/calibration/reset":
                if not self._admin():
                    return

                gs_features.calibration_delete(
                    con, body.get("device_id", "")
                )
                return self._send(200, {"ok": True})

            if path == "/api/locations/assign":
                if not self._admin():
                    return

                try:
                    gs_features.assign_location(
                        con,
                        int(body.get("location_id")),
                        body.get("device_id")
                    )
                    return self._send(200, {"ok": True})
                except (ValueError, TypeError) as error:
                    return self._send(
                        422,
                        {"detail": str(error)}
                    )

            if path.startswith("/api/alerts/") and path.endswith("/ack"):
                if not self._admin():
                    return

                try:
                    alert_id = int(path.split("/")[-2])
                    return self._send(
                        200,
                        gs_features.acknowledge(
                            con,
                            alert_id,
                            body.get("ack_by", "admin")
                        )
                    )
                except (ValueError, TypeError) as error:
                    return self._send(
                        422,
                        {"detail": str(error)}
                    )

            if path == "/api/ingest":
                if not gs_core.verify_device(
                    con,
                    self.headers.get("X-Device-Id", ""),
                    self.headers.get("X-Device-Token", "")
                ):
                    return self._send(
                        401,
                        {"detail": "unknown device or bad token"}
                    )

                source = body.pop("source", "hardware")

                if source not in gs_core.SOURCES:
                    return self._send(
                        422,
                        {"detail": "bad source"}
                    )

                clean, errors, warnings = gs_core.validate(body)

                if errors:
                    return self._send(
                        422,
                        {"detail": {"errors": errors}}
                    )

                clean = gs_features.apply_calibration(
                    con,
                    clean,
                    self.headers["X-Device-Id"]
                )

                reading_id, timestamp = gs_core.insert_reading(
                    con,
                    self.headers["X-Device-Id"],
                    clean,
                    source
                )

                return self._send(201, {
                    "id": reading_id,
                    "ts": timestamp,
                    "warnings": warnings
                })

            if path == "/api/ai/chat":
                return self._chat(con, body)

            if path in (
                "/api/ai/keys",
                "/api/ai/keys/delete",
                "/api/ai/active",
                "/api/ai/test"
            ):
                if not LIMIT.allow("admin-" + self._ip()):
                    return self._send(
                        429,
                        {"detail": "too many requests, slow down"}
                    )

                if not self._admin():
                    return

                try:
                    if path == "/api/ai/keys":
                        gs_ai.save_provider(
                            con,
                            body.get("provider"),
                            body.get("key"),
                            body.get("model", ""),
                            body.get("base", ""),
                            body.get("activate", True) is not False
                        )

                    elif path == "/api/ai/keys/delete":
                        gs_ai.remove_provider(
                            con, body.get("provider")
                        )

                    elif path == "/api/ai/active":
                        gs_ai.set_active(
                            con, body.get("provider")
                        )

                    else:
                        ok, message = gs_ai.test_provider(con)
                        return self._send(
                            200,
                            {"ok": ok, "message": message}
                        )

                except ValueError as error:
                    return self._send(
                        422,
                        {"detail": str(error)}
                    )

                return self._send(200, {
                    "ok": True,
                    "providers": gs_ai.providers_list(con)
                })

            if path == "/api/ai/clear":
                session = body.get("session")

                if (
                    isinstance(session, str)
                    and gs_ai.SESSION_RE.match(session)
                ):
                    gs_ai.history_clear(con, session)

                return self._send(200, {"ok": True})

            if path == "/api/devices/register":
                if not self._admin():
                    return

                try:
                    device_id = body["id"]
                    token = gs_core.register_device(
                        con,
                        body.get("id", ""),
                        body.get("name", ""),
                        body.get("kind", "arduino-uno"),
                        body.get("city", "")
                    )

                    return self._send(201, {
                        "id": device_id,
                        "token": token
                    })

                except Exception as error:
                    return self._send(
                        400,
                        {"detail": str(error)}
                    )

            if path == "/api/alerts/test":
                if not self._admin():
                    return

                sender = gs_alerts.make_sender()
                delivered = 0

                for recipient in con.execute(
                    "SELECT channel,phone FROM gs_recipients WHERE active=1"
                ):
                    result = sender.send(
                        recipient["channel"],
                        recipient["phone"],
                        gs_alerts.build_message(
                            "test",
                            "warning",
                            "this is a test message"
                        )
                    )
                    delivered += bool(result.get("ok"))

                return self._send(200, {
                    "mode": sender.mode,
                    "delivered": delivered
                })

            if path == "/api/alerts/recipients":
                if not self._admin():
                    return

                try:
                    gs_alerts.add_recipient(
                        con,
                        body.get("name", ""),
                        body.get("channel", ""),
                        body.get("phone", ""),
                        bool(body.get("consent"))
                    )
                    return self._send(201, {"ok": True})

                except ValueError as error:
                    return self._send(
                        422,
                        {"detail": str(error)}
                    )

            return self._send(404, {"detail": "not found"})

        except Exception as error:
            return self._send(
                500,
                {"detail": type(error).__name__}
            )

        finally:
            con.close()

    def _chat(self, con, body):
        ip = self._ip()

        if not LIMIT.allow(ip):
            return self._send(
                429,
                {"detail": "too many requests, slow down"}
            )

        try:
            message = gs_ai.clean_message(body.get("message"))
            session = body.get("session", "")

            if (
                not isinstance(session, str)
                or not gs_ai.SESSION_RE.match(session)
            ):
                raise ValueError("bad session id")

        except ValueError as error:
            return self._send(
                422,
                {"detail": str(error)}
            )

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self._cors()
        self.end_headers()

        def write_event(obj):
            self.wfile.write(
                ("data: " + json.dumps(obj) + "\n\n").encode()
            )
            self.wfile.flush()

        try:
            role = body.get("role")
            city = body.get("city")

            role = (
                role
                if isinstance(role, str) and role in gs_ai.ROLES
                else "analyst"
            )

            city = (
                city
                if isinstance(city, str) and city in gs_core.CITIES
                else "chennai"
            )

            context = body.get("client_context", "")
            context = context if isinstance(context, str) else ""

            for token in gs_ai.chat_stream(
                con,
                session,
                role,
                message,
                city,
                context,
                weather_fn=gs_core.weather_city
            ):
                write_event({"t": token})

            write_event({"done": True})

        except (BrokenPipeError, ConnectionResetError):
            pass

        except Exception as error:
            try:
                write_event({
                    "t": "\nThe server hit an error (%s)." %
                         type(error).__name__
                })
                write_event({"done": True})
            except Exception:
                pass


def alert_loop(interval=30):
    sender = gs_alerts.make_sender()

    while True:
        try:
            con = gs_core.connect()
            gs_features.init(con)

            try:
                gs_alerts.run_cycle(con, sender)
            finally:
                con.close()

        except Exception as error:
            print("alert cycle failed:", type(error).__name__)

        time.sleep(interval)


def serve(port=8000, host="0.0.0.0", alerts=True):
    loaded = gs_core.load_env()

    if loaded:
        print("loaded settings from", ", ".join(loaded))

    if not os.environ.get("GS_ADMIN_TOKEN"):
        print(
            "note: GS_ADMIN_TOKEN is not set, so admin routes "
            "(save keys, register devices) return 503"
        )

    con = gs_core.connect()
    gs_features.init(con)

    try:
        device = gs_core.bootstrap_device(con)

        if device:
            print("device ready from environment:", device)

    except ValueError as error:
        print("device bootstrap skipped:", error)

    finally:
        con.close()

    if alerts:
        interval = int(os.environ.get("GS_ALERT_INTERVAL", "30"))
        threading.Thread(
            target=alert_loop,
            args=(interval,),
            daemon=True
        ).start()

    server = ThreadingHTTPServer((host, port), H)

    con = gs_core.connect()
    try:
        ai_status = gs_ai.status(con=con)
    finally:
        con.close()

    print(
        "GRAMSURAKSHA on http://%s:%d (AI: %s)" %
        (host, port, ai_status)
    )

    server.serve_forever()


if __name__ == "__main__":
    serve(
        int(sys.argv[1])
        if len(sys.argv) > 1
        else int(os.environ.get("PORT") or 8000)
    )
