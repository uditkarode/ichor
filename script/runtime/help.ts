/** Finds what ichor.d.ts says about a word. */
import { COMMANDS, commandHelp } from "./topics.js"

interface Entry { name: string; about: string; example: string | null; code: string; members: { name: string; about: string; code: string }[] }

const begins = (line: string, sign: string): boolean => line.trimStart().startsWith(sign)
const clean = (comment: string): string => {
  const all = comment.trim(), text = all.startsWith("/**") ? all.slice(3) : all
  return (text.endsWith("*/") ? text.slice(0, -2) : text).split("\n").map(l => (begins(l, "*") ? l.replace(/^\s*\* ?/, "") : l)).join("\n").trim()
}
const oneLine = (text: string): string => text.replace(/\s\s+|[^\S ]/g, " ").trim()
/** How many more brackets a line opens than it closes. */
const deep = (line: string): number => line.split("{").length + line.split("(").length - line.split("}").length - line.split(")").length

/** The text that was read last, since many questions are about the same one. */
let last: { text: string; all: readonly Entry[] } | null = null

/** All that the file declares, with the comment above each. */
export function entries(text: string): readonly Entry[] {
  if (last?.text !== text) last = { text, all: read(text) }
  return last.all
}
function read(text: string): Entry[] {
  const lines = text.split("\n")
  const out: Entry[] = []
  let comment = ""
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i]!
    if (begins(l, "/**")) {
      let end = i
      while (!lines[end]!.includes("*/")) end++
      comment = lines.slice(i, end + 1).join("\n")
      i = end
      continue
    }
    const m = l[2] === " " ? null : /^  (?:export )?(?:function|interface|type|const) (\w+)/.exec(l)
    if (!m) { if (l.trim()) comment = ""; continue }
    let end = i
    // Examples and ranges such as (0,1] in API comments do not open a declaration.
    for (let open = deep(l); open > 0 && end + 1 < lines.length;) {
      const line = lines[++end]!
      if (begins(line, "/**")) {
        while (!lines[end]!.includes("*/") && end + 1 < lines.length) end++
      } else open += deep(line)
    }
    // A list of words can be on several lines.
    while (begins(lines[end + 1] ?? "", "|")) end++
    const body = lines.slice(i, end + 1)
    const [about, example] = clean(comment).split("@example")
    const members: Entry["members"] = []
    let above = ""
    for (let k = 1; k < body.length - 1; k++) {
      const b = body[k]!
      if (begins(b, "/**")) { let e = k; while (!body[e]!.includes("*/")) e++; above = clean(body.slice(k, e + 1).join("\n")); k = e; continue }
      const f = b[4] === " " ? null : /^ {4}(?:readonly )?(\w+)\??\s*[(:<]/.exec(b)
      if (f) members.push({ name: f[1]!, about: oneLine(above), code: b.trim() })
      above = ""
    }
    out.push({ name: m[1]!, about: oneLine(about ?? ""), example: example?.trim() ?? null, code: body.map(b => (b.startsWith("  ") ? b.slice(2) : b)).join("\n"), members })
    comment = ""
    i = end
  }
  return out
}

/** Lines of code in one answer. */
const LONGEST = 70

/** Values of a type in one answer. */
const MOST_VALUES = 80
/** What a type of names stands for in this game, out of its out/names.d.ts: "bar.counter" and the others for SurfaceName. */
function valuesOf(code: string, names: string): object {
  const from = /keyof (\w+) & string/.exec(code)?.[1] ?? (code.includes("in AreaName") ? "Areas" : null)
  const list = from && new RegExp(`interface ${from} \\{(.*)\\}`).exec(names)?.[1]
  if (!from) return {}
  if (!list) return { values: names ? "this game has none" : "ichor try writes them down for a game, and this one was not tried yet" }
  const all = [...list.matchAll(/"([^"]+)": ([^;]*)/g)].flatMap(([, name, of]) => from === "Areas" && code.includes("${") ? [name!, ...[...of!.matchAll(/"([^"]+)"/g)].map(m => `${name}.${m[1]}`)] : [name!])
  return { values: all.slice(0, MOST_VALUES).join(" "), ...(all.length > MOST_VALUES ? { more_values: all.length - MOST_VALUES } : {}) }
}

/** `text` is ichor.d.ts, and `names` what the game has. */
export function help(word: string, text: string, names: string): object {
  const all = entries(text)
  const w = word.toLowerCase()
  if (!w) {
    return {
      ok: true,
      files: {
        "game.ts": "game({ title, first, state })", "shaders/": "Optional native shaders in .h, .slang or .metal files. See ichor help rendering", "kinds/NAME.ts": "kind({ ... }) for a thing with rules or a state, character({ ... }) for someone. What only stands there needs no file: a place puts any model by its name", "places/NAME.ts": "place({ areas, things, start, goal })",
        "ui/NAME.tsx": "screen({ show, view }). See ichor help Theme for artwork, Control for custom input and motion for animation", "cutscenes/NAME.ts": "cutscene({ place, shots, end })", "dialogues/NAME.ts": "dialogue({ with, steps, end })", "assets/NAME.ts": "model({ size, parts }) or material({ of, color, rough }). ichor make \"WORDS\" finds either", "tests/NAME.ts": "test({ place, play })", "shared/NAME.ts": "what several files import, as in import { x } from \"../shared/NAME.js\"",
      },
      commands: Object.fromEntries(Object.entries(COMMANDS).map(([n, c]) => [n, c.about])),
      begin: "After each change run ichor try. Look at the game with ichor serve and ichor do shot",
      lists: "ichor help scenes, models, materials, sounds, figures, clothes and animals list what is there, ichor help buildings tells about houses, windows and what of a street can be taken away, ichor help light about lamps and the dark, and ichor help shooting about spawning, aiming and what flies",
      more: "ichor help WORD tells about one of: " + all.filter(e => e.example).map(e => e.name).join(", ") + ", or any word that a rule can use",
    }
  }
  const told = (e: Entry): object => {
    const code = e.code.split("\n")
    const more = /\bextends (\w+)/.exec(code[0]!)?.[1], from = more && all.find(x => x.name === more)
    return { name: e.name, ...(e.about ? { about: e.about } : {}), ...(e.example ? { example: e.example } : {}), ...(from ? { also_has: `${from.members.map(m => m.name).join(", ")}: ichor help ${from.name}` } : {}), code: code.length > LONGEST ? [...code.slice(0, LONGEST), "..."].join("\n") : e.code, ...valuesOf(e.code, names) }
  }
  const exact = all.filter(e => e.name.toLowerCase() === w)
  // A function such as kind says little without what it takes.
  const near = all.filter(x => exact.some(e => x.name === `${e.name[0]!.toUpperCase()}${e.name.slice(1)}Def` || (e.name === "rendering" && ["RenderPass", "RenderPlan", "Capture", "RenderControls"].includes(x.name)) || (e.name === "copies" && ["Copy", "RenderData"].includes(x.name)) || (e.name === "put" && x.name === "Where") || (e.name === "cutscene" && ["FilmShot", "CameraPlace"].includes(x.name)) || (e.name === "dialogue" && ["Step", "Choice"].includes(x.name))))
  const members = all.flatMap(e => e.members.filter(m => m.name.toLowerCase() === w).map(m => ({ name: `${e.name}.${m.name}`, ...(m.about ? { about: m.about } : {}), code: m.code })))
  const command = commandHelp(word)
  if (command || exact.length || members.length) return { ok: true, ...command, ...(exact.length || members.length ? { found: [...exact, ...near].map(told).concat(members).slice(0, 8) } : {}) }
  const about = [
    ...all.filter(e => e.name.toLowerCase().includes(w) || e.about.toLowerCase().includes(w)).map(e => ({ name: e.name, ...(e.about ? { about: e.about } : {}) })),
    ...all.flatMap(e => e.members.filter(m => m.name.toLowerCase().includes(w) || m.about.toLowerCase().includes(w)).map(m => ({ name: `${e.name}.${m.name}`, code: m.code, ...(m.about ? { about: m.about } : {}) }))),
  ]
  if (about.length) return { ok: true, found: about.slice(0, 12), ...(about.length > 12 ? { more: about.length - 12 } : {}) }
  return { ok: false, error: `nothing here is about "${word}"`, valid: [...all.filter(e => e.example).map(e => e.name), ...Object.keys(COMMANDS), "scenes", "models", "materials", "sounds", "figures", "clothes", "animals", "light", "shooting", "kernels"], example: "ichor help kind" }
}
