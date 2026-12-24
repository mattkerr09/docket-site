"""Answers as docketseo.app and checkengineseo.com on this machine only. Every request is written to a log."""
import http.server, pathlib, ssl, sys

work, files = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])


class Feed(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        name = self.path.split("?")[0]
        archive = files / name.rsplit("/", 1)[-1] if name.startswith("/files/") else None
        ok = name in ("/updater.json", "/updater-darwin.json") or bool(archive and archive.is_file())
        with open(work / "requests.log", "a") as log:
            log.write(f"{self.headers.get('Host')} {name} {200 if ok else 404}\n")
        body = (archive or work / "feed.json").read_bytes() if ok else b""
        self.send_response(200 if ok else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_HEAD = do_POST = do_GET

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 443), Feed)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(work / "server.pem", work / "server.key")
server.socket = tls.wrap_socket(server.socket, server_side=True)
server.handle_error = lambda *a: open(work / "requests.log", "a").write(f"refused: {sys.exc_info()[1]}\n")
server.serve_forever()
