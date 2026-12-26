"""Model API relay: the only way out of the lab. Adds the key, so the agent container never holds it."""
import http.client, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST, BASE, PASS = sys.argv[1], sys.argv[2], {h.lower() for h in sys.argv[3:]}
OK = ("/chat/completions", "/responses", "/messages")
KEY = sys.stdin.readline().strip()


class Relay(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        path = self.path.split("?")[0]
        body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if not path.endswith(OK):
            self.send_response(404); self.send_header("content-length", "0"); self.end_headers(); return
        keep = {k: v for k, v in self.headers.items() if k.lower() in
                ("content-type", "accept", "anthropic-version", "anthropic-beta", "user-agent") or k.lower() in PASS}
        keep.update({"Authorization": f"Bearer {KEY}", "x-api-key": KEY})
        c = http.client.HTTPSConnection(HOST, timeout=240)
        try:
            c.request("POST", BASE + self.path, body, keep)
            r = c.getresponse()
            self.send_response(r.status)
            self.send_header("content-type", r.getheader("content-type", "application/json"))
            self.send_header("connection", "close"); self.end_headers()
            first = b""
            while chunk := r.read1(65536):
                if len(first) < 4096:              # note which model really answered
                    first += chunk
                    if len(first) >= 4096 or b"\n\n" in first:
                        got = re.search(rb'"model":\s*"([^"]+)"', first)
                        if got: print("served", got[1].decode(), flush=True); first = b" " * 4096
                self.wfile.write(chunk); self.wfile.flush()
        except OSError as e:
            print("relay error", type(e).__name__, flush=True)
        finally:
            c.close(); self.close_connection = True

    def log_message(self, fmt, *args):
        print(self.command, self.path.split("?")[0], args[1] if len(args) > 1 else "", flush=True)


ThreadingHTTPServer(("0.0.0.0", 8080), Relay).serve_forever()
