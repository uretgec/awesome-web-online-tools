import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import _defaults  # noqa: E401  pins default settings
import json, os, ssl, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

os.environ["CHECK_ALLOW_PRIVATE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import requests
import checklib as C
import check_tool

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
        cls._real_age = C.domain_age_days
        C.domain_age_days = lambda host, session: 4000  # no network in tests

    @classmethod
    def tearDownClass(cls):
        C.domain_age_days = cls._real_age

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


class NotVerifiedByUs(unittest.TestCase):
    """A site that blocks our network must never come out as PASS just because VirusTotal could open it."""
    @classmethod
    def setUpClass(cls):
        cls.srv = serve(); cls.base = f"http://localhost:{cls.srv.server_port}"

    def setUp(self):
        real_age, real_sleep = C.domain_age_days, C.time.sleep
        self.addCleanup(setattr, C, "domain_age_days", real_age)
        self.addCleanup(setattr, C.time, "sleep", real_sleep)
        C.domain_age_days, C.time.sleep = (lambda host, session: 10), (lambda seconds: None)

    def vt_opens_it(self, r):
        C.apply_vt(r, {"stats": {"harmless": 60}, "results": {}, "code": 200, "title": "ok"}, r.url)

    def test_failed_request_still_checks_the_age_and_stays_review(self):
        r = C.check_basic("http://localhost:1/", requests.Session())        # nothing listens there
        self.vt_opens_it(r)
        self.assertEqual(r.verdict, "warn"); self.assertTrue(find(r, "unverified", "warn"))
        self.assertIn("eligible from", find(r, "domain", "warn")[0].message)
        self.assertFalse(r.availability_fail)                               # still not counted as dead

    def test_error_page_means_content_was_not_inspected(self):
        r = C.check_basic(self.base + "/nope", requests.Session())
        self.vt_opens_it(r)
        self.assertTrue(find(r, "unverified", "warn")); self.assertNotEqual(r.verdict, "pass")


class LookupFailed(unittest.TestCase):
    """A safety lookup that was tried but gave no answer must never come out as PASS."""
    def setUp(self):
        def fake(url, session=None):
            r = C.Result(url=url, final_url=url, status=200)
            r.add("reachable", "pass", "HTTP 200", "availability"); return r
        for p in (mock.patch.object(C, "check_basic", fake), mock.patch.dict(os.environ)):
            p.start(); self.addCleanup(p.stop)
        os.environ.pop("GSB_API_KEY", None); os.environ.pop("VT_API_KEY", None)

    def test_safe_browsing_error_means_review(self):
        os.environ["GSB_API_KEY"] = "k"
        with mock.patch.object(C, "gsb_lookup", side_effect=requests.ConnectionError("secret detail")):
            r = check_tool.run("https://a.test/")
        self.assertTrue(find(r, "safe-browsing", "warn")); self.assertEqual(r.verdict, "warn")
        self.assertNotIn("secret detail", C.markdown(r))

    def test_virustotal_error_means_review(self):
        os.environ["VT_API_KEY"] = "k"
        with mock.patch.object(C.VirusTotal, "report", side_effect=requests.HTTPError("500")):
            r = check_tool.run("https://a.test/")
        self.assertTrue(find(r, "virustotal", "warn")); self.assertEqual(r.verdict, "warn")

    def test_unfinished_virustotal_scan_means_review(self):
        r = C.Result(url="https://a.test/"); C.apply_vt(r, None, r.url)
        self.assertTrue(find(r, "virustotal", "warn")); self.assertEqual(r.verdict, "warn")

    def test_missing_keys_only_skip_the_check(self):
        self.assertEqual(check_tool.run("https://a.test/").verdict, "pass")     # both keys are optional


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

    def test_unreadable_certificate_expiry_means_review(self):
        d = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{d}/k.pem",
                        "-out", f"{d}/c.pem", "-days", "2", "-subj", "/CN=localhost"], check=True, capture_output=True)
        srv = serve((f"{d}/c.pem", f"{d}/k.pem"))
        s = requests.Session(); s.verify = False; s.trust_env = False
        with mock.patch.object(C, "domain_age_days", lambda host, session: 4000), \
             mock.patch.object(C, "cert_days_left", side_effect=OSError("timed out")):
            r = C.check_basic(f"https://localhost:{srv.server_port}/ok", s)
        self.assertTrue(find(r, "tls", "warn")); self.assertEqual(r.verdict, "warn")


class Upgrade(unittest.TestCase):
    def test_http_url_gets_https_suggestion(self):
        d = tempfile.mkdtemp()
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{d}/k.pem",
                        "-out", f"{d}/c.pem", "-days", "2", "-subj", "/CN=localhost"], check=True, capture_output=True)
        srv = serve((f"{d}/c.pem", f"{d}/k.pem"))
        s = requests.Session(); s.verify = False; s.trust_env = False  # self-signed test cert; ignore REQUESTS_CA_BUNDLE
        real_age, C.domain_age_days = C.domain_age_days, (lambda host, session: 4000)
        self.addCleanup(setattr, C, "domain_age_days", real_age)
        r = C.check_basic(f"http://localhost:{srv.server_port}/ok", s)
        self.assertEqual(r.suggested_url, f"https://localhost:{srv.server_port}/ok")
        self.assertTrue(find(r, "https", "warn"))


class Fake:
    def __init__(self, routes): self.routes, self.calls = routes, []
    def _r(self, key):
        entry = self.routes[key]
        if isinstance(entry, list):
            entry = entry.pop(0) if len(entry) > 1 else entry[0]
        status, data = entry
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

    def vt(self, flagged=(), stats=None, **extra):
        results = {n: {"category": c} for n, c in flagged}
        base = {"stats": stats or {"harmless": 60}, "results": results}
        base.update(extra)
        return base

    def test_vt_levels(self):
        cases = [
            (self.vt(), "pass"),
            (self.vt([("Obscure AV", "malicious")], {"malicious": 1, "harmless": 60}), "pass"),   # single unknown engine: info only
            (self.vt([("Obscure AV", "malicious"), ("Other AV", "suspicious")], {"malicious": 1, "suspicious": 1}), "warn"),
            (self.vt([("Kaspersky", "malicious")], {"malicious": 1}), "warn"),                    # single reliable engine
            (self.vt([("Google Safebrowsing", "malicious")], {"malicious": 1}), "fail"),
            (self.vt([("A", "malicious"), ("B", "malicious"), ("C", "malicious")], {"malicious": 3}), "fail"),
        ]
        for rep, want in cases:
            r = C.Result(url="u"); C.apply_vt(r, rep, "https://x.test/"); self.assertEqual(r.verdict, want, rep)
        r = C.Result(url="u"); C.apply_vt(r, cases[1][0], "https://x.test/")
        self.assertIn("Obscure AV", [f.message for f in r.findings][0])  # engine names are shown

    def test_vt_second_opinion_downgrades_bot_blocks(self):
        r = C.Result(url="https://a.test/"); r.add("reachable", "warn", "HTTP 403: blocks automated checks", "availability")
        C.apply_vt(r, self.vt(code=200, title="Hello"), "https://a.test/")
        self.assertEqual(r.verdict, "pass"); self.assertFalse(r.availability_fail)
        r = C.Result(url="https://a.test/"); r.add("reachable", "fail", "request timed out", "availability")
        C.apply_vt(r, self.vt(code=503), "https://a.test/"); self.assertTrue(r.availability_fail)   # VT cannot open it either

    def test_vt_cloaking_and_categories(self):
        r = C.Result(url="https://a.test/", final_url="https://a.test/")
        C.apply_vt(r, self.vt(code=200, final_url="https://spam.example.net/x", categories={"Forcepoint": "gambling", "X": "business"}), "https://a.test/")
        self.assertTrue(find(r, "cloaking", "warn")); self.assertTrue(find(r, "categories", "warn"))
        r = C.Result(url="https://a.test/", final_url="https://www.a.test/")
        C.apply_vt(r, self.vt(code=200, final_url="https://a.test/home"), "https://a.test/"); self.assertEqual(r.verdict, "pass")

    def test_vt_cloaking_ignores_trackers_and_same_title(self):
        r = C.Result(url="https://dnsmap.io/", final_url="https://dnsmap.io/", title="DNSMap - Checker")
        C.apply_vt(r, self.vt(code=200, final_url="https://dpm.demdex.net/x"), "https://dnsmap.io/")
        self.assertFalse(find(r, "cloaking"))                               # tracker end point
        r = C.Result(url="https://a.test/", final_url="https://a.test/", title="Alpha Tool Online")
        C.apply_vt(r, self.vt(code=200, final_url="https://cdn.other.net/", title="Alpha Tool Online"), "https://a.test/")
        self.assertFalse(find(r, "cloaking"))                               # VT saw the same page
        r = C.Result(url="https://a.test/", final_url="https://a.test/", title="Alpha Tool Online")
        C.apply_vt(r, self.vt(code=200, final_url="https://cdn.other.net/", title="Casino Bonus Royal"), "https://a.test/")
        self.assertTrue(find(r, "cloaking", "warn"))                        # a different page

    def test_single_fortinet_hit_is_only_information(self):
        r = C.Result(url="u"); C.apply_vt(r, self.vt([("Fortinet", "malicious")], {"malicious": 1}), "https://x.test/")
        self.assertEqual(r.verdict, "pass")

    def test_vt_fresh_report_used_and_stale_resubmitted(self):
        import time
        uid = C.VirusTotal.uid("https://x.test/")
        attrs = lambda age, mal: {"data": {"attributes": {"last_analysis_date": time.time() - age, "last_analysis_stats": {"malicious": mal},
                                                           "last_analysis_results": {}, "last_http_response_code": 200, "title": "T"}}}
        f = Fake({("GET", f"/urls/{uid}"): (200, attrs(100, 0))})
        rep = C.VirusTotal("k", f, sleep=lambda s: None).report("https://x.test/")
        self.assertEqual(rep["stats"], {"malicious": 0}); self.assertEqual(rep["code"], 200); self.assertEqual(len(f.calls), 1)
        f = Fake({("GET", f"/urls/{uid}"): [(200, attrs(10**9, 9)), (200, attrs(5, 0))], ("POST", "/urls"): (200, {"data": {"id": "A1"}}),
                  ("GET", "/analyses/A1"): (200, {"data": {"attributes": {"status": "completed", "stats": {"malicious": 0}}}})})
        rep = C.VirusTotal("k", f, sleep=lambda s: None).report("https://x.test/")
        self.assertEqual(rep["stats"], {"malicious": 0}); self.assertEqual(rep["title"], "T")

    def test_markdown_is_sanitized(self):
        r = C.Result(url="https://a.test/", title="[click](http://evil) @everyone `x`")
        r.add("content", "warn", "redirects to @admin | bad", "security")
        md = C.markdown(r)
        self.assertNotIn("[click]", md); self.assertNotIn("@everyone", md); self.assertNotIn("@admin", md)

    def test_tls_handshake_is_availability_not_security(self):
        e = Exception("[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] handshake failure")
        self.assertNotIn("CERTIFICATE", C.tls_reason(e).upper()); self.assertNotIn(C.tls_reason(e), C.CERT_REASONS)

    def test_helpers(self):
        self.assertEqual(C.registrable("www.foo.co.uk"), "foo.co.uk"); self.assertEqual(C.registrable("a.b.example.com"), "example.com")


if __name__ == "__main__":
    unittest.main(verbosity=1)
