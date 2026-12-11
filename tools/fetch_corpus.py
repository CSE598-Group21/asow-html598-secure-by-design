"""Fetch the real-world corpus once into realworld/ (git-ignored).

Decision Q159: snapshots stay out of Git; this script and tools/corpus.json
record the sources so the fetch can be reproduced. This is a maintenance tool
and does not use the browser's broker.

    .venv/bin/python tools/fetch_corpus.py
"""
import datetime
import hashlib
import json
import os
import ssl
import sys
import urllib.request

import certifi

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "realworld")
LIMIT = 8 * 1024 * 1024


def main():
    with open(os.path.join(ROOT, "tools", "corpus.json"), encoding="utf-8") as f:
        pages = json.load(f)["pages"]
    os.makedirs(OUT, exist_ok=True)
    ctx = ssl.create_default_context(cafile=certifi.where())
    manifest = []
    for page in pages:
        req = urllib.request.Request(page["url"], headers={
            "User-Agent": "HTML598-corpus/1.0 (CSE 598 coursework; one-time snapshot)"})
        entry = dict(page)
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                data = resp.read(LIMIT + 1)
                entry.update(status=resp.status, content_type=resp.headers.get("Content-Type"),
                             final_url=resp.geturl())
        except Exception as e:  # recorded, not fatal
            entry.update(error=f"{type(e).__name__}: {e}")
            manifest.append(entry)
            print(f"FAIL {page['id']}: {entry['error']}", file=sys.stderr)
            continue
        path = os.path.join(OUT, page["id"] + ".html")
        with open(path, "wb") as f:
            f.write(data)
        entry.update(file=os.path.relpath(path, ROOT), bytes=len(data),
                     sha256=hashlib.sha256(data).hexdigest(),
                     fetched=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
        manifest.append(entry)
        print(f"ok   {page['id']}: {len(data)} bytes", file=sys.stderr)
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8", newline="") as f:
        json.dump(manifest, f, indent=1)
    return 0 if all("error" not in e for e in manifest) else 1


if __name__ == "__main__":
    sys.exit(main())
