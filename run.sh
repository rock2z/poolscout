#!/bin/sh
# PoolScout one-command run (free tier works, no key needed)
set -e
cd "$(dirname "$0")"
PYTHONPATH=src python3 -m poolscout.main --pages "${1:-2}" --out briefs
