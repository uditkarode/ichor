#!/bin/sh
# Downloads the alley and the people who stand in it.
set -e
cd "$(dirname "$0")/../.."
uv run tools/alley.py
uv run tools/standing.py
