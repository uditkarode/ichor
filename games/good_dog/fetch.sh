#!/bin/sh
# Makes the people of the café and the animals, who are in this game.
set -e
cd "$(dirname "$0")/../.."
sh games/cafe_night/fetch.sh
uv run tools/animals.py
