/**
 * Counts what rules cost: the steps of the scripts, which come from their calls, their loops and the objects that they make. So a
 * test gives the same number in each run and on each machine, however busy it is. Kernels have a count of their own.
 */
import { inSource } from "./trace.js"
import type { Told } from "./trace.js"

declare const steps: () => number

/** Steps in a millisecond on an Apple M4. Rules of twenty kinds took between half and twice the time that this tells. */
const STEPS_A_MS = 90_000
/** Milliseconds in each tick that a rule can have. A picture has 16 for all that goes on. */
const MOST = 2
/** A test that ends sooner counts as this long, so that one busy moment is no failure. */
const FEWEST_TICKS = 60

/** The line of the TypeScript where a function of a game begins. */
export function lineOf(f: Function): string {
  const at = f as unknown as { fileName: string; lineNumber: number; columnNumber: number }
  return inSource(at.fileName, at.lineNumber, at.columnNumber)
}

export class Costs {
  private readonly rules = new Map<string, { steps: number; f: Function }>()
  /** Steps of the rules that the one that runs called. */
  private inner = 0
  ticks = 0

  /** Runs a rule. What it calls counts for itself. */
  run<T>(rule: string, f: Function, go: () => T): T {
    const outer = this.inner
    const before = steps()
    this.inner = 0
    try { return go() } finally {
      const all = steps() - before
      const r = this.rules.get(rule) ?? { steps: 0, f }
      r.steps += all - this.inner
      this.rules.set(rule, r)
      this.inner = outer + all
    }
  }

  /** Counts from here on. */
  again(): void { this.rules.clear(); this.ticks = 0 }

  /** The rules that cost most, with the milliseconds that they take in a tick, on average. */
  most(count: number): Record<string, number> {
    const all = [...this.rules].map(([rule, { steps }]): [string, number] => [rule, Math.round(steps / Math.max(this.ticks, 1) / STEPS_A_MS * 1000) / 1000])
    return Object.fromEntries(all.filter(([, ms]) => ms > 0).sort((a, b) => b[1] - a[1]).slice(0, count))
  }

  /** Rules that take too long. What runs once at the beginning can take its time. */
  slow(): Told[] {
    const out: Told[] = []
    for (const [rule, { steps, f }] of this.rules) {
      const ms = steps / Math.max(this.ticks, FEWEST_TICKS) / STEPS_A_MS
      if (ms <= MOST || rule.endsWith(".start")) continue
      out.push({ why: `the rule ${rule} takes about ${ms.toFixed(1)} ms in each tick, and it can have ${MOST}`, at: lineOf(f), help: "kernels" })
    }
    return out
  }
}
