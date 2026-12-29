#!/bin/sh
# Downloads the street of this game, and makes the people of the café, one of whom is in it.
set -e
cd "$(dirname "$0")/../.."
sh tools/fetch_bistro.sh
sh games/cafe_night/fetch.sh
