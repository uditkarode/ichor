/**
 * What happened in a game, one line each, for whoever can't watch it: who saw or heard whom, what rules changed, and where the
 * player went.
 */
import type { V3 } from "./host.js"

/** How many lines are kept, and within how many seconds the same thing counts once. */
const MOST = 400
const SAME = 1
/** Changes of a number after which only the last one is told. */
const OFTEN = 4

type Line = { at: number; what: string; text: string }
export class Story {
  private readonly lines: Line[] = []
  private readonly latest = new Map<string, Line>()

  /** Adds a line. A later one about the same `what` takes the place of the one before when little time has passed. */
  add(at: number, what: string, text = what): void {
    const last = this.latest.get(what)
    if (last && last.at > at - SAME) {
      last.text = text
      return
    }
    if (this.lines.length >= MOST) {
      for (const line of this.lines.splice(0, MOST / 4)) {
        if (this.latest.get(line.what) === line) this.latest.delete(line.what)
      }
    }
    const line = { at, what, text }
    this.lines.push(line)
    this.latest.set(what, line)
  }

  /** Whether there is a line about `what` from after some second. */
  has(what: string, after: number): boolean { return (this.latest.get(what)?.at ?? -Infinity) > after }

  /** The last lines, those after some second of the game. A number that changes all the time is told once, as it was at last. */
  told(most: number, after = -1): string[] {
    const lines = this.lines.filter(l => l.at > after), numbers = new Map<string, number>()
    for (const l of lines) if (/ = -?[\d.]+$/.test(l.text)) numbers.set(l.what, (numbers.get(l.what) ?? 0) + 1)
    const seen = new Set<string>()
    const kept = lines.reverse().filter(l => { const often = (numbers.get(l.what) ?? 0) > OFTEN, told = often && seen.has(l.what); seen.add(l.what); return !told })
    return kept.slice(0, most).reverse().map(l => `${l.at.toFixed(1)} ${l.text}`)
  }
  clear(): void { this.lines.length = 0; this.latest.clear() }
}

/** A place in few letters. */
export const short = (at: V3): string => `[${[at[0], at[2]].map(x => Math.round(x * 10) / 10).join(", ")}]`
