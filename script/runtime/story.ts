/**
 * What happened in a game, one line each, for whoever can't watch it: who saw or heard whom, what rules changed, and where the
 * player went.
 */
import type { V3 } from "./host.js"

/** How many lines are kept, and within how many seconds the same thing counts once. */
const MOST = 400
const SAME = 1

export class Story {
  private readonly lines: { at: number; what: string; text: string }[] = []

  /** Adds a line. A later one about the same `what` takes the place of the one before when little time has passed. */
  add(at: number, what: string, text = what): void {
    for (let i = this.lines.length - 1; i >= 0 && this.lines[i]!.at > at - SAME; i--) {
      if (this.lines[i]!.what !== what) continue
      this.lines[i]!.text = text
      return
    }
    if (this.lines.length >= MOST) this.lines.splice(0, MOST / 4)
    this.lines.push({ at, what, text })
  }

  /** Whether there is a line about `what` from after some second. */
  has(what: string, after: number): boolean { return this.lines.some(l => l.at > after && l.what === what) }

  /** The last lines, those after some second of the game. */
  told(most: number, after = -1): string[] { return this.lines.filter(l => l.at > after).slice(-most).map(l => `${l.at.toFixed(1)} ${l.text}`) }
  clear(): void { this.lines.length = 0 }
}

/** A place in few letters. */
export const short = (at: V3): string => `[${[at[0], at[2]].map(x => Math.round(x * 10) / 10).join(", ")}]`
