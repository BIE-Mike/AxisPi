#!/bin/sh
set -eu
cd "$(dirname "$0")"
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp runtime/*.py "$d/"
mkdir "$d/data"
cp runtime/fleet.example.json "$d/data/fleet.json"
python3 -m json.tool runtime/flows.json >/dev/null
python3 tools/check.py
bash -n install.sh
bash -n tools/lean.sh
python3 -B tools/test_bootstrap.py
cd "$d"
python3 -m compileall -q .
for f in test_*.py; do python3 "$f"; done
