"""The engine inside an app reads page speed on this Mac with an empty profile, and nothing comes up on the screen.

    python3 speed_check.py "/Applications/Check Engine SEO.app" VERSION [private-only]
"""
import json, os, pathlib, re, socket, subprocess, sys, tempfile, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
SITE = "https://checkengineseo.com/"
LINE = re.compile(r'Measured on this computer: [^"\\]+')


def ask(url, body=None):
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=15) as r:
        return r.read().decode()


def descendants(pid):
    rows = [tuple(map(int, l.split())) for l in subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines()]
    found = {pid}
    while True:
        more = {p for p, parent in rows if parent in found} - found
        if not more:
            return found
        found |= more


def main(app, version, *rest):
    problems = []
    work = pathlib.Path(tempfile.mkdtemp(prefix="speed-"))
    subprocess.run(["swiftc", "-O", str(HERE / "windows.swift"), "-o", str(work / "windows")], check=True)
    home = work / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOCKET_HOME=str(home / "docket"), DOCKET_NO_COUNTS="1")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    seen = open(work / "windows.log", "w")
    watch = subprocess.Popen([str(work / "windows")], stdout=seen)
    time.sleep(2)
    before = (work / "windows.log").read_text().splitlines()
    engine = subprocess.Popen([str(pathlib.Path(app) / "Contents/Resources/docket/docket"), "serve", "--host", "127.0.0.1", "--port", str(port)],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base, ours = f"http://127.0.0.1:{port}", {engine.pid}
    try:
        for _ in range(90):
            try:
                health = json.loads(ask(base + "/health"))
                break
            except OSError:
                time.sleep(1)
        else:
            sys.exit("FAIL the engine did not start")
        print("engine", health.get("version"))
        if health.get("version") != version:
            problems.append(f"the engine is not {version}")
        for name, private in (("Google out of reach", False), ("Keep it private", True)):
            if rest and not private:
                continue
            made = json.loads(ask(base + "/audits", {"url": SITE, "max_pages": 3, "offline": private}))["id"]
            text = ""
            for _ in range(600):
                ours |= descendants(engine.pid)
                text = ask(f"{base}/audits/{made}")
                if json.loads(text)["status"] in ("done", "error"):
                    break
                time.sleep(0.5)
            found = LINE.search(text)
            print(f"speed, {name} -> {found.group(0) if found else 'NO READING, ' + json.loads(text)['status']}")
            if not found:
                print("  why:", re.findall(r"could not be measured on this computer[^\"\\\\]*", text)[:1] or text[:1500])
            # Only macOS 26 gives largest paint. An older Mac gives first paint, under that name.
            if not found or not re.search(r"(largest|first) paint \d", found.group(0)):
                problems.append(f"{name}: no paint time")
    finally:
        engine.terminate()
        engine.wait(20)
        watch.terminate()
    new = [l for l in (work / "windows.log").read_text().splitlines() if l not in before]
    mine = [l for l in new if l.split()[0] in ("onscreen", "hidden") and (int(l.split()[2]) in ours or "docket" in l)]
    shown = [l for l in mine if l.startswith("onscreen")] + [l for l in new if l.startswith("front") and "docket" in l]
    print("windows of ours:", mine or "none", "| on the screen or in front:", shown or "none")
    if shown:
        problems.append("a window came up")
    print("SPEED", "FAIL " + "; ".join(problems) if problems else "ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
