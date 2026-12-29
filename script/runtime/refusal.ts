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

/** How many letters have to change to make one word of another, with less for a word that is in the other. */
function apart(a: string, b: string): number {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 1; i <= a.length; i++) {
    const next = [i]
    for (let k = 1; k <= b.length; k++) next.push(Math.min(row[k]! + 1, next[k - 1]! + 1, row[k - 1]! + (a[i - 1] === b[k - 1] ? 0 : 1)))
    row = next
  }
  return row[b.length]! - (b.includes(a) || a.includes(b) ? 3 : 0)
}

/** The names nearest to a wrong one first, a dozen at most. */
export function nearest(word: string, names: readonly string[]): string[] {
  const far = new Map(names.map(n => [n, apart(word, n)]))
  return [...names].sort((a, b) => far.get(a)! - far.get(b)! || (a < b ? -1 : 1)).slice(0, 12)
}

export const unknown = (what: string, word: string, names: readonly string[], more: { at?: string; example?: string } = {}): Refusal =>
  new Refusal(`there is no ${what} "${word}"`, { ...more, valid: nearest(word, names) })

/** Why something in a game can't have a name, or null when it can. */
export function badName(name: string): Refusal | null {
  if (!/^\w+$/.test(name)) return new Refusal(`"${name}" can't be a name: names have letters, digits and _`, { valid: [name.replace(/\W+/g, "_").replace(/^_+|_+$/g, "") || "a_name"] })
  if (name === "player" || name in Object.prototype) return new Refusal(`"${name}" can't be a name of your own: ${name === "player" ? "it is whoever plays" : "every object of the scripts has something with that name"}`, { valid: [`the_${name}`, `my_${name}`] })
  return null
}

/** The first number in what a rule gives that is none, with the way to it, such as "at[0]". Things and kernels are left out. */
export function noNumber(x: unknown, path = "", deep = 5): { value: number; path: string } | null {
  if (typeof x === "number") return Number.isFinite(x) ? null : { value: x, path }
  if (!x || typeof x !== "object" || !deep) return null
  if (Array.isArray(x)) {
    for (let i = 0; i < x.length; i++) { const odd = noNumber(x[i], `${path}[${i}]`, deep - 1); if (odd) return odd }
  } else if (Object.getPrototypeOf(x) === Object.prototype) {
    for (const [k, v] of Object.entries(x)) { const odd = noNumber(v, path ? `${path}.${k}` : k, deep - 1); if (odd) return odd }
  }
  return null
}
export const notNumber = (who: string, { value, path }: { value: number; path: string }, more: { at?: string } = {}): Refusal =>
  new Refusal(`${who} ${value}${path ? ` for ${path}` : ""} where a number has to be: something in the calculation before it is missing`, more)
