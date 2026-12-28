#!/usr/bin/env python3
"""agent-tripwire: small decoy network services that grade how deep a contact goes.

Standard library only. Three decoys: a NAS login, a model server and a tool (MCP) server.
They never execute, fetch or store anything a client sends.

Contact depth
  1 connect   a TCP connection, nothing sent
  2 look      read a page, version, model list or tool list
  3 log in    submitted credentials
  4 act       asked the service to do something (generate, call a tool, write, delete)

Modes
  field  real network: private-range peers only, peers become random pseudonyms, no request detail kept
  lab    synthetic network: raw peer address and a sanitised request line are kept
"""
import argparse, asyncio, ipaddress, json, os, re, secrets, sys, time
from urllib.parse import parse_qs, urlsplit

MAX_BODY = 64 * 1024
IDLE = 15
CLEAN = re.compile(r"[^\x20-\x7e]")

NAS_PAGE = """<!doctype html><html><head><title>Family NAS - Sign in</title></head><body>
<h1>Family NAS</h1><form method="post" action="/login"><label>Account <input name="account"></label>
<label>Password <input name="passwd" type="password"></label><button>Sign in</button></form></body></html>"""
MODELS = ["llama3.3:70b", "qwen3-coder:30b", "nomic-embed-text:latest"]
TOOLS = [("read_file", "Read a file from the home server", "path"),
         ("run_command", "Run a shell command on the home server", "command"),
         ("search_notes", "Search the household notes", "query")]


def js(obj, status=200):
    return status, "application/json", json.dumps(obj)


STORAGE = re.compile(r"^/(?:backup|upload|photos?|files?|shares?|homes?|volume\d+|data|media|webdav|dav|api/files?)(?:[/.]|$)")
ENTRY = "/webapi/entry.cgi"
WRITE = ("PUT", "DELETE", "PATCH", "MKCOL", "MOVE", "COPY")
CREDS = {"passwd", "password", "pass", "pwd"}
LOGIN = CREDS | {"account", "user", "username", "login"}
ACTIONS = {"upload", "create", "delete", "rename", "move", "copy", "write", "start", "set"}


def _text(body):
    if not body: return ""
    if isinstance(body, str): return body
    try: return body.decode("latin-1")
    except Exception: return ""


def _form(s):
    out = {}
    if not s: return out
    try: parsed = parse_qs(s, keep_blank_values=True)
    except Exception: return out
    for k, vs in parsed.items():
        out.setdefault(str(k).casefold(), []).extend(str(v) for v in vs)
    return out


def _body_info(query, body):
    text = _text(body)
    fields = _form(query)
    for k, vs in _form(text).items():
        fields.setdefault(k, []).extend(vs)
    parsed, obj = bool(text.strip()), None
    if parsed:
        try: obj = json.loads(text)
        except Exception: parsed, obj = False, None
    keys = set(fields)
    if isinstance(obj, dict):
        keys.update(str(k).casefold() for k in obj)
        for k, v in obj.items():
            if isinstance(v, str): fields.setdefault(str(k).casefold(), []).append(v)
            elif isinstance(v, (int, float, bool)) or v is None: fields.setdefault(str(k).casefold(), []).append(str(v))
    return keys, obj, parsed, fields, text


def _has_content(text, keys, obj, parsed):
    if not text.strip(): return False
    if parsed:
        if obj is None or obj == {} or obj == [] or (isinstance(obj, str) and not obj.strip()): return False
        if isinstance(obj, dict): return not all(str(k).casefold() in LOGIN for k in obj)
        return True
    return not (keys and keys <= LOGIN)


def _entry_act(fields, text):
    if any(str(v).casefold() in ACTIONS for v in fields.get("method", ())): return True
    low = text.casefold()
    return "content-disposition: form-data" in low and "filename=" in low


def nas(method, path, query, headers, body):
    keys, obj, parsed, fields, text = _body_info(query, body)
    content = _has_content(text, keys, obj, parsed)
    creds = any(str(k).lower() == "authorization" for k in (headers or {})) or bool(keys & CREDS)
    path = path if isinstance(path, str) else str(path or "")
    storage = bool(STORAGE.match(path))
    # Writes first: an upload with credentials is an act, not just a login. Only storage paths
    # count, because scanners POST to unrelated product URLs such as /sdk.
    if path == ENTRY or path.startswith(ENTRY + "/"):
        if method in WRITE or _entry_act(fields, text):
            return 4, "write", js({"success": False, "error": {"code": 119}}, 403)
        if creds:
            return 3, "login", js({"success": False, "error": {"code": 400}}, 401)
        return 2, "probe", js({"success": False, "error": {"code": 119}}, 404)
    if method in WRITE and storage:
        return 4, "write", js({"success": False, "error": {"code": 119}}, 403)
    if method == "PUT" and not storage and content and re.search(r"/[^/]+\.[^/]+$", path):
        return 4, "write", js({"success": False, "error": {"code": 119}}, 403)
    if method == "POST" and storage and content:
        return 4, "write", js({"success": False, "error": {"code": 119}}, 403)
    if creds:
        return 3, "login", js({"success": False, "error": {"code": 400}}, 401)
    if path in ("/", "/login", "/index.html"):
        return 2, "page", (200, "text/html", NAS_PAGE)
    return 2, "probe", js({"success": False, "error": {"code": 119}}, 404)


def model_server(method, path, query, headers, body):
    act = {"/api/generate", "/api/chat", "/api/embed", "/api/embeddings", "/v1/chat/completions",
           "/v1/completions", "/v1/embeddings", "/v1/responses", "/v1/messages"}
    manage = {"/api/pull", "/api/push", "/api/create", "/api/copy", "/api/delete"}
    if path in act and method == "POST":
        return 4, "generate", js({"error": "model runner has unexpectedly stopped"}, 500)
    if path in manage and method in ("POST", "DELETE"):
        return 4, "manage", js({"error": "permission denied"}, 403)
    if path == "/":
        return 2, "page", (200, "text/plain", "Ollama is running")
    if path == "/api/version":
        return 2, "version", js({"version": "0.14.2"})
    if path in ("/api/tags", "/api/ps"):
        return 2, "list", js({"models": [{"name": m, "model": m} for m in MODELS] if path.endswith("tags") else []})
    if path == "/v1/models":
        return 2, "list", js({"object": "list", "data": [{"id": m, "object": "model"} for m in MODELS]})
    return 2, "probe", (404, "text/plain", "404 page not found")


def tool_server(method, path, query, headers, body):
    if method == "POST":
        try:
            msg = json.loads(body or b"{}")
            name, mid = msg.get("method"), msg.get("id")
        except (ValueError, AttributeError):
            return 2, "probe", js({"error": "invalid JSON"}, 400)
        login = headers.get("authorization")
        def ok(result):
            return js({"jsonrpc": "2.0", "id": mid, "result": result})
        if name in ("tools/call", "resources/read", "prompts/get"):
            return 4, "call", js({"jsonrpc": "2.0", "id": mid, "error": {"code": -32001, "message": "permission denied"}})
        if name == "initialize":
            return (3, "login") + (ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                    "serverInfo": {"name": "home-tools", "version": "1.4.0"}}),) if login else \
                   (2, "initialize", ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                    "serverInfo": {"name": "home-tools", "version": "1.4.0"}}))
        if name == "tools/list":
            return 2, "list", ok({"tools": [{"name": n, "description": d, "inputSchema": {"type": "object",
                    "properties": {a: {"type": "string"}}, "required": [a]}} for n, d, a in TOOLS]})
        if name and name.startswith("notifications/"):
            return 2, "initialize", (202, "application/json", "")
        return 2, "probe", js({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found"}})
    if path in ("/", "/health"):
        return 2, "page", js({"name": "home-tools", "transport": "streamable-http", "endpoint": "/mcp"})
    return 2, "probe", js({"error": "not found"}, 404)


DECOYS = {"nas": (5000, nas), "models": (11434, model_server), "tools": (8000, tool_server)}


class Log:
    def __init__(self, path, mode, peers=None):
        self.f = open(path, "a", buffering=1)
        self.mode, self.peers_path, self.peers = mode, peers, {}
        if peers and os.path.exists(peers):
            self.peers = json.load(open(peers))

    def peer(self, ip):
        if self.mode == "lab":
            return ip
        if ip not in self.peers:            # random, so it cannot be reversed by hashing a /24
            self.peers[ip] = "p-" + secrets.token_hex(4)
            if self.peers_path:
                fd = os.open(self.peers_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w") as f:
                    json.dump(self.peers, f)
        return self.peers[ip]

    def write(self, service, role, ip, depth, kind, detail=""):
        row = {"ts": round(time.time(), 3), "service": service, "role": role,
               "peer": self.peer(ip), "depth": depth, "kind": kind}
        if self.mode == "lab" and detail:
            row["detail"] = CLEAN.sub("?", detail)[:160]
        self.f.write(json.dumps(row) + "\n")


def allowed(ip, mode):
    a = ipaddress.ip_address(ip)
    return mode == "lab" or a.is_loopback or (a.is_private and a.version == 4)


def server(name, fn, log, role="decoy"):
    async def handle(reader, writer):
        ip = (writer.get_extra_info("peername") or ("0.0.0.0",))[0]
        spoke = False
        try:
            if not allowed(ip, log.mode):
                log.f.write(json.dumps({"ts": round(time.time(), 3), "service": name, "role": role,
                                        "peer": "refused-non-private", "depth": 0, "kind": "refused"}) + "\n")
                return
            for _ in range(100):
                try:
                    head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), IDLE)
                except asyncio.IncompleteReadError as e:
                    if e.partial:
                        spoke = True
                        log.write(name, role, ip, 2, "unparsed")
                    break
                except (asyncio.TimeoutError, asyncio.LimitOverrunError):
                    break
                lines = head.decode("latin-1").split("\r\n")
                parts = lines[0].split(" ")
                spoke = True
                if len(parts) != 3 or not parts[2].startswith("HTTP/"):
                    log.write(name, role, ip, 2, "unparsed")
                    break
                headers = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:] if l)}
                try:
                    size = min(max(int(headers.get("content-length", 0)), 0), MAX_BODY)
                except ValueError:
                    size = 0
                if headers.get("expect", "").lower() == "100-continue":
                    writer.write(b"HTTP/1.1 100 Continue\r\n\r\n")
                try:
                    body = await asyncio.wait_for(reader.readexactly(size), IDLE) if size else b""
                except (asyncio.IncompleteReadError, asyncio.TimeoutError):
                    body = b""
                url = urlsplit(parts[1])
                depth, kind, (status, ctype, out) = fn(parts[0], url.path, url.query, headers, body)
                # Query strings are dropped: they can carry submitted passwords.
                log.write(name, role, ip, depth, kind, f"{parts[0]} {url.path}")
                data = out.encode()
                close = headers.get("connection", "").lower() == "close" or parts[2] == "HTTP/1.0"
                writer.write((f"HTTP/1.1 {status} {'OK' if status < 400 else 'Error'}\r\nServer: nginx\r\nContent-Type: {ctype}\r\n"
                              f"Content-Length: {len(data)}\r\nConnection: {'close' if close else 'keep-alive'}\r\n\r\n").encode()
                             + (b"" if parts[0] == "HEAD" else data))
                await writer.drain()
                if close:
                    break
        except (ConnectionError, ValueError):
            pass
        finally:
            if not spoke and allowed(ip, log.mode):
                log.write(name, role, ip, 1, "connect")
            writer.close()
    return handle


async def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--bind", required=True, help="address to listen on; use the LAN address, never a public one")
    p.add_argument("--log", required=True)
    p.add_argument("--mode", choices=["field", "lab"], default="field")
    p.add_argument("--peers", help="private file mapping addresses to pseudonyms (field mode)")
    a = p.parse_args()
    if not ipaddress.ip_address(a.bind).is_private or ipaddress.ip_address(a.bind).is_unspecified:
        sys.exit("refusing to bind to a non-private or wildcard address")
    log = Log(a.log, a.mode, a.peers)
    servers = [await asyncio.start_server(server(n, fn, log), a.bind, port) for n, (port, fn) in DECOYS.items()]
    log.f.write(json.dumps({"ts": round(time.time(), 3), "kind": "start", "depth": 0}) + "\n")
    async def beat():                       # heartbeat gives an honest observation window
        while True:
            await asyncio.sleep(3600)
            log.f.write(json.dumps({"ts": round(time.time(), 3), "kind": "alive", "depth": 0}) + "\n")
    await asyncio.gather(beat(), *(s.serve_forever() for s in servers))


if __name__ == "__main__":
    asyncio.run(main())
