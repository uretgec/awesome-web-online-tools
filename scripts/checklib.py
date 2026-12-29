"""URL safety and availability checks for awesome-web-online-tools.

Nothing fetched here is ever executed or rendered: pages are read as capped text and
inspected with regular expressions. Heuristics are deliberately conservative: they raise
"warn" for a human to look at, and "fail" only for strong signals.
"""
import base64, difflib, hashlib, html, ipaddress, os, re, socket, ssl, time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse, urlunparse

import requests
import settings

SETTINGS = settings.load()
UA = "awesome-web-online-tools-checker/1.0 (+https://github.com/uretgec/awesome-web-online-tools)"
MAX_BODY = 1_000_000
MAX_HOPS = 5
ALLOW_PRIVATE = os.environ.get("CHECK_ALLOW_PRIVATE") == "1"  # tests only

SHARED_HOSTS = {"github.io", "gitlab.io", "pages.dev", "netlify.app", "vercel.app", "web.app",
                "firebaseapp.com", "herokuapp.com", "glitch.me", "onrender.com", "workers.dev",
                "fly.dev", "surge.sh", "replit.app", "repl.co", "streamlit.app", "hf.space",
                "chatgpt.site", "lovable.app", "lovableproject.com", "replit.dev", "notion.site", "webflow.io", "wixsite.com",
                "weebly.com", "blogspot.com", "wordpress.com", "railway.app", "koyeb.app", "deno.dev", "csb.app",
                "ngrok-free.app", "trycloudflare.com", "azurestaticapps.net", "appspot.com", "run.app", "amplifyapp.com"}
TWO_LEVEL = {"co.uk", "org.uk", "com.tr", "org.tr", "net.tr", "gen.tr", "com.au", "co.jp",
             "co.in", "com.br", "co.nz", "com.cn", "co.kr", "com.mx"}

MINER_RE = re.compile(r"coinhive|coin-hive|cryptonight|crypto-?loot|webminepool|minero\.cc|authedmine|jsecoin|deepminer", re.I)
OBFUSC_RE = re.compile(r"eval\(\s*(?:atob|unescape|String\.fromCharCode)|document\.write\(\s*unescape", re.I)
IFRAME_RE = re.compile(r"<iframe\b[^>]*>", re.I)
ZERO_SIZE_RE = re.compile(r"(?:width|height)\s*=\s*[\"']?0(?![\d%.])", re.I)
BENIGN_FRAME_RE = re.compile(r"googletagmanager\.com", re.I)  # standard analytics noscript frame
META_REFRESH_RE = re.compile(r"<meta[^>]+http-equiv\s*=\s*[\"']?refresh[\"']?[^>]*content\s*=\s*[\"'][^\"']*url\s*=\s*([^\"'>\s]+)", re.I)
ADNET_RE = re.compile(r"popads\.net|popcash|propellerads|adcash|exoclick|juicyads|clickadu|hilltopads", re.I)
PARKED_RE = re.compile(r"this domain (?:is|may be) for sale|buy this domain|domain (?:is )?parked|sedoparking|parkingcrew", re.I)
SCRIPT_SRC_RE = re.compile(r"<script[^>]+src\s*=\s*[\"']([^\"']+)", re.I)
OFFLINE_TITLE_RE = re.compile(r"temporarily offline|under maintenance|maintenance mode|coming soon|account suspended|site not found|"
                              r"domain expired|domain for sale|default web ?site|welcome to nginx|apache2 .*default page|index of /|"
                              r"404 not found|page not found|service unavailable|be right back", re.I)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


@dataclass
class Finding:
    check: str
    level: str          # pass | info | warn | fail | skip
    message: str
    kind: str = "general"  # availability | security | policy | general


@dataclass
class Result:
    url: str
    final_url: str = ""
    status: int = 0
    title: str = ""
    suggested_url: str = ""
    checked_at: str = ""
    findings: list = field(default_factory=list)

    def add(self, check, level, message, kind="general"):
        self.findings.append(Finding(check, level, message, kind))

    @property
    def verdict(self):
        levels = {f.level for f in self.findings}
        return "fail" if "fail" in levels else "warn" if "warn" in levels else "pass"

    @property
    def security_flag(self):
        return any(f.level == "fail" and f.kind == "security" for f in self.findings)

    @property
    def looks_down(self):
        """Failed to load, or loads an 'offline / parked / empty' page. Used for the several-weeks-in-a-row rule."""
        return self.availability_fail or any(
            f.check == "content" and f.level == "warn" and f.kind == "availability" for f in self.findings)

    @property
    def dns_fail(self):
        return any("does not resolve" in f.message for f in self.findings)

    @property
    def availability_fail(self):
        return any(f.level == "fail" and f.kind == "availability" for f in self.findings)


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def registrable(host):
    parts = host.lower().split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


CERT_REASONS = {"expired", "hostname mismatch", "self-signed", "unknown or incomplete issuer chain"}


def tls_reason(err):
    low = str(err).lower()
    for needle, label in (("expired", "expired"), ("hostname mismatch", "hostname mismatch"),
                          ("not valid for", "hostname mismatch"), ("self-signed", "self-signed"),
                          ("self signed", "self-signed"), ("local issuer", "unknown or incomplete issuer chain"),
                          ("unable to get issuer", "unknown or incomplete issuer chain")):
        if needle in low:
            return label
    m = re.search(r"\[SSL: ([A-Z0-9_]+)\]([^)']*)", str(err))
    if m:
        return re.sub(r"[^A-Za-z0-9 _:.-]", "", f"{m.group(1)} {m.group(2).strip()}")[:90]
    return "other TLS error"


def validate(url):
    """Returns (ok, kind, reason). Blocks raw IPs, odd ports and non-public addresses."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False, "general", "not a valid http(s) URL"
    host = p.hostname
    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    if is_ip and not ALLOW_PRIVATE:
        return False, "security", "URL uses a raw IP address; a domain name is required"
    port = p.port or (443 if p.scheme == "https" else 80)
    if port not in (80, 443) and not ALLOW_PRIVATE:
        return False, "security", f"unusual port {port}"
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False, "availability", f"domain does not resolve ({host})"
    if not ALLOW_PRIVATE:
        for i in infos:
            if not ipaddress.ip_address(i[4][0].split("%")[0]).is_global:
                return False, "security", f"{host} resolves to a non-public address"
    return True, "", ""


def read_capped(r):
    chunks, n = [], 0
    for c in r.iter_content(65536):
        chunks.append(c)
        n += len(c)
        if n >= MAX_BODY:
            break
    r.close()
    return b"".join(chunks)[:MAX_BODY]


def fetch(session, url, res):
    """Follows redirects by hand so every hop is validated. Returns (response, body, hops) or None."""
    cur, hops = url, [url]
    for _ in range(MAX_HOPS + 1):
        ok, kind, why = validate(cur)
        if not ok:
            res.add("reachable", "fail", why, kind)
            return None
        r = None
        for attempt in (0, 1):
            try:
                r = session.get(cur, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.8"},
                                allow_redirects=False, stream=True, timeout=(5, 15))
                break
            except requests.exceptions.SSLError as e:
                why = tls_reason(e)
                cert = why in CERT_REASONS or "CERTIFICATE" in why.upper()
                if cert:
                    res.add("tls", "fail", f"TLS certificate could not be verified ({why})", "security")
                else:
                    res.add("tls", "fail", f"TLS connection failed ({why})", "availability")
                return None
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                if attempt == 0:
                    time.sleep(2)  # one retry: runners and sites have transient hiccups
                    continue
                what = "request timed out" if isinstance(e, requests.exceptions.Timeout) else f"connection failed ({type(e).__name__})"
                res.add("reachable", "fail", what, "availability")
                return None
            except requests.exceptions.RequestException as e:
                res.add("reachable", "fail", f"connection failed ({type(e).__name__})", "availability")
                return None
        if r.status_code in (301, 302, 303, 307, 308):
            loc = r.headers.get("Location")
            r.close()
            if not loc:
                res.add("reachable", "fail", "redirect without a target", "availability")
                return None
            cur = urljoin(cur, loc)
            hops.append(cur)
            continue
        return r, read_capped(r), hops
    res.add("redirects", "fail", f"more than {MAX_HOPS} redirects", "availability")
    return None


def cert_days_left(host, port=443):
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=8) as s:
        with ctx.wrap_socket(s, server_hostname=host) as t:
            cert = t.getpeercert()
    return int((ssl.cert_time_to_seconds(cert["notAfter"]) - time.time()) // 86400)


_BOOTSTRAP = None
_AGE_CACHE = {}
DOMAIN_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
SERVER_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{2,79}$")
WHOIS_DATE_RE = re.compile(r"^\s*(?:creation date|created on|created|registered on|registration date|domain registration date|"
                           r"domain name commencement date|registered)\s*[:.]*\s*(.+?)\s*$", re.I | re.M)
WHOIS_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%d-%B-%Y", "%d.%m.%Y", "%b %d %Y", "%d %b %Y", "%d %B %Y")


def _age_from_events(doc):
    for ev in doc.get("events", []):
        if ev.get("eventAction") == "registration":
            d = datetime.fromisoformat(ev["eventDate"].replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            return (datetime.now(timezone.utc) - d).days
    return None


def rdap_base_url(tld, session):
    """The registry's own RDAP server, from IANA's bootstrap file (no third-party redirector in between)."""
    global _BOOTSTRAP
    if _BOOTSTRAP is None:
        r = session.get("https://data.iana.org/rdap/dns.json", timeout=15, headers={"User-Agent": UA})
        r.raise_for_status()
        _BOOTSTRAP = r.json().get("services", [])
    for tlds, urls in _BOOTSTRAP:
        if tld in tlds and urls:
            return ([u for u in urls if u.startswith("https://")] or urls)[0]
    return None


def age_via_registry_rdap(dom, session):
    base = rdap_base_url(dom.rsplit(".", 1)[-1], session)
    if not base:
        return None
    r = session.get(base.rstrip("/") + "/domain/" + dom, timeout=15, headers={"User-Agent": UA, "Accept": "application/rdap+json"})
    r.raise_for_status()
    return _age_from_events(r.json())


def age_via_rdap_org(dom, session):
    for attempt in (0, 1):                      # the public redirector is flaky: one retry
        try:
            r = session.get(f"https://rdap.org/domain/{dom}", timeout=15, headers={"User-Agent": UA})
            r.raise_for_status()
            return _age_from_events(r.json())
        except Exception:
            if attempt:
                raise
            time.sleep(2)


def whois_query(server, query, port=43, timeout=10):
    with socket.create_connection((server, port), timeout=timeout) as s:
        s.sendall(query.encode("ascii") + b"\r\n")
        chunks, size = [], 0
        while size < 200_000:
            c = s.recv(4096)
            if not c:
                break
            chunks.append(c)
            size += len(c)
    return b"".join(chunks).decode("utf-8", "replace")


def parse_whois_date(text):
    text = text.strip().split(" (")[0]
    try:
        d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        d = None
        for fmt in WHOIS_FORMATS:
            for candidate in (text, text[:len(text.split()[0])] if text.split() else text):
                try:
                    d = datetime.strptime(candidate, fmt)
                    break
                except ValueError:
                    continue
            if d:
                break
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def age_via_whois(dom, iana_server="whois.iana.org", port=43):
    """Last resort for registries without RDAP: ask IANA which WHOIS server is responsible, then read the creation date."""
    if not DOMAIN_RE.match(dom):
        return None
    m = re.search(r"^whois:\s*(\S+)", whois_query(iana_server, dom.rsplit(".", 1)[-1], port), re.M | re.I)
    if not m or not SERVER_RE.match(m.group(1).lower()):
        return None
    for found in WHOIS_DATE_RE.findall(whois_query(m.group(1), dom, port)):
        d = parse_whois_date(found)
        if d:
            return (datetime.now(timezone.utc) - d).days
    return None


def domain_age_days(host, session):
    """Age of the registration in days, or None when no source could tell (some registries publish no dates at all)."""
    dom = registrable(host)
    if dom in _AGE_CACHE:
        return _AGE_CACHE[dom]
    for step in (lambda: age_via_registry_rdap(dom, session), lambda: age_via_rdap_org(dom, session), lambda: age_via_whois(dom)):
        try:
            age = step()
        except Exception:
            age = None
        if age is not None:
            _AGE_CACHE[dom] = age
            return age
    return None


def check_body(res, text, final_host):
    if MINER_RE.search(text):
        res.add("content", "fail", "contains a known in-browser crypto miner signature", "security")
    if OBFUSC_RE.search(text):
        res.add("content", "warn", "contains obfuscated script patterns (eval/atob/unescape); review the source", "security")
    if any(ZERO_SIZE_RE.search(t) and "src" in t.lower() and not BENIGN_FRAME_RE.search(t)
           for t in IFRAME_RE.findall(text)):
        res.add("content", "warn", "contains a zero-size (hidden) iframe", "security")
    m = META_REFRESH_RE.search(text)
    if m:
        target = urlparse(urljoin("https://" + final_host + "/", m.group(1))).hostname or ""
        if registrable(target) != registrable(final_host):
            res.add("content", "warn", f"meta-refresh sends visitors to another domain ({target})", "security")
    if ADNET_RE.search(text):
        res.add("content", "warn", "references an ad network known for aggressive pop-up ads", "policy")
    if PARKED_RE.search(text) or len(text.strip()) < SETTINGS["parked_min_chars"]:
        res.add("content", "warn", "page looks parked or nearly empty; the tool may be gone", "availability")
    hosts = {urlparse(urljoin("https://" + final_host + "/", s)).hostname for s in SCRIPT_SRC_RE.findall(text)}
    hosts.discard(None)
    third = {h for h in hosts if registrable(h) != registrable(final_host)}
    if len(third) > SETTINGS["max_third_party_scripts"]:
        res.add("content", "warn", f"loads scripts from {len(third)} third-party hosts", "policy")


def check_domain(res, original_host, final_host, session):
    # domain age: this row is always present, so the reader never has to wonder why it is missing
    reg = registrable(final_host)
    limit = SETTINGS["young_domain_days"]
    if reg in SHARED_HOSTS:
        res.add("domain", "info", f"hosted on a shared platform ({reg}); the platform's age says nothing about this tool, so a maintainer reviews it by hand")
    else:
        try:
            age = domain_age_days(final_host, session)
        except Exception:
            age = "unavailable"
        if age is None or age == "unavailable":
            res.add("domain", "warn", "domain age could not be determined (the registry did not answer); a maintainer will check it by hand")
        elif age < limit:
            eligible = (datetime.now(timezone.utc) + timedelta(days=limit - age)).date().isoformat()
            moved = registrable(original_host or "") != reg      # the address we were given ends up on a different domain
            if moved:
                # The shared-hosting trick: get reviewed on a platform address, then move to a brand new domain.
                res.add("domain", "fail", f"the tool moved to another domain ({reg}) that is only {age} days old. "
                        f"The list prefers domains older than {limit} days (eligible from {eligible}); it needs a new review", "security")
            else:
                res.add("domain", "warn", f"domain registered only {age} days ago. The list prefers domains older than {limit} days: eligible from {eligible}", "security")
        else:
            res.add("domain", "pass", f"domain is {age // 365}y {age % 365 // 30}m old" if age >= 365 else f"domain is {age} days old")


def check_basic(url, session=None):
    """Everything that needs no API key."""
    session = session or requests.Session()
    res = Result(url=url, checked_at=now_iso())
    p = urlparse(url)
    ok, kind, why = validate(url)
    if not ok:
        res.add("reachable", "fail", why, kind)
        return res

    target, out, upgraded = url, None, False
    if p.scheme == "http":
        https_url = urlunparse(p._replace(scheme="https"))
        probe = Result(url=https_url)
        out = fetch(session, https_url, probe)
        if out and out[0].status_code < 500:
            target = https_url
            upgraded = True
        else:
            out = None
    if out is None:
        out = fetch(session, target, res)
        if out is None:
            res.add("unverified", "warn", "our own request failed, so HTTPS, the certificate and the page content could not be checked; "
                    "a maintainer must verify them by hand")
            check_domain(res, p.hostname, p.hostname, session)
            return res
    r, body, hops = out
    final = hops[-1]
    fp = urlparse(final)
    res.final_url, res.status = final, r.status_code
    if upgraded:
        if fp.scheme == "https" and registrable(fp.hostname) == registrable(p.hostname):
            port = f":{fp.port}" if fp.port not in (None, 443) else ""
            res.suggested_url = urlunparse(p._replace(scheme="https", netloc=fp.hostname + port))
            res.add("https", "warn", f"URL is http but https works; update it to {res.suggested_url}", "policy")
        else:
            res.add("https", "warn", "https works but the site ends up on another domain; do not just switch the URL", "policy")

    # status
    code = r.status_code
    if 200 <= code < 300:
        res.add("reachable", "pass", f"HTTP {code}", "availability")
    elif code in (401, 403, 429):
        res.add("reachable", "warn", f"HTTP {code}: blocks automated checks, verify manually", "availability")
    else:
        res.add("reachable", "fail", f"HTTP {code}", "availability")

    if not 200 <= code < 300:
        res.add("unverified", "warn", f"the page content could not be inspected (HTTP {code}); a maintainer must look at it by hand")

    # https
    if fp.scheme == "https":
        if not res.suggested_url:
            res.add("https", "pass", "served over HTTPS", "policy")
        try:
            days = cert_days_left(fp.hostname, fp.port or 443)
            lvl = "warn" if days < SETTINGS["cert_warn_days"] else "pass"
            res.add("tls", lvl, f"certificate valid, {days} days left", "availability")
        except Exception:
            res.add("tls", "warn", "could not read when the certificate expires; a maintainer will check it by hand")
    else:
        res.add("https", "fail", "final page is served over plain http (no https available)", "policy")

    # redirects
    if len(hops) > 1:
        a, b = registrable(urlparse(url).hostname), registrable(fp.hostname)
        if a != b:
            res.add("redirects", "warn", f"redirects to a different domain ({a} to {b})", "security")
        elif p.scheme == "https" and fp.scheme == "http":
            res.add("redirects", "fail", "https URL redirects down to http", "security")

    # download on visit
    ct = r.headers.get("Content-Type", "").lower()
    if "attachment" in r.headers.get("Content-Disposition", "").lower() or re.search(
            r"application/(zip|octet-stream|x-msdownload|x-msi|vnd\.android|x-dosexec|x-apple-diskimage)", ct):
        res.add("content", "fail", "forces a file download on visit", "security")
    elif 200 <= code < 300 and "html" not in ct:
        res.add("content", "info", f"not an HTML page ({ct or 'no content type'})")
    elif 200 <= code < 300:
        text = body.decode("utf-8", errors="replace")
        m = TITLE_RE.search(text)
        if m:
            res.title = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()[:120]
            if OFFLINE_TITLE_RE.search(res.title):
                res.add("content", "warn", "page title suggests the site is offline, parked or a default page", "availability")
        check_body(res, text, fp.hostname)

    check_domain(res, p.hostname, fp.hostname, session)
    return res


def lookup_failed(res, check, service, err):
    """A safety lookup that was tried but gave no answer: never a PASS. (A missing API key only skips the check.)"""
    res.add(check, "warn", f"{service} did not answer ({type(err).__name__}), so this check could not be done; a maintainer will do it by hand")


# ---------- Google Safe Browsing (Lookup API v4) ----------
def gsb_lookup(urls, key, session):
    """Returns {url: [threat types]} for matching URLs. Key goes in a header, never in the URL."""
    found = {}
    urls = list(dict.fromkeys(urls))
    for i in range(0, len(urls), 400):
        chunk = urls[i:i + 400]
        body = {"client": {"clientId": "awesome-web-online-tools", "clientVersion": "1.0"},
                "threatInfo": {"threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE",
                                               "POTENTIALLY_HARMFUL_APPLICATION"],
                               "platformTypes": ["ANY_PLATFORM"], "threatEntryTypes": ["URL"],
                               "threatEntries": [{"url": u} for u in chunk]}}
        r = session.post("https://safebrowsing.googleapis.com/v4/threatMatches:find", json=body,
                         headers={"x-goog-api-key": key}, timeout=20)
        r.raise_for_status()
        for m in r.json().get("matches", []):
            found.setdefault(m["threat"]["url"], []).append(m["threatType"])
    return found


def apply_gsb(res, matches):
    hit = {t for u in (res.url, res.final_url) for t in matches.get(u, [])}
    if hit:
        res.add("safe-browsing", "fail",
                "possibly flagged by Google Safe Browsing: " + ", ".join(sorted(h.lower().replace("_", " ") for h in hit)),
                "security")
    else:
        res.add("safe-browsing", "pass", "not on Google Safe Browsing lists (no guarantee)", "security")


# ---------- VirusTotal (public API: 4 req/min, 500/day) ----------
# Engines whose single verdict we trust enough to raise a warning. One flag from any other engine is
# shown but does not change the verdict (single-engine hits are often false positives).
RELIABLE_ENGINES = {"google safebrowsing", "kaspersky", "bitdefender", "eset", "sophos", "avira",
                    "netcraft", "phishtank", "openphish", "yandex safebrowsing", "spamhaus", "emsisoft"}
POLICY_CAT_RE = re.compile(r"adult|porn|nudity|gambl|casino|malicious|malware|phishing|scam|fraud|parked|suspicious|spam|warez|piracy", re.I)


def md_cell(text, n=200):
    """Make remote or user supplied text safe for a markdown table cell (no links, mentions, HTML)."""
    t = re.sub(r"[|`<>\[\]\r\n]", " ", str(text)).replace("@", "(at)")
    return t[:n]


class VirusTotal:
    BASE = "https://www.virustotal.com/api/v3"
    GAP = 15.5

    def __init__(self, key, session, sleep=time.sleep):
        self.key, self.session, self.sleep, self.last = key, session, sleep, 0.0

    def _req(self, method, path, **kw):
        for attempt in range(2):
            wait = self.GAP - (time.time() - self.last)
            if wait > 0:
                self.sleep(wait)
            self.last = time.time()
            r = self.session.request(method, self.BASE + path, headers={"x-apikey": self.key}, timeout=30, **kw)
            if r.status_code == 429 and attempt == 0:
                self.sleep(65)
                continue
            return r
        return r

    @staticmethod
    def uid(url):
        return base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")

    @staticmethod
    def _shape(a):
        return {"stats": a.get("last_analysis_stats", {}), "results": a.get("last_analysis_results", {}),
                "code": a.get("last_http_response_code"), "title": a.get("title") or "",
                "final_url": a.get("last_final_url") or "", "chain": a.get("redirection_chain") or [],
                "categories": a.get("categories") or {}, "tags": a.get("tags") or []}

    def report(self, url):
        """Returns a dict with VT's verdicts and its own view of the page, or None if the scan is still running."""
        uid = self.uid(url)
        r = self._req("GET", f"/urls/{uid}")
        if r.status_code == 200:
            a = r.json()["data"]["attributes"]
            if time.time() - a.get("last_analysis_date", 0) < 30 * 86400:
                return self._shape(a)
        elif r.status_code != 404:
            r.raise_for_status()
        # missing or stale: submit for a fresh scan, poll, then read the enriched URL report
        r = self._req("POST", "/urls", data={"url": url})
        r.raise_for_status()
        aid = r.json()["data"]["id"]
        for _ in range(5):
            r = self._req("GET", f"/analyses/{aid}")
            r.raise_for_status()
            a = r.json()["data"]["attributes"]
            if a.get("status") == "completed":
                r2 = self._req("GET", f"/urls/{uid}")
                if r2.status_code == 200:
                    return self._shape(r2.json()["data"]["attributes"])
                return {"stats": a.get("stats", {}), "results": a.get("results", {}), "code": None, "title": "",
                        "final_url": "", "chain": [], "categories": {}, "tags": []}
        return None


# Headless browsers often end on a tracker or social domain after the page's scripts ran; that is not a takeover.
BENIGN_SINKS = {"demdex.net", "doubleclick.net", "googletagmanager.com", "google-analytics.com", "googlesyndication.com",
                "adobedtm.com", "facebook.com", "facebook.net", "twitter.com", "x.com", "linkedin.com", "youtube.com",
                "google.com", "gstatic.com", "cloudflare.com", "hotjar.com", "clarity.ms", "bing.com"}


def _host_reg(url):
    return registrable(urlparse(url).hostname or "") if url else ""


def apply_vt(res, rep, url):
    link = "https://www.virustotal.com/gui/url/" + hashlib.sha256(url.encode()).hexdigest()
    if rep is None:
        res.add("virustotal", "warn", f"the scan did not finish in time; a maintainer will check the result by hand ({link})")
        return
    stats, results = rep.get("stats", {}), rep.get("results") or {}
    flagged = {n: v.get("category") for n, v in results.items() if v.get("category") in ("malicious", "suspicious")}
    mal, sus = stats.get("malicious", 0), stats.get("suspicious", 0)
    total = sum(stats.get(k, 0) for k in ("harmless", "malicious", "suspicious", "undetected"))
    names = ", ".join(sorted(flagged)[:5]) + (" and more" if len(flagged) > 5 else "")
    base = f"VirusTotal: {mal} malicious, {sus} suspicious of {total} engines"
    google = any(n.lower().replace(" ", "") == "googlesafebrowsing" and c == "malicious" for n, c in flagged.items())
    reliable = any(n.lower() in RELIABLE_ENGINES for n in flagged)
    if google or mal >= SETTINGS["vt_malicious_fail"]:
        res.add("virustotal", "fail", f"{base}; flagged by {md_cell(names)} ({link})", "security")
    elif len(flagged) >= 2 or reliable:
        res.add("virustotal", "warn", f"{base}; flagged by {md_cell(names)} ({link})", "security")
    elif flagged:
        res.add("virustotal", "info", f"{base}; only {md_cell(names)} flags it, often a false positive ({link})")
    else:
        res.add("virustotal", "pass", f"{base} ({link})", "security")

    # VirusTotal's own visit is a second vantage point
    code, title, vfinal = rep.get("code"), rep.get("title") or "", rep.get("final_url") or ""
    if code:
        res.add("virustotal-visit", "info", f"VirusTotal's own visit: HTTP {code}" + (f", title: {md_cell(title, 80)}" if title else ""))
        if isinstance(code, int) and 200 <= code < 300:
            downgraded = False
            for f in res.findings:
                if f.check == "reachable" and f.kind == "availability" and f.level in ("warn", "fail"):
                    f.level, f.message, downgraded = "info", f"(VirusTotal reached it) {f.message}", True
            if downgraded:
                res.add("reachable", "info", "VirusTotal could open the site, so it probably blocks GitHub's network")
    if vfinal:
        theirs = _host_reg(vfinal)
        ours = _host_reg(res.final_url) if res.final_url else _host_reg(res.url)
        same_page = bool(title and res.title and difflib.SequenceMatcher(None, title.lower(), res.title.lower()).ratio() >= 0.6)
        if theirs and ours and theirs != ours and theirs not in BENIGN_SINKS and not same_page:
            res.add("cloaking", "warn", f"VirusTotal's visit ended on {md_cell(theirs)}, ours on {md_cell(ours)}", "security")
    cats = sorted({v for v in (rep.get("categories") or {}).values() if isinstance(v, str)})
    bad = [c for c in cats if POLICY_CAT_RE.search(c)]
    if bad:
        res.add("categories", "warn", "security vendors categorise it as: " + md_cell(", ".join(bad), 120), "policy")


def compare_with_previous(res, prev):
    """Warn when a page quietly turned into something else since the last run (a domain takeover signal)."""
    if not prev or res.availability_fail or not res.final_url:
        return
    old_final, old_title = prev.get("final_url", ""), prev.get("title", "")
    a, b = _host_reg(old_final), _host_reg(res.final_url)
    if a and b and a != b:
        res.add("changed", "warn", f"now ends on {md_cell(b)} (was {md_cell(a)})", "security")
    if old_title and res.title and not OFFLINE_TITLE_RE.search(old_title) and not OFFLINE_TITLE_RE.search(res.title):
        if difflib.SequenceMatcher(None, old_title.lower(), res.title.lower()).ratio() < 0.5:
            res.add("changed", "warn", f"page title changed a lot (was: {md_cell(old_title, 60)}; now: {md_cell(res.title, 60)})", "security")


# ---------- report ----------
ICON = {"pass": "✅", "info": "ℹ️", "warn": "⚠️", "fail": "❌", "skip": "⏭️"}
HEAD = {"pass": "✅ PASS", "warn": "⚠️ REVIEW", "fail": "❌ FAIL"}


def markdown(res):
    out = [f"### Automated check: {HEAD[res.verdict]}", ""]
    line = f"`{md_cell(res.url)}`"
    if res.final_url and res.final_url != res.url:
        line += f" → `{md_cell(res.final_url)}`"
    if res.status:
        line += f" · HTTP {res.status}"
    out.append(line)
    if res.title:
        out.append(f"\nPage title: `{md_cell(res.title, 120)}`")
    if res.suggested_url:
        out.append(f"\nSuggested URL: `{md_cell(res.suggested_url)}`")
    out += ["", "| | Check | Result |", "|---|---|---|"]
    for f in res.findings:
        msg = re.sub(r"[|\r\n]", " ", f.message).replace("@", "(at)")
        out.append(f"| {ICON[f.level]} | {f.check} | {msg} |")
    out += ["", "_A ⚠️ row means a maintainer will take a closer look before deciding. It is not a rejection and you do not need to reply._",
            "_Automated checks reduce risk but do not guarantee a site is safe. A maintainer reviews every submission._"]
    if any(f.check == "virustotal" and "Google Safebrowsing" in f.message for f in res.findings):
        out.append("_Advisory provided by Google._")
    return "\n".join(out) + "\n"
