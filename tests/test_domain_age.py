import socketserver, sys, threading, unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _defaults  # noqa: F401  (pins the default settings)
import checklib as C

REAL_DOMAIN_AGE = C.domain_age_days     # other test modules replace it with a stub; these tests need the real one


def iso(days_ago):
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Resp:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    """Answers by URL; a missing URL raises like a network failure."""
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def get(self, url, **kw):
        self.calls.append(url)
        if url not in self.routes:
            raise RuntimeError("unreachable: " + url)
        return Resp(self.routes[url])


BOOTSTRAP = {"services": [[["io"], ["https://rdap.identitydigital.services/rdap/"]], [["com"], ["https://rdap.verisign.com/com/v1/"]]]}


class WhoisServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def whois_server(answers):
    class H(socketserver.StreamRequestHandler):
        def handle(self):
            q = self.rfile.readline().decode().strip()
            self.wfile.write(answers.get(q, "").encode())
    s = WhoisServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


class DomainAge(unittest.TestCase):
    def setUp(self):
        C._BOOTSTRAP = None; C._AGE_CACHE.clear()

    def test_the_registry_is_asked_directly_through_the_iana_bootstrap(self):
        s = FakeSession({"https://data.iana.org/rdap/dns.json": BOOTSTRAP,
                         "https://rdap.identitydigital.services/rdap/domain/bizgoat.io": {"events": [{"eventAction": "registration", "eventDate": iso(30)}]}})
        self.assertEqual(REAL_DOMAIN_AGE("www.bizgoat.io", s), 30)
        self.assertEqual(len(s.calls), 2)                     # bootstrap + registry; rdap.org is not needed
        REAL_DOMAIN_AGE("bizgoat.io", s); self.assertEqual(len(s.calls), 2)   # second lookup comes from the cache

    @mock.patch.object(C.time, "sleep", lambda seconds: None)        # no real waiting between the retries
    def test_falls_back_to_rdap_org_when_the_bootstrap_is_down(self):
        s = FakeSession({"https://rdap.org/domain/example.com": {"events": [{"eventAction": "registration", "eventDate": iso(400)}]}})
        self.assertEqual(REAL_DOMAIN_AGE("example.com", s), 400)

    def test_falls_back_to_whois_for_registries_without_rdap(self):
        srv = whois_server({"om": "% IANA WHOIS\nwhois:        127.0.0.1\n",
                            "sajel.om": "Domain Name: sajel.om\nRegistered on: %s\nExpiry Date: 2030-01-01\n" % (datetime.now(timezone.utc) - timedelta(days=12)).strftime("%d-%b-%Y")})
        port = srv.server_address[1]
        try:
            self.assertEqual(C.age_via_whois("sajel.om", iana_server="127.0.0.1", port=port), 12)
        finally:
            srv.shutdown()

    @mock.patch.object(C.time, "sleep", lambda seconds: None)
    @mock.patch.object(C, "age_via_whois", lambda dom: None)         # keep the test off the network
    def test_the_whole_chain_gives_none_when_nobody_knows(self):
        self.assertIsNone(REAL_DOMAIN_AGE("nowhere.example", FakeSession({})))

    def test_whois_date_formats(self):
        for text in ("2026-12-01T10:00:00Z", "2026-12-01", "2026/12/01", "01-Dec-2026", "01.12.2026", "Dec 01 2026", "2026-12-01 10:00:00",
                     "2026-12-01T10:00:00+0000 (UTC)"):
            d = C.parse_whois_date(text)
            self.assertIsNotNone(d, text); self.assertEqual((d.year, d.month, d.day), (2026, 12, 1), text)
        self.assertIsNone(C.parse_whois_date("not a date"))

    def test_whois_never_sends_odd_input(self):
        for bad in ("evil.com\r\nother", "a b.com", "../x", "x"):
            self.assertIsNone(C.age_via_whois(bad, iana_server="127.0.0.1", port=1))   # refused before any connection


if __name__ == "__main__":
    unittest.main()
