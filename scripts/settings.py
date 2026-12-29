"""Tunable numbers for the checks live in data/settings.yml. Missing keys fall back to these defaults."""
import re
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parent.parent / "data" / "settings.yml"
DEFAULTS = {
    "young_domain_days": 90,       # a domain younger than this gets a warning
    "dead_after_weeks": 2,         # failing this many weekly checks in a row = "probably dead"
    "question_wait_days": 14,      # the weekly report lists a "question" issue without a reply after this many days
    "cert_warn_days": 14,          # warn when the HTTPS certificate expires within this many days
    "parked_min_chars": 300,       # a page with less text than this looks parked or empty
    "max_third_party_scripts": 10, # more third-party script hosts than this looks ad heavy
    "vt_malicious_fail": 3,        # this many VirusTotal engines saying "malicious" = fail
    "block_suites": True,          # refuse submissions that are a collection of tools
    "max_per_host": 3,             # most entries allowed from one website (shared platforms count per tenant)
    "shared_host_requires_repo": True,  # sites on shared hosting (github.io, vercel.app, railway.app...) must link their source repository
    # A tool NAME with one of these words is refused (it is a collection, not one tool). Also refused as a new category name.
    "suite_block_words": ["toolbox", "toolkit", "tool hub", "utility hub", "utilities", "all-in-one", "suite", "collection", "bundle", "misc", "miscellaneous"],
    # Sites about these topics are out of scope for the list (crypto, trading, gambling, adult). Matched in the submitted
    # name, description and link; the page title only produces a warning. Ambiguous words such as "crypto" alone
    # (cryptography tools are fine) or "token" are deliberately not in the list.
    "block_topics": True,
    "blocked_topic_words": ["bitcoin", "ethereum", "solana", "binance", "nft", "nfts", "web3", "blockchain", "defi", "dapp", "airdrop",
                            "memecoin", "cryptocurrency", "crypto currency", "crypto coin", "crypto board", "crypto dashboard",
                            "crypto tracker", "crypto portfolio", "crypto trading", "crypto price", "crypto wallet", "crypto signals",
                            "crypto exchange", "crypto market", "crypto screener", "tokenomics", "token presale", "staking",
                            "yield farming", "forex", "betting", "casino", "gambling", "porn", "nsfw", "onlyfans", "escort", "xxx"],
    # Links to pages on these sites are refused: they host other people's posts, shared chats, videos or short links,
    # not the tool itself. A subdomain of a listed site is refused too.
    "blocked_hosts": ["artigram.cafeboon.com", "claude.site", "claude.ai", "chatgpt.com", "gemini.google.com", "perplexity.ai",
                      "gist.github.com", "pastebin.com", "bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rebrand.ly",
                      "linktr.ee", "t.me", "facebook.com", "instagram.com", "x.com", "twitter.com", "linkedin.com", "youtube.com",
                      "youtu.be", "reddit.com", "medium.com", "play.google.com", "apps.apple.com"],
    # Softer hints: shown to the maintainer as a warning, nothing is refused.
    "suite_hint_words": ["hub", "utility", "platform", "studio", "workbench", "portal", "developer tools", "online tools", "web tools", "dev tools"],
}


def words_re(words):
    """Whole-word, case-insensitive regex for a list of words/phrases (spaces and dashes match each other)."""
    parts = [r"(?<![\w])" + re.escape(w.strip()).replace(r"\ ", r"[\s-]+").replace(r"\-", r"[\s-]+") + r"(?![\w])" for w in words if str(w).strip()]
    return re.compile("|".join(parts), re.I) if parts else None


def load(path=None):
    path = path or PATH
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else None
    merged = dict(DEFAULTS)
    merged.update(raw or {})
    return merged


def validate(path=None):
    """Returns a list of problems (empty when the file is fine or missing)."""
    path = path or PATH
    if not Path(path).exists():
        return []
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        return ["settings.yml must be a list of key: value lines"]
    errors = []
    for k, v in raw.items():
        if k not in DEFAULTS:
            errors.append(f"settings.yml: unknown setting {k!r}")
        elif isinstance(DEFAULTS[k], list):
            if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
                errors.append(f"settings.yml: {k} must be a list of words")
        elif isinstance(DEFAULTS[k], bool):
            if not isinstance(v, bool):
                errors.append(f"settings.yml: {k} must be true or false")
        elif not isinstance(v, int) or isinstance(v, bool) or v < 1:
            errors.append(f"settings.yml: {k} must be a whole number of at least 1")
    return errors
