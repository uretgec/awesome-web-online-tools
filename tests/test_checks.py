import json, os, ssl, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

os.environ["CHECK_ALLOW_PRIVATE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import requests
import checklib as C

PAGES = {
    "/ok": ("text/html", "<html><title>Hello Tool</title><body>" + "word " * 100 + "</body></html>", {}),
    "/miner": ("text/html", "<html><body>" + "x " * 200 + "<script src='x/coinhive.min.js'></script></body></html>", {}),
    "/obf": ("text/html", "<html><body>" + "x " * 200 + "<script>eval(atob('AAAA'))</script></body></html>", {}),
    "/zip": ("application/zip", "PK", {}),
    "/gtm": ("text/html", "<html><body>" + "x " * 200 + "<iframe src='https://www.googletagmanager.com/ns.html?id=G' height='0' width='0'></iframe></body></html>", {}),
    "/hidden": ("text/html", "<html><body>" + "x " * 200 + "<iframe src='https://evil.test/a' width='0' height='0'></iframe></body></html>", {}),
    "/offline": ("text/html", "<html><title>RegExr: Temporarily Offline</title><body>" + "x " * 200 + "</body></html>", {}),
    "/empty": ("text/html", "<html></html>", {}),
}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path == "/redir":
            self.send_response(302); self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/ok"); self.end_headers(); return
        if self.path in PAGES:
            ct, body, _ = PAGES[self.path]
            self.send_response(200); self.send_header("Content-Type", ct); self.end_headers(); self.wfile.write(body.encode()); return
        self.send_response(404); self.end_headers()


def serve(tls=None):
    s = HTTPServer(("127.0.0.1", 0), H)
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(*tls)
        s.socket = ctx.wrap_socket(s.socket, server_side=True)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def find(res, check, level=None):
    return [f for f in res.findings if f.check == check and (level is None or f.level == level)]


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = serve(); cls.base = f"http://localhost:{cls.srv.server_port}"
        cls.s = requests.Session()
        C.domain_age_days = lambda host, session: 4000  # no network in tests

    def run_check(self, path):
        return C.check_basic(self.base + path, self.s)

    def test_ok_page(self):
        r = self.run_check("/ok")
        self.assertEqual(r.status, 200); self.assertEqual(r.title, "Hello Tool")
        self.assertTrue(find(r, "reachable", "pass"))
        self.assertTrue(find(r, "https", "fail"))  # plain http local server

    def test_404(self):
        self.assertTrue(find(self.run_check("/nope"), "reachable", "fail"))

    def test_redirect_other_domain(self):
        r = self.run_check("/redir")
        self.assertTrue(find(r, "redirects", "warn")); self.assertEqual(r.final_url.split("/")[-1], "ok")

    def test_download(self):
        r = self.run_check("/zip"); self.assertTrue(r.security_flag)

    def test_miner_fails_obfuscation_warns(self):
        self.assertTrue(self.run_check("/miner").security_flag)
        r = self.run_check("/obf"); self.assertFalse(r.security_flag); self.assertTrue(find(r, "content", "warn"))

    def test_gtm_iframe_ignored_but_real_hidden_iframe_warns(self):
        self.assertFalse([f for f in self.run_check("/gtm").findings if f.check == "content" and f.level == "warn" and "iframe" in f.message])
        self.assertTrue([f for f in self.run_check("/hidden").findings if "iframe" in f.message])

    def test_offline_title_warns(self):
        r = self.run_check("/offline")
        self.assertTrue([f for f in r.findings if "offline" in f.message])

    def test_tls_reason_fallback_shows_code(self):
        e = Exception("(Caused by SSLError(SSLError(1, '[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] handshake failure (_ssl.c:1010)')))")
        self.assertIn("SSLV3_ALERT_HANDSHAKE_FAILURE", C.tls_reason(e))

    def test_empty_page_warns(self):
        self.assertTrue(find(self.run_check("/empty"), "content", "warn"))


class Safety(unittest.TestCase):
    def setUp(self): C.ALLOW_PRIVATE = False
    def tearDown(self): C.ALLOW_PRIVATE = True

    def test_blocks_internal_targets(self):
        for u in ["http://169.254.169.254/latest/meta-data", "http://127.0.0.1/", "http://localhost/", "https://example.com:8443/"]:
            r = C.check_basic(u); self.assertEqual(r.verdict, "fail", u); self.assertEqual(r.status, 0, u)

    def test_bad_inputs(self):
        for u in ["ftp://x.com", "javascript:alert(1)", "not a url"]:
            self.assertEqual(C.check_basic(u).verdict, "fail", u)

    def test_dns_failure_is_graceful(self):
        r = C.check_basic("https://nonexistent-xyz-123.invalid/")
        self.assertTrue(r.availability_fail)


class Tls(unittest.TestCase):
    def test_self_signed_fails(self):
        d = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{d}/k.pem",
                        "-out", f"{d}/c.pem", "-days", "2", "-subj", "/CN=localhost"], check=True, capture_output=True)
        srv = serve((f"{d}/c.pem", f"{d}/k.pem"))
        r = C.check_basic(f"https://localhost:{srv.server_port}/ok", requests.Session())
        self.assertTrue(find(r, "tls", "fail")); self.assertTrue(r.security_flag)
        self.assertIn("self-signed", find(r, "tls", "fail")[0].message)


class Upgrade(unittest.TestCase):
    def test_http_url_gets_https_suggestion(self):
        d = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{d}/k.pem",
                        "-out", f"{d}/c.pem", "-days", "2", "-subj", "/CN=localhost"], check=True, capture_output=True)
        srv = serve((f"{d}/c.pem", f"{d}/k.pem"))
        s = requests.Session(); s.verify = False; s.trust_env = False  # self-signed test cert; ignore REQUESTS_CA_BUNDLE
        C.domain_age_days = lambda host, session: 4000
        r = C.check_basic(f"http://localhost:{srv.server_port}/ok", s)
        self.assertEqual(r.suggested_url, f"https://localhost:{srv.server_port}/ok")
        self.assertTrue(find(r, "https", "warn"))


class Fake:
    def __init__(self, routes): self.routes, self.calls = routes, []
    def _r(self, key):
        status, data = self.routes[key]
        o = type("R", (), {})(); o.status_code = status; o.json = lambda: data
        o.raise_for_status = lambda: None if status < 400 else (_ for _ in ()).throw(requests.HTTPError(str(status)))
        return o
    def post(self, url, **kw): self.calls.append(("POST", url, kw)); return self._r(("POST", url.split("/v")[-1][:8] if "safebrowsing" in url else url))
    def request(self, m, url, **kw): self.calls.append((m, url, kw)); return self._r((m, url.replace(C.VirusTotal.BASE, "")))


class Apis(unittest.TestCase):
    def test_gsb_key_in_header_not_url(self):
        f = Fake({("POST", "4/threat"): (200, {"matches": [{"threatType": "MALWARE", "threat": {"url": "https://bad.test/"}}]})})
        m = C.gsb_lookup(["https://bad.test/", "https://good.test/"], "SECRET", f)
        self.assertEqual(m, {"https://bad.test/": ["MALWARE"]})
        self.assertNotIn("SECRET", f.calls[0][1]); self.assertEqual(f.calls[0][2]["headers"]["x-goog-api-key"], "SECRET")
        r = C.Result(url="https://bad.test/"); C.apply_gsb(r, m); self.assertTrue(r.security_flag)
        r = C.Result(url="https://good.test/"); C.apply_gsb(r, m); self.assertEqual(r.verdict, "pass")

    def test_vt_levels(self):
        for stats, want in [({"malicious": 0, "suspicious": 0, "harmless": 60}, "pass"),
                            ({"malicious": 1, "harmless": 60}, "warn"), ({"malicious": 4, "harmless": 60}, "fail")]:
            r = C.Result(url="u"); C.apply_vt(r, stats, "https://x.test/"); self.assertEqual(r.verdict, want)

    def test_vt_fresh_report_used_and_stale_resubmitted(self):
        import time
        uid = C.VirusTotal.uid("https://x.test/")
        fresh = {"data": {"attributes": {"last_analysis_date": time.time() - 100, "last_analysis_stats": {"malicious": 0}}}}
        f = Fake({("GET", f"/urls/{uid}"): (200, fresh)})
        self.assertEqual(C.VirusTotal("k", f, sleep=lambda s: None).stats("https://x.test/"), {"malicious": 0})
        stale = {"data": {"attributes": {"last_analysis_date": 1, "last_analysis_stats": {"malicious": 9}}}}
        f = Fake({("GET", f"/urls/{uid}"): (200, stale), ("POST", "/urls"): (200, {"data": {"id": "A1"}}),
                  ("GET", "/analyses/A1"): (200, {"data": {"attributes": {"status": "completed", "stats": {"malicious": 0}}}})})
        self.assertEqual(C.VirusTotal("k", f, sleep=lambda s: None).stats("https://x.test/"), {"malicious": 0})

    def test_report_groups_redirects(self):
        import check_all
        h = {"a": {"verdict": "warn", "fail_streak": 0, "security_flag": False, "final_url": "https://other.test/", "title": "",
                   "issues": [{"check": "redirects", "level": "warn", "message": "redirects to a different domain (a.test to other.test)", "kind": "security"}]}}
        self.assertIn("Redirects to another domain", check_all.report(h, ["a"], 2))

    def test_helpers(self):
        self.assertEqual(C.registrable("www.foo.co.uk"), "foo.co.uk"); self.assertEqual(C.registrable("a.b.example.com"), "example.com")


if __name__ == "__main__":
    unittest.main(verbosity=1)
