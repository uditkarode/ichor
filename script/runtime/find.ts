/** Finds the model or the material that a few words mean, for `ichor make`. */
import type { Made } from "./defs.js"
import { nameOf, readLibrary, turnedSize } from "./library.js"
import type { V3 } from "./host.js"

/** What `ichor make` asks. `list` is what Poly Haven has, as its API gives it, or an empty text. */
export interface Asked { words: string; want: "model" | "material" | ""; size: V3 | null; list: string }

/** What the files in the game's assets/ export, by their names, and why some of them can't be read. */
export interface OwnAssets { made: ReadonlyMap<string, Made>; unread: readonly string[] }
/** Those that `ask_with_assets` in pkg/game/game.blood ran. */
const ran = globalThis as unknown as { own_assets: Record<string, unknown>; unread_assets: string[] }
ran.own_assets = {}
ran.unread_assets = []
export const ownAssets = (): OwnAssets => ({ made: new Map(Object.entries(ran.own_assets).filter((x): x is [string, Made] => typeof x[1] === "object" && x[1] !== null && "of" in x[1])), unread: ran.unread_assets })

/** Something that may fit. Its names are lists of words, of which the last one says what it is. */
interface Candidate { id: string; names: string[][]; plain: Set<string>; tags: Set<string>; size: V3 | null; triangles?: number; loved?: number; source?: Source }
/** Where something from elsewhere comes from, and how a surface sounds. */
interface Source { title: string; by: string; like: string }

export interface Choice { id: string; size: V3 | null; triangles?: number; source?: Source }
export interface Answer {
  want: "model" | "material"
  /** A name for the file, made of the words. */
  name: string
  /** What fits best first, of the game and the library, and of Poly Haven. `sure` says that the first one is what the words name. */
  here: { sure: boolean; without: string[]; list: Choice[] }
  there: { sure: boolean; without: string[]; list: Choice[] }
  /** Boxes of the game that hold the place of something, which may be replaced, and why some of its models are not among these. */
  placeholders: string[]
  unread: readonly string[]
}

/** Words that mean one thing together. They become one word before anything is compared. */
const TOGETHER = Object.entries({
  "trash can": "bin", "garbage can": "bin", "litter bin": "bin", "waste basket": "bin", "wastepaper basket": "bin", "arm chair": "armchair", "easy chair": "armchair",
  "street lamp": "streetlamp", "street light": "streetlamp", "lamp post": "streetlamp", "flash light": "flashlight", "key card": "keycard", "key pad": "keypad", "note book": "notebook",
  "book shelf": "bookshelf", "book case": "bookshelf", "bookcase": "bookshelf", "filing cabinet": "filecabinet", "file cabinet": "filecabinet", "night stand": "nightstand", "bedside table": "nightstand",
  "cash register": "cashregister", "display case": "vitrine", "glass case": "vitrine", "show case": "vitrine", "showcase": "vitrine", "display cabinet": "vitrine", "glass cabinet": "vitrine", "pad lock": "padlock", "fuse box": "fusebox", "breaker box": "fusebox", "electrical panel": "fusebox", "wine glass": "wineglass", "glass of wine": "wineglass", "glass of red wine": "wineglass red", "fire place": "fireplace",
  "house plant": "plant", "first aid kit": "medkit", "med kit": "medkit", "vending machine": "vendingmachine", "washing machine": "washer", "traffic cone": "trafficcone", "gas can": "jerrycan",
  "jerry can": "jerrycan", "tool box": "toolbox", "mail box": "mailbox", "post box": "mailbox", "letter box": "mailbox", "sauce pan": "pan", "tea pot": "teapot", "fire hydrant": "hydrant", "gold bar": "ingot", "candle holder": "candleholder", "candle stick": "candleholder", "music box": "musicbox",
  "tree stump": "stump", "tv": "television", "paving stone": "paving", "floor board": "plank", "floor tile": "tile",
}).map(([two, one]) => ({ begins: ` ${two}`, all: new RegExp(` ${two}s? `, "g"), one: ` ${one} ` }))
/** Words for the same thing, or nearly. */
const SAME = [
  "bin trashcan dustbin garbage rubbish waste", "sofa couch settee", "rug carpet", "television telly", "safe strongbox vault", "lamp light", "lantern", "box crate case parcel package carton cardboard", "cupboard wardrobe closet",
  "bookshelf shelf shelving rack", "picture painting", "mug cup", "telephone phone", "fridge refrigerator", "stone rock boulder", "medkit", "computer pc", "monitor screen display", "sign signboard",
  "flashlight", "bag sack", "suitcase luggage", "cable wire", "faucet tap", "stove cooker oven", "pot planter", "machete", "gun pistol handgun revolver", "ladder", "barrel cask keg", "drum",
  "chest coffer", "candleholder candelabra candelabrum candlestick", "plank board", "dirt soil earth mud", "pavement sidewalk paving", "cobblestone cobble", "plaster stucco", "cloth fabric textile", "grass lawn", "path trail", "jewel gem", "ingot", "coin", "cash money banknote",
].map(l => l.split(" "))
const first = new Map(SAME.flatMap(g => g.map(w => [w, g[0]!] as const)))
/** Words that say nothing about what something looks like. */
const EMPTY = new Set("a an the some of with for in on at from to that which and or is my his her very single one small big large nice good old-looking kind type model texture material surface free".split(" "))
/** What comes behind one of these words only describes what stands before it. */
const DESCRIBES = new Set("of with for in on at from that which and to near under".split(" "))
/** What only says what something is made of, before the word for the thing. */
const MADE_OF = new Set("wood metal steel iron brass gold silver glass paper leather plastic stone rock brick concrete cloth rubber wall floor".split(" "))
/** What names say last about a thing that has several looks: `car_red` is a car. */
const LOOKS = new Set("red green blue white black dark low high used old new open closed half full".split(" "))
/** What is larger than the things in it, so that a crate of apples is no apple. A glass of beer can be a beer. */
const CONTAINERS = new Set("box bag basket bucket bookshelf cart wagon tray barrel chest rack cupboard bin suitcase truck table".split(" "))
/** What is laid on floors and walls, when it is the last word. */
const SURFACES = new Set("floor wall ground texture material surface tile tiles flooring roof roofing pavement paving cladding wallpaper bricks planks road asphalt gravel sand soil grass bark plaster concrete fabric".split(" "))

/** The word that all words for the same thing become. */
const root = (word: string): string => { const w = stem(word); return first.get(w) ?? w }
/** The word that all forms of a word become. */
function stem(word: string): string {
  let w = word
  if (/(shel|kni|lea|wol|loa)ves$/.test(w)) w = w.replace(/ves$/, w.startsWith("kni") ? "fe" : "f")
  else if (w.length > 4 && w.endsWith("ies")) w = `${w.slice(0, -3)}y`
  else if (/(ss|sh|ch|x)es$/.test(w)) w = w.slice(0, -2)
  else if (w.length > 3 && w.endsWith("s") && !/(ss|us|is)$/.test(w)) w = w.slice(0, -1)
  if (w === "wooden") return "wood"
  if (w === "golden") return "gold"
  // Mossy is what has moss, and muddy what has mud.
  if (/^(moss|rock|dirt|sand|rust|dust|grass|snow|mud+|leaf|brick|rubber|crack|rain)y$/.test(w)) w = w.slice(0, -1).replace(/dd$/, "d")
  return w
}

/** A text as the words that matter in it. */
interface Words {
  /** All of them in the form for comparing, and the one that says what it is. */
  all: string[]
  head: string
  /** The words themselves, where `all` has one word for a crate and a box. */
  plain: string[]
  /** What it holds or shows, where the text goes on with that: beer, for a glass of beer. */
  holds: string | null
  /** As they are written, up to the one that says what it is, and the last one of the text whether it matters or not. */
  raw: string[]
  last: string
}

export function inWords(text: string): Words {
  let t = ` ${text.replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().replace(/[^a-z]+/g, " ")} `
  for (const { begins, all, one } of TOGETHER) if (t.includes(begins)) t = t.replaceAll(all, one)
  const words = t.trim().split(" ").filter(Boolean)
  const stop = words.findIndex((w, i) => i > 0 && DESCRIBES.has(w) && words.slice(0, i).some(x => !EMPTY.has(x)))
  const front = (stop < 0 ? words : words.slice(0, stop)).filter(w => !EMPTY.has(w))
  const raw = words.filter(w => !EMPTY.has(w))
  return { all: [...new Set(raw.map(root))], plain: raw.map(stem), head: root(front.findLast(w => !LOOKS.has(w)) ?? front.at(-1) ?? raw.at(-1) ?? ""), holds: stop > 0 && words[stop] === "of" ? root(raw.at(-1)!) : null, raw: front, last: (stop < 0 ? words : words.slice(0, stop)).at(-1) ?? "" }
}

interface Rated { c: Candidate; score: number; sure: boolean; without: string[] }

/** How well something fits, or nothing where it is something else. */
function rate(c: Candidate, want: Words, size: V3 | null, surface: boolean): Rated | null {
  const named = new Set(c.names.flat())
  const is = c.names.map(n => n.findLast(w => !LOOKS.has(w)) ?? n[0]!)
  // Planter box flowers are a planter box too: all of its name is there.
  const whole = c.names.some(n => n.filter(w => !LOOKS.has(w)).length > 1 && n.every(w => want.all.includes(w)))
  const ends = whole || is.includes(want.head) || (want.holds !== null && is[0] === want.holds && !CONTAINERS.has(want.head))
  const without = want.all.filter(w => !named.has(w) && !c.tags.has(w))
  let score = 0
  if (surface) {
    // Any word may be what matters about a surface.
    for (const w of want.all) score += named.has(w) ? 1 : c.tags.has(w) ? 0.8 : 0
    if (score === 0) return null
  } else {
    // Bread is worth telling about to someone who looks for a bread loaf.
    score = ends ? 3 : named.has(want.head) ? 1.2 : c.tags.has(want.head) ? 1 : is.some(w => want.all.includes(w) && !MADE_OF.has(w)) ? 0.6 : 0
    if (score === 0) return null
    for (const w of want.all) if (w !== want.head) score += named.has(w) ? 1 : c.tags.has(w) ? 0.7 : 0
    if (c.names.some(n => n.length === want.all.length && n.every(w => want.all.includes(w)))) score += 0.25
    if (want.plain.some(w => c.plain.has(w))) score += 0.3
  }
  score -= 0.12 * Math.max(0, c.names[0]!.filter(w => !want.all.includes(w)).length) - (c.loved ?? 0)
  if (size && c.size) {
    // The same thing may lie on its side or face another way in a list, so the sides are compared by their length.
    const [a, b] = [size, c.size].map(s => [...s].sort((x, y) => x - y))
    score -= 0.4 * Math.min(4, a!.reduce((sum, x, i) => sum + Math.abs(Math.log(x / Math.max(b![i]!, 0.001))), 0))
  }
  if ((c.triangles ?? 0) > 100000) score -= 0.4
  return { c, score, sure: surface ? without.length * 2 < want.all.length : ends, without }
}

function ranked(all: Candidate[], want: Words, size: V3 | null, surface: boolean): Answer["here"] {
  const rated = all.map(c => rate(c, want, size, surface)).filter(r => r !== null).sort((a, b) => Number(b.sure) - Number(a.sure) || b.score - a.score || (a.c.id < b.c.id ? -1 : 1))
  return { sure: rated[0]?.sure ?? false, without: rated[0]?.without ?? want.all, list: rated.slice(0, 6).map(r => ({ id: r.c.id, size: r.c.size, ...(r.c.triangles ? { triangles: r.c.triangles } : {}), ...(r.c.source ? { source: r.c.source } : {}) })) }
}

const named = (name: string, others = ""): Pick<Candidate, "names" | "plain"> => {
  const all = [name, ...others.split(",")].map(inWords).filter(n => n.all.length)
  return { names: all.map(n => n.all), plain: new Set(all.flatMap(n => n.plain)) }
}

/** What the names of the engine's materials stand for. */
const SURFACES_HERE: Record<string, string> = {
  oak: "oak wood, light wood, wood floor", walnut: "walnut wood, dark wood, dark wood floor", pine: "pine wood, bright wood", steel: "brushed steel, brushed metal", brass: "brass metal, gold metal", iron: "cast iron, black metal",
  paper: "white paper", leather: "brown leather", plaster: "old plaster, plaster wall, stained wall", brick: "brick wall, red brick", concrete: "concrete wall, concrete floor, gray concrete", tiles: "white tiles, tile floor, bathroom tiles, kitchen tiles",
  glass: "clear glass", rubber: "black rubber", cloth: "gray cloth", plastic: "smooth plastic", paint: "painted wall, white paint, clean wall",
}

/** What Poly Haven tells about one thing. Its lengths are in millimeters, and its models have their height last. */
interface Entry { name: string; authors?: Record<string, string>; tags?: string[]; categories?: string[]; category?: string; dimensions?: number[]; polycount?: number; download_count?: number }
/** What a surface of these categories sounds like. The first one that is found counts. */
const SOUNDS_LIKE = [["raw wood", "wood"], ["wood", "wood"], ["bark", "wood"], ["metal", "metal"], ["fabric", "fabric"], ["leather", "fabric"], ["carpet", "fabric"], ["grass", "grass"], ["tiles", "ceramic"], ["brick", "brick"], ["plaster", "plaster"]] as const
function listed(text: string, surface: boolean): Candidate[] {
  const all = JSON.parse(text) as Record<string, Entry>
  // Most tags belong to many things.
  const known = new Map<string, string[]>()
  const wordsOf = (tag: string): string[] => {
    const had = known.get(tag)
    if (had) return had
    const made = inWords(tag).all
    known.set(tag, made)
    return made
  }
  return Object.entries(all).filter(([id]) => /^\w+$/.test(id)).map(([id, e]) => {
    const d = (e.dimensions ?? []).map(x => Math.round(x) / 1000)
    const size: V3 | null = d.length >= (surface ? 2 : 3) ? (surface ? [d[0]!, 0, d[1]!] : [d[0]!, d[2]!, d[1]!]) : null
    const tags = [...(e.tags ?? []), ...(e.categories ?? []).filter(c => !c.startsWith("collection")), ...(e.category ?? "").split("/").slice(1)]
    return {
      id: `polyhaven:${id}`, ...named(e.name), tags: new Set(tags.flatMap(wordsOf)), size, ...(e.polycount ? { triangles: e.polycount } : {}), loved: Math.log10(1 + (e.download_count ?? 0)) * 0.04,
      source: { title: e.name, by: Object.keys(e.authors ?? {}).join(" and "), like: SOUNDS_LIKE.find(([c]) => e.categories?.includes(c))?.[1] ?? "stone" },
    }
  })
}

/** The models or materials of the game, without the boxes that hold the place of something. */
function ownOf(want: "model" | "material", { made }: OwnAssets): Candidate[] {
  const files = new Map(readLibrary().files.map(f => [f.file, f.size]))
  return [...made].flatMap(([id, m]) => {
    if (m.of !== want || (m.of === "model" && m.def.placeholder)) return []
    const its = m.of === "model" && m.def.file !== undefined ? files.get(m.def.file) : undefined
    const size = m.of !== "model" ? null : m.def.size ?? (its ? turnedSize(its, m.def.turn ?? 0) : null)
    return [{ id, ...named(id, m.def.words), tags: new Set<string>(), size }]
  })
}

export function find(asked: Asked, own: OwnAssets): Answer {
  const words = inWords(asked.words)
  const want = asked.want || (SURFACES.has(words.last) ? "material" : "model")
  const surface = want === "material"
  const library = readLibrary()
  const here = ownOf(want, own)
  const theirs = new Set(here.map(c => c.id))
  if (surface) for (const [id, others] of Object.entries(SURFACES_HERE)) here.push({ id, ...named(id, others), tags: new Set(), size: null })
  else for (const [id, size] of Object.entries(library.models)) if (!theirs.has(id)) here.push({ id, ...named(id, library.parts.get(id)?.words), tags: new Set(), size })
  // The name of something that is there means that thing.
  const exact = here.find(c => c.id === asked.words.trim().replace(/ /g, "_"))
  const name = words.raw.slice(-3).join("_") || "thing"
  return {
    placeholders: [...own.made].filter(([, m]) => m.of === "model" && m.def.placeholder).map(([n]) => n), unread: own.unread,
    want, name: /^\d/.test(name) ? `a_${name}` : name,
    here: exact ? { sure: true, without: [], list: [{ id: exact.id, size: exact.size }] } : ranked(here, words, asked.size, surface),
    there: asked.list ? ranked(listed(asked.list, surface), words, asked.size, surface) : { sure: false, without: words.all, list: [] },
  }
}

/** Names with their sizes, for `ichor help models` and `ichor help materials`, all of them or those that fit the words behind. */
export function listOf(word: string, own: OwnAssets): object | null {
  const m = /^(models?|materials?)\b\s*(.*)$/.exec(word.trim().toLowerCase())
  // A single one is asked about for what it is: `ichor help model`.
  if (!m || (!m[2] && !m[1]!.endsWith("s"))) return null
  const [want, words] = [m[1]!.startsWith("model") ? "model" as const : "material" as const, m[2]!]
  const library = readLibrary()
  const mine = ownOf(want, own), unread = own.unread.length ? { unread: own.unread } : {}
  const sized = (id: string, s: V3 | null | undefined): string => (s ? `${id} ${s.map(x => Number(x.toPrecision(2))).join("x")}` : id)
  if (words) {
    const { list } = find({ words, want, size: null, list: "" }, own).here
    return { ok: true, fits: list.map(c => sized(c.id, c.size)), ...(list.length ? {} : { why: `nothing here is called "${words}"` }), more: `ichor make "${words}" looks for more`, ...unread }
  }
  if (want === "material") return { ok: true, of_the_game: mine.map(o => o.id).sort().join(", "), of_the_engine: Object.keys(SURFACES_HERE).join(", "), more: 'ichor make "mossy stone floor" finds another one', ...unread }
  const lines = (names: string[], size: (n: string) => V3 | null | undefined): string => names.sort().map(n => sized(n, size(n))).join(", ")
  const mySizes = new Map(mine.map(o => [o.id, o.size]))
  for (const f of library.files) if (!f.why && !mySizes.has(nameOf(f.file))) mySizes.set(nameOf(f.file), f.size)
  return {
    ok: true, sizes: "width x height x depth in meters", of_the_game: lines([...mySizes.keys()], n => mySizes.get(n)),
    library: lines(Object.keys(library.models), n => library.models[n]),
    more: 'ichor help models WORD shows those that fit a word, and ichor make "WORDS" finds others and shows pictures', ...unread,
  }
}
