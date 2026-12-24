"""Paid state, report branding and saved reports: written by the old engine, read back by the new one.

    python3 kept.py write|read "/Applications/Check Engine SEO.app" WORK
The licence service is a stand-in on this machine (port 9911) and the key is made up.
"""
import hashlib, http.server, json, os, pathlib, socket, subprocess, sys, threading, time, urllib.request

KEY = "TEST-ONLY-NOT-A-REAL-KEY"
BRAND = "Update Check Studio"


class Licences(http.server.BaseHTTPRequestHandler):
    asked = []

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.asked.append(self.path)
        body = {"/licenses/activate": {"id": "inst_check", "product": {"product_id": "pdt_0Nlgdu6xbdzeG5tDAWx79"}},
                "/licenses/validate": {"valid": True}}.get(self.path, {})
        body = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def ask(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=60) as r:
        return r.read()


def main(what, app, work):
    work = pathlib.Path(work)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    engine = subprocess.Popen([str(pathlib.Path(app) / "Contents/Resources/docket/docket"), "serve", "--host", "127.0.0.1", "--port", str(port)],
                              env=dict(os.environ, DOCKET_NO_COUNTS="1", DOCKET_DODO_API_BASE="http://127.0.0.1:9911"),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(90):
            try:
                version = json.loads(ask(base + "/health"))["version"]
                break
            except OSError:
                time.sleep(1)
        else:
            sys.exit("FAIL the engine did not start")
        if what == "write":
            done = json.loads(ask(base + "/licence", {"key": KEY}))
            print("activated with a made-up key:", done.get("ok"), done.get("reason"))
            ask(base + "/branding", {"name": BRAND, "logo": None})
            made = json.loads(ask(base + "/audits", {"url": "https://checkengineseo.com/", "max_pages": 3, "offline": True}))["id"]
            for _ in range(600):
                if json.loads(ask(f"{base}/audits/{made}"))["status"] in ("done", "error"):
                    break
                time.sleep(0.5)
            time.sleep(2)
        rows = json.loads(ask(base + "/reports"))["reports"]
        have = {"paid": bool(json.loads(ask(base + "/licence")).get("activated")),
                "branding": json.loads(ask(base + "/branding"))["name"],
                "reports": {r["id"]: hashlib.sha256(ask(f"{base}/reports/{r['id']}")).hexdigest() for r in rows}}
    finally:
        engine.terminate()
        engine.wait(20)
    print("engine", version, what, json.dumps(have))
    if not (have["paid"] and have["branding"] == BRAND and have["reports"]):
        sys.exit("FAIL paid state, branding or a saved report is missing")
    record = work / "kept.json"
    if what == "write":
        record.write_text(json.dumps(have))
    elif have != json.loads(record.read_text()):
        sys.exit("FAIL not the same as before the update: " + record.read_text())
    else:
        print("KEPT the paid state, the report branding and", len(rows), "saved report, byte for byte")


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 9911), Licences)
        server.serve_forever()
    main(*sys.argv[1:])
