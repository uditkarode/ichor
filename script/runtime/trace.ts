/** Finds the line of a game's TypeScript that an error came from. */
import { host } from "./host.js"
import { Failed } from "./bot.js"
import { KernelStopped } from "./kernels.js"
import { Refusal } from "./refusal.js"

const DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

/** The first number of each group in a line of a source map says how far the line's text is, the third the line in the source. */
function lineOf(mappings: string, line: number, column: number): number | null {
  let source = 0
  let found: number | null = null
  const lines = mappings.split(";")
  for (let l = 0; l < Math.min(line, lines.length); l++) {
    let at = 0
    for (const group of lines[l]!.split(",")) {
      if (!group) continue
      const n: number[] = []
      let value = 0
      let shift = 0
      for (const c of group) {
        const d = DIGITS.indexOf(c)
        value |= (d & 31) << shift
        if (d & 32) { shift += 5; continue }
        n.push(value & 1 ? -(value >> 1) : value >> 1)
        value = 0
        shift = 0
      }
      at += n[0] ?? 0
      source += n[2] ?? 0
      if (l === line - 1 && (found === null || at < column)) found = source + 1
    }
  }
  return found
}

/** A place in a file of the game that the compiler wrote, as one in the TypeScript. */
export function inSource(file: string, line: number, column: number): string {
  const text = host.file(`${file}.map`)
  if (!text) return `${file}:${line}`
  const map = JSON.parse(text) as { mappings: string; sources: string[] }
  const name = (map.sources[0] ?? file).replace(/^(\.\.\/)+/, "")
  return `${name}:${lineOf(map.mappings, line, column) ?? line}`
}

/** Where in the JavaScript of a place, or the like, the entry with these keys begins, or as many of them as are written there. */
function keyAt(js: string, call: string, keys: readonly string[]): number | null {
  // For each open bracket: what it is, and for an object the key that it is at, and whether it is what `call` was given.
  const open: { with: string; key: string | null; next: boolean; root: boolean }[] = []
  let best: number | null = null, most = 0, before = "", last = ""
  for (const m of js.matchAll(/\/\/.*|\/\*[\s\S]*?\*\/|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`|[\w$]+|[^\s\w$]/g)) {
    const t = m[0], top = open[open.length - 1]
    if (t.startsWith("//") || t.startsWith("/*")) continue
    if (t === "{" || t === "(" || t === "[") open.push({ with: t, key: null, next: t === "{", root: t === "{" && last === "(" && before === call })
    else if (t === "}" || t === ")" || t === "]") open.pop()
    else if (t === ",") { if (top) top.next = top.with === "{" }
    else if (top?.next) {
      top.next = false
      top.key = /^["']/.test(t) ? t.slice(1, -1) : t
      let i = open.length - 1
      while (i >= 0 && open[i]!.with === "{" && !open[i]!.root) i--
      const path = i >= 0 && open[i]!.root ? open.slice(i).map(o => o.key) : []
      if (path.length > most && path.length <= keys.length && path.every((k, n) => k === keys[n])) { best = m.index; most = path.length }
    }
    before = last
    last = t
  }
  return best
}

/** The line of the TypeScript where an entry of a place is written, such as "things.safe". */
export function entry(file: string, name: string): string {
  const js = host.file(file), found = js ? keyAt(js, "place", name.split(".")) : null
  if (!js || found === null) return `${file.replace(/js$/, "ts")}${name ? `, ${name}` : ""}`
  const lines = js.slice(0, found).split("\n")
  return inSource(file, lines.length, lines[lines.length - 1]!.length + 1)
}

/** The lines of the game's own files in the trace of an error, the innermost first. */
export function places(stack: string): string[] {
  const out: string[] = []
  for (const m of stack.matchAll(/([\w./-]+\.js):(\d+)(?::(\d+))?/g)) {
    const file = m[1]!
    if (file.startsWith("runtime/") || file.startsWith("standard/") || file.startsWith("bases/") || file === "ichor") continue
    const at = inSource(file, Number(m[2]), Number(m[3] ?? 1))
    if (!out.includes(at)) out.push(at)
  }
  return out
}

/** Where in the engine's own scripts an error came from that no line of the game has a part in. */
export const inEngine = (stack: string): string => [...stack.matchAll(/runtime\/([\w-]+)\.js:(\d+)/g)].slice(0, 4).map(m => `${m[1]}.js:${m[2]}`).join(" < ")

export interface Told {
  why: string
  /** For a mistake of the engine: the lines of its scripts. */
  engine?: string
  at?: string
  from?: string
  valid?: string[]
  example?: string
  /** For a kernel that stopped: the line of the rule, the tick, and a file that `ichor run replay=FILE` runs again. */
  called_from?: string
  tick?: number
  replay?: string
  /** The word for `ichor help` that says how to do better. */
  help?: string
}

/** An error in the form that all answers have. */
export function told(error: unknown): Told {
  const inner = error instanceof Failed && error.more.from ? told(error.more.from) : null
  const e = error as { message?: string; stack?: string }
  const lines = places(e?.stack ?? "")
  const known = error instanceof Refusal || error instanceof Failed, more = known ? error.more : {}
  const engine = known || lines[0] ? "" : inEngine(e?.stack ?? "")
  const at = inner?.at ?? ("at" in more && more.at ? more.at : lines[0])
  const kernel = error instanceof KernelStopped ? { ...(lines[0] ? { called_from: lines[0] } : {}), tick: error.tick, replay: error.replay } : null
  const call = kernel ?? (inner?.replay ? { ...(inner.called_from ? { called_from: inner.called_from } : {}), tick: inner.tick!, replay: inner.replay } : {})
  const from = kernel ? undefined : inner?.at ? lines[0] : lines[1]
  const valid = inner?.valid ?? more.valid
  const example = inner?.example ?? more.example
  return {
    why: inner ? `${e.message}: ${inner.why}` : engine ? `the engine itself failed: ${e.message}` : e?.message ?? String(error), ...(engine ? { engine } : {}),
    ...(at ? { at } : {}), ...(from && from !== at ? { from } : {}), ...(valid ? { valid: [...valid] } : {}), ...(example ? { example } : {}), ...call,
  }
}
