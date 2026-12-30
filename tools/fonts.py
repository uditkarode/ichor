# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["fonttools==4.60.1", "skia-pathops==0.9.2", "uharfbuzz==0.51.1"]
# ///
"""Makes the fonts for the screens of games in script/fonts, and their metrics in script/runtime/metrics.ts.

Run it with: uv run tools/fonts.py
With a game, as in `uv run tools/fonts.py games/moths`, it makes fonts for the letters of Japanese, Chinese and Korean that the texts of
that game use, in its folder assets/fonts: one file for each of texts/ja.ts, texts/zh.ts, texts/zh_tw.ts and texts/ko.ts that is there.
Run it again when these texts change.
With a name and a font of google/fonts, as in `uv run tools/fonts.py games/moths title "jost/Jost[wght].ttf" 400 700`, it makes a font of any
kind for that game, for `fontFamily: "title"`. The numbers are the weights for normal and bold, 400 and none when they are left out. A font
with the name sans, serif or mono takes the place of the engine's in that game, also on the pause screen.

The fonts come from https://github.com/google/fonts, and a file that is not the one listed here is refused. Each becomes small files with
one weight and the characters below, without hints, ligatures, kerning and letters that are composed of others. `metrics.ts` has the kerning.
"""
import hashlib
import io
import json
import pathlib
import sys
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

LETTERS = [
    *range(0x20, 0x7F), *range(0xA0, 0x180), 0x192, *range(0x218, 0x21C), *range(0x2C6, 0x2C8), *range(0x2D8, 0x2DE), 0x1E9E,
    # Greek, and the letters of all languages that write Cyrillic.
    *range(0x384, 0x3CF), *range(0x400, 0x460), *range(0x48A, 0x530),
]
SIGNS = [
    *range(0x2010, 0x2028), *range(0x2030, 0x203B), 0x203D, 0x2044, 0x2070, *range(0x2074, 0x208F), *range(0x20A0, 0x20C0), 0x2113, 0x2116, 0x2117, 0x2120,
    0x2122, 0x2126, 0x212E, *range(0x2150, 0x215F), *range(0x2190, 0x2200), 0x2202, 0x2206, 0x220F, 0x2211, 0x2212, 0x2215, 0x2219, 0x221A, 0x221E,
    0x222B, 0x2248, 0x2260, 0x2264, 0x2265, *range(0x2300, 0x2400), *range(0x2460, 0x2474), *range(0x25A0, 0x27C0),
]
# Fonts for the languages whose letters are too many to have them all, by the name of the file in texts/.
LARGE = {
    "ja": ("notosansjp", "NotoSansJP[wght].ttf", "c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f"),
    "zh": ("notosanssc", "NotoSansSC[wght].ttf", "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da"),
    "zh_tw": ("notosanstc", "NotoSansTC[wght].ttf", "864727d210d54f2537bbe23b3a839436c3992af72de9322af5270897246bd44f"),
    "ko": ("notosanskr", "NotoSansKR[wght].ttf", "194018e6b2b293a7964f037b25c0249ce1418bc9ab3c971060a03aa57861e252"),
}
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


def small(font, letters):
    """The font with only what draws these characters."""
    options = subset.Options()
    options.layout_features = []
    options.hinting = False
    options.glyph_names = False
    options.notdef_outline = True
    options.name_IDs = [0, 1, 2, 14]
    options.drop_tables += ["BASE", "GPOS", "GSUB", "GDEF", "STAT", "DSIG", "MVAR", "HVAR", "avar", "gasp", "meta"]
    s = subset.Subsetter(options)
    s.populate(unicodes=letters)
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
    return json.dumps(dict(sorted(table.items())), separators=(",", ":"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    families = []
    for number, (family, folder, name, axes, digest, license_digest) in enumerate(FAMILIES):
        source = fetch(folder, name, digest)
        (OUT / f"{family}.license.txt").write_bytes(fetch(folder, "OFL.txt", license_digest))
        weights = []
        for k, (weight, value) in enumerate(WEIGHTS):
            whole = instancer.instantiateVariableFont(TTFont(io.BytesIO(source)), {**axes, "wght": value}, inplace=True)
            kern = kerning(saved(whole), whole.getBestCmap())
            font = small(whole, LETTERS + SIGNS)
            path = OUT / (f"{family}.ttf" if weight == "normal" else f"{family}_bold.ttf")
            font.save(path)
            cmap = font.getBestCmap()
            widths = {c: font["hmtx"][g][0] for c, g in cmap.items()}
            h = font["hhea"]
            weights.append("\n".join([
                f'    "{weight}": {{',
                f'      "number": {number * 2 + k}, "em": {font["head"].unitsPerEm}, "up": {h.ascent}, "down": {-h.descent}, "gap": {h.lineGap},',
                f'      "widths": {numbers(widths)},',
                f'      "first": {numbers(kern["first"])},',
                f'      "second": {numbers(kern["second"])},',
                f'      "between": {json.dumps(kern["between"], separators=(",", ":"))}',
                "    }",
            ]))
            print(f"{path.name}: {path.stat().st_size // 1024} KB, {len(widths)} characters, {len(kern['between'])} by {max(map(len, kern['between']), default=0)} classes of kerning")
        families.append(f'  "{family}": {{\n' + ",\n".join(weights) + "\n  }")
    text = "\n".join([
        "/** The sizes of the letters in script/fonts, in units of which `em` make up the size of a text. tools/fonts.py writes this file. */",
        'import type { Fonts } from "./ui.js"',
        "",
        "// The scripts read so many numbers from JSON in a fraction of the time that they take as code.",
        "export const fonts = JSON.parse(`{",
        ",\n".join(families),
        "}`) as Fonts",
        "",
    ])
    path = ROOT / "script/runtime/metrics.ts"
    path.write_text(text)
    print(f"{path.name}: {len(text) // 1024} KB")


def sizes_of(font, file, kern=None):
    """What fonts.json has about a file of a font."""
    h = font["hhea"]
    widths = {c: font["hmtx"][g][0] for c, g in font.getBestCmap().items()}
    return {"file": file, "em": font["head"].unitsPerEm, "up": h.ascent, "down": -h.descent, "gap": h.lineGap, "widths": widths, **(kern or {})}


def write_list(out, fonts, replaces):
    """Writes fonts.json, the list of the fonts of a game: `name` in styles, or the language with `language`, `font` with the title,
    `license` with the file that has its text, and the sizes of the letters. Those that `replaces` is true for are left out of what is there."""
    path = out / "fonts.json"
    old = json.loads(path.read_text()) if path.exists() else []
    path.write_text(json.dumps([*(x for x in old if not replaces(x)), *fonts], separators=(",", ":")))


def title_of(font):
    """What a font calls itself, without its weight."""
    return font["name"].getDebugName(16) or font["name"].getDebugName(1)


def own_font(game, name, source, normal=400, bold=None):
    """Makes one font for the screens of a game, out of a file of google/fonts."""
    out = game / "assets/fonts"
    out.mkdir(parents=True, exist_ok=True)
    folder, file = source.split("/")
    data = urllib.request.urlopen(SOURCE + folder + "/" + urllib.parse.quote(file)).read()
    (out / f"{name}.license.txt").write_bytes(urllib.request.urlopen(SOURCE + folder + "/OFL.txt").read())
    about = {"name": name, "font": title_of(TTFont(io.BytesIO(data))), "license": f"{name}.license.txt"}
    for weight, value in (("normal", normal), ("bold", bold)):
        if value is None:
            continue
        whole = TTFont(io.BytesIO(data))
        if "fvar" in whole:
            whole = instancer.instantiateVariableFont(whole, {a.axisTag: float(value) if a.axisTag == "wght" else a.defaultValue for a in whole["fvar"].axes}, inplace=True)
        kern = kerning(saved(whole), whole.getBestCmap())
        font = small(whole, LETTERS + SIGNS)
        path = out / (f"{name}.ttf" if weight == "normal" else f"{name}_bold.ttf")
        font.save(path)
        about[weight] = sizes_of(font, path.name, kern)
        print(f"{path}: {path.stat().st_size // 1024} KB, {len(about[weight]['widths'])} characters")
    write_list(out, [about], lambda x: x["name"] == name)


def for_game(game):
    """Writes the fonts for the large alphabets that the texts of a game use, and `fonts.json` with the sizes of their letters."""
    known = {*LETTERS, *SIGNS}
    out = game / "assets/fonts"
    fonts = []
    for language, (folder, name, digest) in LARGE.items():
        texts = game / "texts" / f"{language}.ts"
        if not texts.exists():
            continue
        # The marks that go with these letters, and those that a player can type with a keyboard of the language.
        letters = {ord(c) for c in texts.read_text() if ord(c) > 0x7F and ord(c) not in known} | {*range(0x3000, 0x3003), *range(0x3008, 0x3012), 0xFF01, 0xFF08, 0xFF09, 0xFF0C, 0xFF0E, 0xFF1A, 0xFF1B, 0xFF1F}
        # The words of the pause screen, and the names of the languages.
        words = (ROOT / "script/runtime/words.ts").read_text()
        of_menu = words[words.index("const NAMES"):] + (words[words.index("const ja"):words.index("const ALL")] if language == "ja" else "")
        letters |= {ord(c) for c in of_menu if ord(c) >= 0x2E80}
        if language == "ja":
            letters |= {*range(0x3041, 0x3097), *range(0x30A1, 0x30FD)}
        source = fetch(folder, name, digest)
        out.mkdir(parents=True, exist_ok=True)
        (out / "license.txt").write_bytes(urllib.request.urlopen(SOURCE + folder + "/OFL.txt").read())
        about = {"name": language, "language": True, "font": title_of(TTFont(io.BytesIO(source))), "license": "license.txt"}
        for weight, value in WEIGHTS:
            font = small(instancer.instantiateVariableFont(TTFont(io.BytesIO(source)), {"wght": value}, inplace=True), letters)
            path = out / (f"{language}.ttf" if weight == "normal" else f"{language}_bold.ttf")
            font.save(path)
            about[weight] = sizes_of(font, path.name)
            widths = about[weight]["widths"]
            missing = {ord(c) for c in texts.read_text() if ord(c) in letters} - set(widths)
            print(f"{path}: {path.stat().st_size // 1024} KB, {len(widths)} characters" + (f", and it lacks {' '.join(map(chr, sorted(missing)))}" if missing else ""))
        fonts.append(about)
    if fonts:
        write_list(out, fonts, lambda x: x.get("language"))
    else:
        print(f"{game}/texts has none of {', '.join(f'{x}.ts' for x in LARGE)}")


if len(sys.argv) > 3:
    own_font(pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], *map(int, sys.argv[4:]))
elif len(sys.argv) > 1:
    for_game(pathlib.Path(sys.argv[1]))
else:
    main()
