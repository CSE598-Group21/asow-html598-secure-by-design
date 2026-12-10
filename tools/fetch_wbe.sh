#!/bin/sh
# Fetch the pinned Web Browser Engineering checkout into vendor/wbe.
#
# Spec §1 / Appendix A: pin the upstream source at a fixed commit.
# Decision Q169: clone github.com/browserengineering/book into vendor/wbe at
# the SHA in vendor/WBE_PIN. If vendor/wbe already exists, accept it only if
# HEAD is exactly the pin; otherwise report the mismatch and stop without
# changing anything.
#
#   sh tools/fetch_wbe.sh
set -eu
cd "$(dirname "$0")/.."
PIN=$(tr -d ' \n\r' < vendor/WBE_PIN)
DIR=vendor/wbe
URL=https://github.com/browserengineering/book

if [ -e "$DIR" ]; then
    if ! HEAD=$(git -C "$DIR" rev-parse HEAD 2>/dev/null) || [ "$(cd "$DIR" && git rev-parse --show-toplevel 2>/dev/null)" != "$(cd "$DIR" && pwd -P)" ]; then
        echo "fetch_wbe: $DIR exists but is not a git checkout; stopping without changes" >&2
        exit 1
    fi
    if [ "$HEAD" = "$PIN" ]; then
        echo "fetch_wbe: $DIR already at $PIN"
        exit 0
    fi
    echo "fetch_wbe: SHA mismatch: $DIR is at $HEAD, expected $PIN; stopping without changes" >&2
    exit 1
fi

git clone --quiet --filter=blob:none --no-checkout "$URL" "$DIR"
git -C "$DIR" -c advice.detachedHead=false checkout --quiet "$PIN"
HEAD=$(git -C "$DIR" rev-parse HEAD)
if [ "$HEAD" != "$PIN" ]; then
    echo "fetch_wbe: SHA mismatch after checkout: $HEAD, expected $PIN" >&2
    exit 1
fi
echo "fetch_wbe: $DIR at $PIN"
