# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["fonttools==4.60.1", "skia-pathops==0.9.2", "uharfbuzz==0.51.1"]
# ///
"""Makes the fonts for the screens of games in script/fonts, and their metrics in script/runtime/metrics.ts.

Run it with: uv run tools/fonts.py
The fonts come from https://github.com/google/fonts, and a file that is not the one listed here is refused. Each becomes small files with
one weight and the characters below, without hints, ligatures, kerning and letters that are composed of others. `metrics.ts` has the kerning.
"""
import hashlib
import io
import pathlib
import urllib.parse
import urllib.request

import uharfbuzz as hb
from fontTools import subset
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.varLib import instancer

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "script/fonts"
SOURCE = "https://raw.githubusercontent.com/google/fonts/dbfdcd6cf817c18d0ea706577a40d9c490f2d821/ofl/"

# The name in a style, the folder, the font, its axes beside the weight, and the checksums of the font and its license.
FAMILIES = [
    ("sans", "inter", "Inter[opsz,wght].ttf", {"opsz": 20}, "29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031", "5b9321a4298cfeb6b34354164a1c3afc3db114569984c502b9b35d988fd58c57"),
    ("serif", "sourceserif4", "SourceSerif4[opsz,wght].ttf", {"opsz": 20}, "97b2d4da6e3cb494b5a1e66ae176914d852ccabef49e0c02c0df25f3e39aca0b", "5f94c3fd3a23131a417ab5a0c8452de57e70c3cfb9f604d88241f7065ebf9fd9"),
    ("mono", "jetbrainsmono", "JetBrainsMono[wght].ttf", {}, "48715a42ec242c21e9f02692891e147d022299a52e48d5e413e1a942193ffeda", "b2fe5e8987594e9ffd1d2ca52a2f5d73eb8335243893c5d6254b5ad69269591d"),
]
WEIGHTS = [("normal", 400), ("bold", 700)]

LETTERS = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x192, *range(0x218, 0x21C), *range(0x2C6, 0x2C8), *range(0x2D8, 0x2DE), 0x1E9E]
SIGNS = [
    *range(0x2010, 0x2028), *range(0x2030, 0x203B), 0x203D, 0x2044, 0x2070, *range(0x2074, 0x208F), *range(0x20A0, 0x20C0), 0x2113, 0x2116, 0x2117, 0x2120,
    0x2122, 0x2126, 0x212E, *range(0x2150, 0x215F), *range(0x2190, 0x2200), 0x2202, 0x2206, 0x220F, 0x2211, 0x2212, 0x2215, 0x2219, 0x221A, 0x221E,
    0x222B, 0x2248, 0x2260, 0x2264, 0x2265, *range(0x2300, 0x2400), *range(0x2460, 0x2474), *range(0x25A0, 0x27C0),
]
# Characters that are moved closer to each other or apart.
KERNED = [*range(0x20, 0x7F), *range(0xA1, 0x180), 0x2010, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2026]


def fetch(folder, name, digest):
    data = urllib.request.urlopen(SOURCE + folder + "/" + urllib.parse.quote(name)).read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(f"{name} is not the file that is expected")
    return data


def saved(font):
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def small(font):
    """The font with only what draws the characters."""
    options = subset.Options()
    options.layout_features = []
    options.hinting = False
    options.glyph_names = False
    options.notdef_outline = True
    options.name_IDs = [0, 1, 2, 14]
    options.drop_tables += ["BASE", "GPOS", "GSUB", "GDEF", "STAT", "DSIG", "MVAR", "HVAR", "avar", "gasp", "meta"]
    s = subset.Subsetter(options)
    s.populate(unicodes=LETTERS + SIGNS)
    s.subset(font)
    # One contour lies in another only where it is a hole.
    removeOverlaps(font)
    glyphs = font.getGlyphSet()
    for name in font.getGlyphOrder():
        if font["glyf"][name].isComposite():
            whole, pen = DecomposingRecordingPen(glyphs), TTGlyphPen(None)
            glyphs[name].draw(whole)
            whole.replay(pen)
            font["glyf"][name] = pen.glyph()
    return font


def kerning(data, cmap):
    """Pairs of classes with the units between them: characters, and which class each is in as a first and as a second one."""
    font = hb.Font(hb.Face(data))
    chars = [c for c in KERNED if c in cmap]
    alone = {}

    def width(text, kern):
        b = hb.Buffer()
        b.add_codepoints(text)
        b.guess_segment_properties()
        hb.shape(font, b, {"kern": kern, "liga": False, "calt": False, "clig": False, "ccmp": False, "locl": False})
        return sum(p.x_advance for p in b.glyph_positions)

    for c in chars:
        alone[c] = width([c], False)
    rows = [[width([a, b], True) - alone[a] - alone[b] for b in chars] for a in chars]
    first, second = {}, {}
    row_of, column_of = [], []
    for row in rows:
        row_of.append(first.setdefault(tuple(row), len(first)))
    for column in zip(*rows):
        column_of.append(second.setdefault(column, len(second)))
    table = [[0] * len(second) for _ in first]
    for i, row in enumerate(rows):
        for k, v in enumerate(row):
            table[row_of[i]][column_of[k]] = v
    empty_row, empty_column = first.get((0,) * len(chars)), second.get((0,) * len(chars))
    return {
        "first": {c: row_of[i] for i, c in enumerate(chars) if row_of[i] != empty_row},
        "second": {c: column_of[i] for i, c in enumerate(chars) if column_of[i] != empty_column},
        "between": [[] if i == empty_row else row for i, row in enumerate(table)],
    }


def numbers(table):
    return "{" + ",".join(f"{k}:{v}" for k, v in sorted(table.items())) + "}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lines = []
    for number, (family, folder, name, axes, digest, license_digest) in enumerate(FAMILIES):
        source = fetch(folder, name, digest)
        (OUT / f"{family}.license.txt").write_bytes(fetch(folder, "OFL.txt", license_digest))
        lines.append(f"  {family}: {{")
        for k, (weight, value) in enumerate(WEIGHTS):
            whole = instancer.instantiateVariableFont(TTFont(io.BytesIO(source)), {**axes, "wght": value}, inplace=True)
            kern = kerning(saved(whole), whole.getBestCmap())
            font = small(whole)
            path = OUT / (f"{family}.ttf" if weight == "normal" else f"{family}_bold.ttf")
            font.save(path)
            cmap = font.getBestCmap()
            widths = {c: font["hmtx"][g][0] for c, g in cmap.items()}
            h = font["hhea"]
            between = "[" + ",".join("[" + ",".join(map(str, row)) + "]" for row in kern["between"]) + "]"
            lines += [
                f"    {weight}: {{",
                f"      number: {number * 2 + k}, em: {font['head'].unitsPerEm}, up: {h.ascent}, down: {-h.descent}, gap: {h.lineGap},",
                f"      widths: {numbers(widths)},",
                f"      first: {numbers(kern['first'])},",
                f"      second: {numbers(kern['second'])},",
                f"      between: {between},",
                "    },",
            ]
            print(f"{path.name}: {path.stat().st_size // 1024} KB, {len(widths)} characters, {len(kern['between'])} by {max(map(len, kern['between']), default=0)} classes of kerning")
        lines.append("  },")
    text = "\n".join([
        "/** The sizes of the letters in script/fonts, in units of which `em` make up the size of a text. tools/fonts.py writes this file. */",
        'import type { Fonts } from "./ui.js"',
        "",
        "export const fonts: Fonts = {",
        *lines,
        "}",
        "",
    ])
    path = ROOT / "script/runtime/metrics.ts"
    path.write_text(text)
    print(f"{path.name}: {len(text) // 1024} KB")


main()
