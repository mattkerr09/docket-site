"""An installed copy updates itself to the next signed build on a clean Mac, then the new copy takes a page speed reading."""
import hashlib, json, os, pathlib, platform, plistlib, subprocess, sys, time, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
WORK = pathlib.Path(os.environ["RUNNER_TEMP"]) / "mac-check"
WORK.mkdir(parents=True, exist_ok=True)
GIVEN = json.loads((HERE / "inputs.json").read_text())
ARM = platform.machine() == "arm64"
GIVEN.update(GIVEN["arm64" if ARM else "x86_64"])
APP = pathlib.Path("/Applications/Check Engine SEO.app")
LOG = WORK / "app.log"


def run(*args, check=True, **kw):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, **kw)
    if check and done.returncode:
        sys.exit(f"FAIL {args[:3]}: {done.returncode}\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
    return done.stdout + done.stderr


def version():
    return plistlib.loads((APP / "Contents/Info.plist").read_bytes())["CFBundleShortVersionString"]


def pids():
    main = plistlib.loads((APP / "Contents/Info.plist").read_bytes())["CFBundleExecutable"]
    return set(run("pgrep", "-f", f"{APP}/Contents/MacOS/{main}", check=False).split())


def picture(name):
    run("screencapture", "-x", WORK / f"{name}.png", check=False)


def wait(what, test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        found = test()
        if found:
            return found
        time.sleep(1)
    picture("failed")
    print(LOG.read_text() if LOG.exists() else "no app log")
    print("requests:", (WORK / "requests.log").read_text() if (WORK / "requests.log").exists() else "none")
    print(run("osascript", "-e", 'tell application "System Events" to get name of every window of every process whose visible is true', check=False))
    sys.exit(f"FAIL waited {seconds}s for {what}")


print("macOS", platform.mac_ver()[0], platform.machine())
dmg = WORK / "from.dmg"
urllib.request.urlretrieve(GIVEN["from_dmg"], dmg)
mount = WORK / "mount"
run("hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount, dmg)
run("ditto", mount / APP.name, APP)
run("hdiutil", "detach", mount)
dmg.unlink()
assert version() == GIVEN["from_version"], version()
print("installed", version(), run("spctl", "-a", "-vv", APP).strip().replace("\n", " | "))

FILES = pathlib.Path(os.environ["OFFERED"])
signature = (FILES / (GIVEN["archive"] + ".sig")).read_text().strip()
archive = (FILES / GIVEN["archive"]).read_bytes()
print("offered archive", len(archive), "bytes, sha256", hashlib.sha256(archive).hexdigest())
assert hashlib.sha256(archive).hexdigest() == GIVEN["sha256"], "not the file that was signed and checked"

licences = subprocess.Popen([sys.executable, str(HERE / "kept.py"), "serve"])
for _ in range(60):
    if not subprocess.run(["nc", "-z", "127.0.0.1", "9911"], capture_output=True).returncode:
        break
    time.sleep(1)
else:
    sys.exit("FAIL the stand-in licence service did not start")
if subprocess.run([sys.executable, "-u", str(HERE / "kept.py"), "write", str(APP), str(WORK)]).returncode:
    sys.exit(1)
(WORK / "feed.json").write_text(json.dumps({"version": GIVEN["to_version"], "notes": "Test feed on this machine.",
    "pub_date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "platforms": {"darwin-aarch64" if ARM else "darwin-x86_64": {"signature": signature, "url": "https://checkengineseo.com/files/" + GIVEN["archive"]}}}))

os.chdir(WORK)
(WORK / "ca.cnf").write_text("[req]\ndistinguished_name=dn\nx509_extensions=ca\nprompt=no\n[dn]\nCN=Throwaway test CA\n[ca]\n"
    "basicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n")
(WORK / "server.cnf").write_text("[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=docketseo.app\n[ext]\nbasicConstraints=CA:FALSE\n"
    "keyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectKeyIdentifier=hash\n"
    "authorityKeyIdentifier=keyid\nsubjectAltName=DNS:docketseo.app,DNS:checkengineseo.com\n")
run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256", "-days", "2", "-keyout", "ca.key", "-out", "ca.pem", "-config", "ca.cnf")
run("openssl", "req", "-newkey", "rsa:2048", "-nodes", "-keyout", "server.key", "-out", "server.csr", "-config", "server.cnf")
run("openssl", "x509", "-req", "-sha256", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-days", "2",
    "-extfile", "server.cnf", "-extensions", "ext", "-out", "server.pem")
print("openssl", run("openssl", "version").strip(), "| curl", run("curl", "--version").split("\n")[0], "|",
      run("openssl", "verify", "-CAfile", "ca.pem", "server.pem", check=False).strip())
for trust in (["sudo", "security", "add-trusted-cert", "-d", "-r", "trustRoot", "-k", "/Library/Keychains/System.keychain", "ca.pem"],
              ["sudo", "launchctl", "asuser", "0", "security", "add-trusted-cert", "-d", "-r", "trustRoot", "-k", "/Library/Keychains/System.keychain", "ca.pem"]):
    done = subprocess.run(trust, capture_output=True, text=True, timeout=60)
    print("trust the test CA:", done.returncode, (done.stdout + done.stderr).strip()[-300:])
    if not done.returncode:
        break
else:
    sys.exit("FAIL this machine would not trust the test CA")
run("sudo", "sh", "-c", "printf '127.0.0.1 docketseo.app\\n127.0.0.1 checkengineseo.com\\n0.0.0.0 www.googleapis.com\\n' >> /etc/hosts; "
    "dscacheutil -flushcache; killall -HUP mDNSResponder")
server = subprocess.Popen(["sudo", sys.executable, str(HERE / "feed_server.py"), str(WORK), str(FILES)])
time.sleep(2)
feed = subprocess.run(["/usr/bin/curl", "-sS", "--retry", "5", "--retry-all-errors", "--retry-delay", "2", "--cacert", "ca.pem",
                       "https://docketseo.app/updater.json"], capture_output=True, text=True)
print("the test feed:", feed.returncode, feed.stderr.strip()[-400:])
if feed.returncode:
    sys.exit(run("curl", "-v", "--cacert", "ca.pem", "https://docketseo.app/updater.json", check=False)[-2500:])
print("this Mac trusts the test feed:", run("security", "verify-cert", "-c", "server.pem", "-c", "ca.pem", "-p", "ssl",
                                            "-n", "docketseo.app", check=False).strip())

run("launchctl", "setenv", "DOCKET_NO_COUNTS", "1")
run("launchctl", "setenv", "DOCKET_DODO_API_BASE", "http://127.0.0.1:9911")
run("open", "--stderr", LOG, "--stdout", LOG, APP)
before = wait("the app to start", pids, 60)
print("running", version(), "as process", sorted(before))
said = lambda words: LOG.exists() and words in LOG.read_text()
wait("the update to be found", lambda: said(f"update found: {GIVEN['to_version']}"), 120)
time.sleep(3)
picture("offer")
PRESS = '''tell application "System Events"
  repeat with p in (every process whose background only is false)
    repeat with w in windows of p
      try
        click button "Update" of w
        return "pressed in " & name of p
      end try
      repeat with s in sheets of w
        try
          click button "Update" of s
          return "pressed in a sheet of " & name of p
        end try
      end repeat
    end repeat
  end repeat
end tell
return "no button"'''
tries = []


def press():
    if said("user accepted: true"):
        return True
    tries.append(run("osascript", "-e", PRESS, check=False).strip())
    time.sleep(2)
    return said("user accepted: true")


wait("the Update button", press, 90)
print("Update:", tries[-1:])
wait("the install", lambda: said("installed, restarting"), 180)
after = wait("a new process", lambda: pids() - before, 90)
print("[app log]", "\n".join(l for l in LOG.read_text().splitlines() if l.startswith("[update]")))
assert version() == GIVEN["to_version"], version()
assert not (before & pids()), "the old process is still running"
print("now", version(), "as process", sorted(after), "| was", sorted(before))
print("signature", run("codesign", "--verify", "--deep", "--strict", "--verbose=2", APP).strip().replace("\n", " | "))
print("Gatekeeper", run("spctl", "-a", "-vv", APP).strip().replace("\n", " | "))
time.sleep(25)
picture("after")
print("feed requests:\n" + (WORK / "requests.log").read_text())

run("osascript", "-e", 'tell application id "app.docket.desktop" to quit', check=False)
time.sleep(5)
if subprocess.run([sys.executable, "-u", str(HERE / "kept.py"), "read", str(APP), str(WORK)]).returncode:
    sys.exit(1)
if GIVEN.get("speed"):
    # The reading is of the real site, so our two names stop pointing at the test feed. Google stays out of reach.
    run("sudo", "sh", "-c", "sed -i '' -e '/docketseo.app/d' -e '/checkengineseo.com/d' /etc/hosts; dscacheutil -flushcache; killall -HUP mDNSResponder")
    print("hosts:", " | ".join(l for l in pathlib.Path("/etc/hosts").read_text().splitlines() if l and not l.startswith("#")))
    code = subprocess.run([sys.executable, str(HERE / "speed_check.py"), str(APP), GIVEN["to_version"]]).returncode
    if code:
        sys.exit(code)
print("PASS", GIVEN["from_version"], "->", GIVEN["to_version"])
