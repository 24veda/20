"""gs_usb_bridge.py - read JSON lines from the Arduino (Arduino Uno USB serial port only) and post them to the server.
Optionally asks the server's AI (Groq GPT OSS 120B when configured) for a short analysis every N seconds.
The Groq key lives only on the server. This script needs no AI key.

  pip install pyserial
  python gs_usb_bridge.py --port COM5 --device uno-tank-1 --token PASTE_TOKEN [--api http://localhost:8000] [--ai-every 300]
Linux: connect the Arduino Uno by USB, then `sudo rfcomm bind 0 <HC05-MAC>` and use --port /dev/rfcomm0.
Env alternatives: GS_API_URL, GS_DEVICE_ID, GS_DEVICE_TOKEN.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request, uuid

def normalize_api(api):
    """'xyz.onrender.com' -> 'https://xyz.onrender.com'. A plain http:// URL to a hosted site is upgraded to https://,
    because Render answers http with a redirect and Python turns a redirected POST into a GET (the reading would be lost)."""
    a = (api or "").strip().rstrip("/")
    if not a: return "http://localhost:8000"
    if "://" not in a: a = ("http://" if a.startswith(("localhost", "127.0.0.1")) else "https://") + a
    if a.startswith("http://") and not a[7:].startswith(("localhost", "127.0.0.1", "192.168.", "10.")): a = "https://" + a[7:]
    return a

def wake(api, log=print, opener=urllib.request.urlopen):
    """Render's free plan sleeps after ~15 min idle and needs up to a minute to wake. Ping /api/health first."""
    try:
        with opener(api + "/api/health", timeout=90) as r: log("server awake (HTTP %s)" % r.status); return True
    except Exception as e:
        log("server did not answer /api/health yet (%s); will keep trying while posting" % type(e).__name__); return False

def parse_line(raw):
    """-> dict or None. Rejects anything that is not a JSON object (serial noise, half lines)."""
    try: txt = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else raw
    except Exception: return None
    txt = txt.strip()
    if not (txt.startswith("{") and txt.endswith("}")): return None
    try: obj = json.loads(txt)
    except ValueError: return None
    return obj if isinstance(obj, dict) else None

def post(api, device, token, payload, opener=urllib.request.urlopen):
    req = urllib.request.Request(api.rstrip("/") + "/api/ingest", data=json.dumps({**payload, "source": "hardware"}).encode(),
        headers={"Content-Type": "application/json", "X-Device-Id": device, "X-Device-Token": token}, method="POST")
    with opener(req, timeout=40) as r: return r.status

def ask_ai(api, question, session, opener=urllib.request.urlopen):
    """Calls the server's streaming chat endpoint and returns the full text."""
    req = urllib.request.Request(api.rstrip("/") + "/api/ai/chat", data=json.dumps({"session": session, "role": "analyst", "message": question}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    out = []
    with opener(req, timeout=90) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("data:"):
                try: j = json.loads(line[5:])
                except ValueError: continue
                if "t" in j: out.append(j["t"])
    return "".join(out)

def run(lines, api, device, token, ai_every=0, opener=urllib.request.urlopen, clock=time.time, log=print):
    session = "bridge-" + uuid.uuid4().hex[:12]; last_ai = clock(); sent = 0
    for raw in lines:
        obj = parse_line(raw)
        if obj is None: continue
        try: code = post(api, device, token, obj, opener); sent += 1; log("posted %d -> HTTP %s" % (sent, code))
        except urllib.error.HTTPError as e: log("server rejected the reading: HTTP %d (401 = wrong device id/token, 422 = invalid values, 429 = too many)" % e.code)
        except Exception as e: log("server unreachable (%s)" % type(e).__name__)
        if ai_every and clock() - last_ai >= ai_every:
            last_ai = clock()
            try: log("AI: " + ask_ai(api, "Summarise the latest sensor readings and the water-level trend in two sentences.", session, opener))
            except Exception as e: log("AI request failed (%s)" % type(e).__name__)
    return sent

def serial_lines(port, baud, retry_s=3, log=print, serial_mod=None, sleep=time.sleep):
    """Yields lines forever. If the USB serial link drops (USB cable disconnected) it waits and reconnects."""
    if serial_mod is None:
        import serial as serial_mod   # pip install pyserial
    while True:
        try:
            with serial_mod.Serial(port, baud, timeout=10) as ser:
                log("connected to " + port)
                while True:
                    line = ser.readline()
                    if line: yield line
        except (serial_mod.SerialException, OSError) as e:
            log("serial link lost or unavailable (%s). Retrying in %d s ..." % (type(e).__name__, retry_s)); sleep(retry_s)

if __name__ == "__main__":
    try:
        import gs_core; gs_core.load_env()   # picks up GS_DEVICE_ID / GS_DEVICE_TOKEN / GS_API_URL from .env.gs
    except Exception: pass
    a = argparse.ArgumentParser()
    a.add_argument("--port", required=True); a.add_argument("--baud", type=int, default=9600)
    a.add_argument("--api", default=os.environ.get("GS_API_URL", "http://localhost:8000"))
    a.add_argument("--device", default=os.environ.get("GS_DEVICE_ID", "")); a.add_argument("--token", default=os.environ.get("GS_DEVICE_TOKEN", ""))
    a.add_argument("--ai-every", type=int, default=0, help="seconds between AI summaries (0 = off; each one is billed by your AI provider)")
    n = a.parse_args()
    if not n.device or not n.token: sys.exit("device id and token are required (register with POST /api/devices/register)")
    n.api = normalize_api(n.api); print("sending to", n.api); wake(n.api)
    try: run(serial_lines(n.port, n.baud), n.api, n.device, n.token, n.ai_every)
    except KeyboardInterrupt: print("stopped")
