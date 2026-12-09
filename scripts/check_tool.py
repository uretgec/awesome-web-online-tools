#!/usr/bin/env python3
"""Check one URL.  python scripts/check_tool.py https://example.com [--markdown|--json]

Optional env: GSB_API_KEY (Google Safe Browsing), VT_API_KEY (VirusTotal). Missing keys are skipped.
"""
import argparse, json, os, sys
from dataclasses import asdict
import requests
import checklib as C


def run(url, use_gsb=True, use_vt=True, session=None):
    session = session or requests.Session()
    res = C.check_basic(url, session)
    gkey, vkey = os.environ.get("GSB_API_KEY"), os.environ.get("VT_API_KEY")
    if use_gsb:
        if gkey:
            try:
                C.apply_gsb(res, C.gsb_lookup([url, res.final_url or url], gkey, session))
            except Exception as e:
                res.add("safe-browsing", "info", f"lookup failed ({type(e).__name__})")
        else:
            res.add("safe-browsing", "skip", "GSB_API_KEY not set")
    if use_vt:
        if vkey and not res.dns_fail:  # VT's second opinion matters most when our own visit failed
            try:
                C.apply_vt(res, C.VirusTotal(vkey, session).report(res.final_url or url), res.final_url or url)
            except Exception as e:
                res.add("virustotal", "info", f"lookup failed ({type(e).__name__})")
        elif not vkey:
            res.add("virustotal", "skip", "VT_API_KEY not set")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--no-gsb", action="store_true")
    ap.add_argument("--no-vt", action="store_true")
    ap.add_argument("--fail-on", choices=["none", "warn", "fail"], default="none")
    a = ap.parse_args()
    res = run(a.url, not a.no_gsb, not a.no_vt)
    if a.json:
        print(json.dumps({**asdict(res), "verdict": res.verdict}, ensure_ascii=False, indent=1))
    elif a.markdown:
        print(C.markdown(res))
    else:
        print(f"{res.verdict.upper()}  {res.url}")
        for f in res.findings:
            print(f"  {C.ICON[f.level]} {f.check}: {f.message}")
    bad = {"none": set(), "warn": {"warn", "fail"}, "fail": {"fail"}}[a.fail_on]
    sys.exit(1 if res.verdict in bad else 0)


if __name__ == "__main__":
    main()
