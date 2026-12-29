#!/bin/sh
# Makes the people of the café, who are in this game, and downloads its art.
set -e
cd "$(dirname "$0")/../.."
sh games/cafe_night/fetch.sh
uv run tools/after_hours.py
