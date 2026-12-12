"""Tunable numbers for the checks live in data/settings.yml. Missing keys fall back to these defaults."""
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parent.parent / "data" / "settings.yml"
DEFAULTS = {
    "young_domain_days": 90,       # a domain younger than this gets a warning
    "dead_after_weeks": 2,         # failing this many weekly checks in a row = "probably dead"
    "cert_warn_days": 14,          # warn when the HTTPS certificate expires within this many days
    "parked_min_chars": 300,       # a page with less text than this looks parked or empty
    "max_third_party_scripts": 10, # more third-party script hosts than this looks ad heavy
    "vt_malicious_fail": 3,        # this many VirusTotal engines saying "malicious" = fail
    "block_suites": True,          # refuse submissions that are a collection of tools
    "max_per_host": 3,             # most entries allowed from one website (shared hosts like github.io are exempt)
}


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
        elif isinstance(DEFAULTS[k], bool):
            if not isinstance(v, bool):
                errors.append(f"settings.yml: {k} must be true or false")
        elif not isinstance(v, int) or isinstance(v, bool) or v < 1:
            errors.append(f"settings.yml: {k} must be a whole number of at least 1")
    return errors
