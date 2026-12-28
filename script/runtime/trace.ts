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

/** The lines of the game's own files in the trace of an error, the innermost first. */
export function places(stack: string): string[] {
  const out: string[] = []
  for (const m of stack.matchAll(/([\w./-]+\.js):(\d+)(?::(\d+))?/g)) {
    const file = m[1]!
    if (file.startsWith("runtime/") || file.startsWith("bases/") || file === "ichor") continue
    const at = inSource(file, Number(m[2]), Number(m[3] ?? 1))
    if (!out.includes(at)) out.push(at)
  }
  return out
}

export interface Told {
  why: string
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
  const more = error instanceof Refusal || error instanceof Failed ? error.more : {}
  const at = inner?.at ?? ("at" in more && more.at ? more.at : lines[0])
  const kernel = error instanceof KernelStopped ? { ...(lines[0] ? { called_from: lines[0] } : {}), tick: error.tick, replay: error.replay } : null
  const call = kernel ?? (inner?.replay ? { ...(inner.called_from ? { called_from: inner.called_from } : {}), tick: inner.tick!, replay: inner.replay } : {})
  const from = kernel ? undefined : inner?.at ? lines[0] : lines[1]
  const valid = inner?.valid ?? more.valid
  const example = inner?.example ?? more.example
  return {
    why: inner ? `${e.message}: ${inner.why}` : e?.message ?? String(error),
    ...(at ? { at } : {}), ...(from && from !== at ? { from } : {}), ...(valid ? { valid: [...valid] } : {}), ...(example ? { example } : {}), ...call,
  }
}
