#!/bin/sh
# Makes the dog of this game. Run it after the downloads under "How to run it" in TECHNICAL.md.
set -e
cd "$(dirname "$0")/../.."
uv run tools/animals.py dog
