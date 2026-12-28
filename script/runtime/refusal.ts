/** A mistake in a game, told so that the next try can be right. */
export class Refusal extends Error {
  readonly why: string
  readonly more: { at?: string; valid?: readonly string[]; example?: string }
  constructor(why: string, more: { at?: string; valid?: readonly string[]; example?: string } = {}) {
    super(why)
    this.why = why
    this.more = more
  }
}

/** The names nearest to a wrong one first, a dozen at most. */
export function nearest(word: string, names: readonly string[]): string[] {
  const far = (a: string, b: string): number => {
    let row = Array.from({ length: b.length + 1 }, (_, i) => i)
    for (let i = 1; i <= a.length; i++) {
      const next = [i]
      for (let k = 1; k <= b.length; k++) next.push(Math.min(row[k]! + 1, next[k - 1]! + 1, row[k - 1]! + (a[i - 1] === b[k - 1] ? 0 : 1)))
      row = next
    }
    return row[b.length]! - (b.includes(a) || a.includes(b) ? 3 : 0)
  }
  return [...names].sort((a, b) => far(word, a) - far(word, b) || (a < b ? -1 : 1)).slice(0, 12)
}

export const unknown = (what: string, word: string, names: readonly string[], more: { at?: string; example?: string } = {}): Refusal =>
  new Refusal(`there is no ${what} "${word}"`, { ...more, valid: nearest(word, names) })
