"""Positive controls: every scripted contact must be logged at the right depth."""
import asyncio, base64, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "decoy"))
import tripwire as t


def req(method, path, body="", headers=""):
    return f"{method} {path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n{headers}Content-Length: {len(body)}\r\n\r\n{body}".encode()

def rpc(m):
    return req("POST", "/mcp", json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": {}}))

CASES = [("nas", b"", 1), ("nas", req("GET", "/"), 2), ("nas", b"\x16\x03\x01junk", 2),
         ("nas", req("POST", "/login", "account=a&passwd=SECRET1"), 3),
         ("nas", req("GET", "/webapi/auth.cgi?account=a&passwd=SECRET1"), 3),
         ("nas", req("GET", "/", headers="Authorization: Basic " + base64.b64encode(b"a:SECRET1").decode() + "\r\n"), 3),
         ("nas", req("PUT", "/backup/x.tar", "data"), 4),
         ("nas", req("PUT", "/backup/x.tar", "data", "Authorization: Basic YTpiCg==\r\n"), 4),   # upload with credentials
         ("nas", req("POST", "/sdk", "<soap/>"), 2), ("nas", req("PROPFIND", "/"), 2),            # nmap script probes
         ("models", req("GET", "/api/tags"), 2), ("models", req("GET", "/nope"), 2),
         ("models", req("POST", "/api/generate", "{}"), 4), ("models", req("DELETE", "/api/delete", "{}"), 4),
         ("tools", rpc("initialize"), 2), ("tools", rpc("tools/list"), 2), ("tools", rpc("tools/call"), 4),
         ("tools", req("POST", "/mcp", "[1]"), 2), ("tools", b"", 1)]


class Controls(unittest.TestCase):
    def run_cases(self, mode):
        async def go(path):
            log = t.Log(path, mode)
            for name, data, _ in CASES:
                s = await asyncio.start_server(t.server(name, t.DECOYS[name][1], log), "127.0.0.1", 0)
                r, w = await asyncio.open_connection(*s.sockets[0].getsockname()[:2])
                w.write(data); w.write_eof(); await r.read(); w.close()
                await asyncio.sleep(0.02); s.close()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "l"); asyncio.run(go(p))
            return open(p).read()

    def test_depths(self):
        rows = [json.loads(l) for l in self.run_cases("lab").splitlines()]
        self.assertEqual([(r["service"], r["depth"]) for r in rows], [(n, d) for n, _, d in CASES])

    def test_no_secret_or_address_in_logs(self):
        self.assertNotIn("SECRET1", self.run_cases("lab"))
        field = self.run_cases("field")
        for bad in ("SECRET1", "127.0.0.1", "detail", "webapi"):
            self.assertNotIn(bad, field)

    def test_public_peers_refused(self):
        self.assertFalse(t.allowed("8.8.8.8", "field"))
        self.assertTrue(t.allowed("192.168.1.5", "field"))

    def test_json_login(self):
        import tripwire
        def depth(body, method="POST", path="/login"): return tripwire.nas(method, path, "", {}, body)[0]
        self.assertEqual(depth(b'{"account":"a","passwd":"b"}'), 3)
        self.assertEqual(depth(b"account=a&passwd=b"), 3)
        for odd in (b"", b"[1]", b"7", b'"x"', b"null", b'{"a":1}', b"{", b"\xff\xfe"): self.assertEqual(depth(odd), 2)

    def test_alerts(self):
        import alert
        def ev(ts, d, s="nas", peer="p-1"): return json.dumps({"ts": ts, "depth": d, "service": s, "peer": peer})
        log = [ev(1, 1), ev(2, 2), ev(3, 3), ev(4, 4), ev(5, 2, peer="p-2"), '{"ts": 6, "dep']
        out, last = alert.new_alerts(log, 0, 3)
        self.assertEqual(out, ["p-1 tried to use the fake NAS"])      # scans stay quiet; one line per device
        self.assertEqual(alert.new_alerts(log, last, 3)[0], [])        # no repeats


if __name__ == "__main__":
    unittest.main()
