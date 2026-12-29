#!/bin/sh
# Makes the café and its people. Run it after the downloads under "How to run it" in TECHNICAL.md.
set -e
cd "$(dirname "$0")/../.."
uv run tools/scan_maps.py
uv run tools/scans.py
uv run tools/honore.py
