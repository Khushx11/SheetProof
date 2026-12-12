#!/bin/sh
set -eu
out=$(mktemp -d)
cp -R inventory "$out/"
cp hosting/app.py hosting/vercel.json hosting/.python-version hosting/requirements.txt "$out/"
(cd "$out" && patch -s -p1) < hosting/browser.patch
printf '%s\n' "$out"
