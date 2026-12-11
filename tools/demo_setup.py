"""Prepare the README security demos on any OS (Decision Q180).

    python tools/demo_setup.py            # writes demo-out/ (git-ignored)

Creates, from scratch each time:

- demo-out/tampered/: a copy of examples/ whose counter.js has one extra line,
  so its digest no longer matches examples/policy.json;
- demo-out/bad-policy.json: a policy with an unsupported version.

It prints the SHA-256 of examples/counter.js and of the tampered copy, so no
`shasum` command is needed.
"""
import argparse
import hashlib
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description="Prepare the README security demos")
    ap.add_argument("--out", default=os.path.join(ROOT, "demo-out"))
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    if os.path.exists(out):
        shutil.rmtree(out)
    tampered = os.path.join(out, "tampered")
    shutil.copytree(os.path.join(ROOT, "examples"), tampered)
    with open(os.path.join(tampered, "counter.js"), "ab") as f:
        f.write(b"// changed\n")
    with open(os.path.join(out, "bad-policy.json"), "wb") as f:
        f.write(b'{"version": 2, "documents": []}')
    print(f"examples/counter.js           sha256 {sha256(os.path.join(ROOT, 'examples', 'counter.js'))}")
    print(f"tampered copy of counter.js   sha256 {sha256(os.path.join(tampered, 'counter.js'))}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
