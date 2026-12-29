"""The licenses that models of others are under, by the words of licenses/sources.json. `ichor pack` reads there which of them may be passed
on with a game."""
import json
import pathlib
import re

LIST = pathlib.Path(__file__).resolve().parent.parent / "licenses/sources.json"
# The word for all that allows less than to pass a model on, changed and in a game that is sold.
LESS = "not to pass on"
# What VRM 0 calls them.
OF_VRM_0 = {"CC0": "CC0", "CC_BY": "CC BY 4.0"}


def known():
    """The address of each license, or "" for one that has none, by its word."""
    return {x["name"]: x.get("url", "") for x in json.loads(LIST.read_text())["licenses"]}


def named(text):
    """The word for a license that is told by its word or by its address, as in "CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/)". ""
    for one that is not in the list."""
    words = known()
    if text in words:
        return text
    plain = lambda url: re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    told = {plain(url) for url in re.findall(r"https?://[^\s()<>\"]+", text)}
    return next((word for word, url in words.items() if url and plain(url) in told), "")


def of_vrm(meta, version):
    """The word for what the `meta` of a VRM file allows. "" when it names no license."""
    if version == "0":
        name = meta.get("licenseName")
        return "" if not name else OF_VRM_0.get(name, LESS) if meta.get("commercialUssageName") != "Disallow" else LESS
    if not meta.get("licenseUrl"):
        return ""
    # A figure is a changed model.
    all_of_it = meta.get("allowRedistribution") is True and meta.get("modification") == "allowModificationRedistribution" and meta.get("commercialUsage") == "corporation"
    return "VRM 1.0" if all_of_it and not meta.get("otherLicenseUrl") else LESS
