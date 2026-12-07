"""Find the Zenodo DOI of a published GitHub release (Zenodo-GitHub integration).

Zenodo archives a GitHub repository automatically when a release is PUBLISHED, provided the
repository is switched on at https://zenodo.org/account/settings/github/ . Archiving takes from
a few seconds to several minutes; this script waits and then prints the DOIs.

Usage:
    python release_kit/zenodo_doi.py --repo zulfiyor/DeClim --tag v2.1.3 [--wait 900] [--out FILE]

Two independent ways are tried:
  1. the Zenodo records API: the record whose related identifier is
     https://github.com/<repo>/tree/<tag> (the version DOI of exactly this release);
  2. the Zenodo badge redirect https://zenodo.org/badge/latestdoi/<GitHub repository id>
     (the DOI of the newest archived release).
Only the Python standard library is used (certifi is used when it is installed).
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ZENODO_API = "https://zenodo.org/api/records"
UA = {"User-Agent": "DeClim-release-script", "Accept": "application/json"}


def _ctx() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30, context=_ctx()) as r:
        return json.load(r)


def _related(md: dict) -> list[str]:
    out = []
    for x in md.get("related_identifiers") or []:
        out.append(str(x.get("identifier", "")).strip().rstrip("/").lower())
    return out


def _doi_of(hit: dict) -> tuple[str, str]:
    doi = hit.get("doi") or (hit.get("pids", {}).get("doi", {}) or {}).get("identifier", "")
    concept = hit.get("conceptdoi") or ""
    if not concept:
        concept = (hit.get("parent", {}).get("pids", {}).get("doi", {}) or {}).get("identifier", "")
    return str(doi or ""), str(concept or "")


def search_record(repo: str, tag: str) -> tuple[str, str]:
    """Version DOI and concept DOI of the record for this exact tag, or ('', '')."""
    want = f"https://github.com/{repo}/tree/{tag}".lower()
    queries = [
        f'metadata.related_identifiers.identifier:"https://github.com/{repo}/tree/{tag}"',
        f'related_identifiers.identifier:"https://github.com/{repo}/tree/{tag}"',
        f'"github.com/{repo}"',
        f'"{repo.split("/")[-1]}"',
    ]
    for q in queries:
        url = ZENODO_API + "?" + urllib.parse.urlencode(
            {"q": q, "sort": "mostrecent", "size": 50, "all_versions": "true"})
        try:
            data = _get_json(url)
        except Exception:
            continue
        for hit in data.get("hits", {}).get("hits", []) or []:
            md = hit.get("metadata", {}) or {}
            rel = _related(md)
            same_tag = want in rel or (
                str(md.get("version", "")).strip() in (tag, tag.lstrip("v"))
                and any(f"github.com/{repo}".lower() in r for r in rel))
            if same_tag:
                doi, concept = _doi_of(hit)
                if doi:
                    return doi, concept
    return "", ""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def badge_doi(repo: str) -> str:
    """DOI of the newest Zenodo version of the repository via the badge redirect, or ''."""
    try:
        gh = _get_json(f"https://api.github.com/repos/{repo}")
        rid = gh.get("id")
    except Exception:
        return ""
    if not rid:
        return ""
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=_ctx()))
    req = urllib.request.Request(f"https://zenodo.org/badge/latestdoi/{rid}", headers=UA)
    try:
        opener.open(req, timeout=30)
        return ""
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location", "") if e.code in (301, 302, 303, 307, 308) else ""
    except Exception:
        return ""
    if "doi.org/" in loc:
        return loc.split("doi.org/", 1)[1].strip()
    if "/records/" in loc:  # some Zenodo versions redirect to the record page
        return "10.5281/zenodo." + loc.rstrip("/").split("/")[-1]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="GitHub owner/repository, e.g. zulfiyor/DeClim")
    ap.add_argument("--tag", required=True, help="release tag, e.g. v2.1.3")
    ap.add_argument("--wait", type=int, default=900, help="seconds to wait for Zenodo (default 900)")
    ap.add_argument("--out", default="", help="text file to write the DOIs to")
    a = ap.parse_args()

    print(f"Waiting for Zenodo to archive {a.repo} {a.tag} (up to {a.wait // 60} min) ...")
    t_end = time.time() + max(0, a.wait)
    doi = concept = ""
    while True:
        doi, concept = search_record(a.repo, a.tag)
        if doi:
            break
        if time.time() >= t_end:
            break
        time.sleep(30)
        print("  ... not yet")
    latest = badge_doi(a.repo)

    if not doi and not latest:
        print("\nNo Zenodo DOI found yet.")
        print("Check that the repository is switched ON at https://zenodo.org/account/settings/github/")
        print("(it must be ON before the release is published). If it was, Zenodo may still be working:")
        print(f"run later:  python release_kit/zenodo_doi.py --repo {a.repo} --tag {a.tag} --wait 0")
        return 1

    lines = [f"Repository : https://github.com/{a.repo}", f"Release    : {a.tag}"]
    if doi:
        lines.append(f"Version DOI: {doi}   (cite this one for {a.tag}: https://doi.org/{doi})")
    if concept:
        lines.append(f"Concept DOI: {concept}   (always resolves to the newest version)")
    if latest and latest != doi:
        lines.append(f"Newest DOI (badge): {latest}" + ("" if doi else "   - check on zenodo.org that it is " + a.tag))
    text = "\n".join(lines)
    print("\n" + text)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"\nSaved to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
