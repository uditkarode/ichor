#!/bin/sh
# Makes the café, whose things or people are in this game.
set -e
cd "$(dirname "$0")/../.."
sh games/cafe_night/fetch.sh
