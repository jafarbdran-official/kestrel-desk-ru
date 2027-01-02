#!/usr/bin/env python3
"""Ping IndexNow with the article URLs changed by this push.

Runs from the deploy workflow. Reads the repo's host from the repo name,
collects changed content/articles/*.md files, maps each to its live URL
(/YYYY/MM/<slug>.html from the front-matter date) and posts them to
https://api.indexnow.org/indexnow.
"""
import json
import os
import re
import subprocess
import urllib.request

KEY = "07ce2888e9798b901f033bb838d166d7"
ENDPOINT = "https://api.indexnow.org/indexnow"
HOSTS = {
    "kestrel-desk": "news.jafarbdran.com",
    "kestrel-desk-en": "en-news.jafarbdran.com",
    "kestrel-desk-es": "es-news.jafarbdran.com",
    "kestrel-desk-de": "de-news.jafarbdran.com",
    "kestrel-desk-fr": "fr-news.jafarbdran.com",
    "kestrel-desk-ru": "ru-news.jafarbdran.com",
    "kestrel-desk-pt": "pt-news.jafarbdran.com",
}


def host():
    repo = os.environ.get("GITHUB_REPOSITORY", "").split("/")[-1]
    return HOSTS.get(repo)


def changed():
    before = os.environ.get("BEFORE_SHA", "").strip()
    if not before or set(before) == {"0"}:
        return []
    out = subprocess.run(
        ["git", "diff", "--name-only", before, "HEAD", "--", "content/articles"],
        capture_output=True, text=True,
    )
    return [l.strip() for l in out.stdout.splitlines() if l.strip().endswith(".md")]


def url_for(path):
    try:
        txt = open(path, encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r'^date:\s*"?(\d{4})-(\d{2})', txt, re.M)
    if not m:
        return None
    slug = os.path.basename(path)[:-3]
    return "https://%s/%s/%s/%s.html" % (host(), m.group(1), m.group(2), slug)


def main():
    h = host()
    if not h:
        print("indexnow: unknown repo, skipping")
        return 0
    urls = []
    for p in changed():
        u = url_for(p)
        if u and u not in urls:
            urls.append(u)
    if not urls:
        print("indexnow: no changed articles in this push, nothing to send")
        return 0
    payload = {
        "host": h,
        "key": KEY,
        "keyLocation": "https://%s/%s.txt" % (h, KEY),
        "urlList": urls[:10000],
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print("indexnow: %s -> %s (%d urls)" % (h, resp.status, len(urls)))
            print("indexnow: sent " + " ".join(urls))
    except urllib.error.HTTPError as e:
        print("indexnow: %s -> HTTP %s %s" % (h, e.code, e.read()[:300]))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
