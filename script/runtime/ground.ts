/**
 * The ground of a place in the cells that the engine walks on, which are those of pkg/crowd/ground.blood: they begin at the
 * start, and one is closed when something is in it or in one of the eight around it. It tells what a thing would cut off.
 */
import type { Block } from "./host.js"

/** How wide a cell is, and how many there are on each side. Both are those of the place that is loaded. */
let CELL = 0.2
let SIDE = 600
/** Cells of a corner that is too small to be missed when something closes it. */
const SMALL = 25
/** Cells after which two parts of the ground count as connected some way around. */
const FAR = 20000

const beside = (c: number): readonly number[] => [c + 1, c - 1, c + SIDE, c - SIDE]
const around = (c: number): readonly number[] => [c + 1, c - 1, c + SIDE, c - SIDE, c + SIDE + 1, c + SIDE - 1, c - SIDE + 1, c - SIDE - 1]

/** What the engine told about the scene, for all attempts to fill a place. */
export class Scenery {
  readonly x: number
  readonly z: number
  /** For each cell 0 when it is not known, 1 when it is open, and 2 when it is closed. */
  private readonly cells: Uint8Array
  private readonly ask: (x: number, z: number) => number | null
  /** Which part of the ground a cell was found in, as of the last search. */
  readonly parts: Int32Array
  count = 0

  constructor(ask: (x: number, z: number) => number | null, cells: { side: number; wide: number; x: number; z: number }) {
    CELL = cells.wide
    SIDE = cells.side
    this.cells = new Uint8Array(SIDE * SIDE)
    this.parts = new Int32Array(SIDE * SIDE)
    this.x = cells.x
    this.z = cells.z
    this.ask = ask
  }
  isOpen(c: number): boolean {
    let s = this.cells[c]!
    if (!s) this.cells[c] = s = this.ask(this.x + (c % SIDE + 0.5) * CELL, this.z + (Math.floor(c / SIDE) + 0.5) * CELL) === null ? 2 : 1
    return s === 1
  }
}

export class Ground {
  private readonly scenery: Scenery
  private readonly closed = new Uint8Array(SIDE * SIDE)
  private readonly needed = new Map<number, string>()
  constructor(scenery: Scenery) { this.scenery = scenery }

  /** The cell that a point is in, or -1 far away from the start. */
  cell(x: number, z: number): number {
    const i = Math.floor((x - this.scenery.x) / CELL), k = Math.floor((z - this.scenery.z) / CELL)
    return i < 1 || k < 1 || i >= SIDE - 1 || k >= SIDE - 1 ? -1 : k * SIDE + i
  }
  private free(c: number): boolean { return !this.closed[c] && this.scenery.isOpen(c) }
  isOpen(x: number, z: number): boolean { const c = this.cell(x, z); return c >= 0 && this.free(c) }

  /** Keeps the ground around a point connected with the rest, under a name for refusals. */
  need(x: number, z: number, name: string): void {
    const c = this.cell(x, z)
    if (c >= 0) for (const d of [0, 1, -1, SIDE, -SIDE, SIDE + 1, SIDE - 1, 1 - SIDE, -1 - SIDE]) if (this.free(c + d)) { this.needed.set(c + d, name); return }
  }

  forget(name: string): void { for (const [c, n] of this.needed) if (n === name) this.needed.delete(c) }

  /** The cells that a box on the ground closes. */
  under(b: Block): number[] {
    const [hx, , hz] = b.half, x = b.at[0] - this.scenery.x, z = b.at[2] - this.scenery.z, cos = Math.cos(b.turn), sin = Math.sin(b.turn), c = Math.abs(cos), s = Math.abs(sin)
    // A cell is closed by what reaches into the square of nine cells around its middle.
    const near = CELL * 1.5, wx = hx * c + hz * s + near, wz = hx * s + hz * c + near, hu = hx + near * (c + s), hv = hz + near * (c + s), out: number[] = []
    const i0 = Math.max(Math.ceil((x - wx) / CELL - 0.5), 1), i1 = Math.min(Math.floor((x + wx) / CELL - 0.5), SIDE - 2), k1 = Math.min(Math.floor((z + wz) / CELL - 0.5), SIDE - 2)
    for (let k = Math.max(Math.ceil((z - wz) / CELL - 0.5), 1); k <= k1; k++) for (let i = i0; i <= i1; i++) {
      const dx = (i + 0.5) * CELL - x, dz = (k + 0.5) * CELL - z
      if (Math.abs(dx * cos + dz * sin) <= hu && Math.abs(dz * cos - dx * sin) <= hv) out.push(k * SIDE + i)
    }
    return out
  }
  close(cells: readonly number[]): void { for (const c of cells) this.closed[c] = 1 }

  /**
   * What would be cut off from the rest if some cells were closed: its name, or nothing when all stays connected. `pockets`
   * gets the cells of small corners that nobody needs and that would be closed with them. What is needed as `but` can be closed.
   */
  cuts(cells: readonly number[], pockets: number[], but?: string): string | null {
    const { parts } = this.scenery, fresh = cells.filter(c => this.free(c))
    const needs = (c: number): string | null => { const n = this.needed.get(c); return n === undefined || n === but ? null : n }
    for (const c of fresh) { const n = needs(c); if (n) return n }
    // Numbers above `shut` belong to this search. It stands for what closes, and the next one for cells that wait.
    const shut = this.scenery.count + 1, waits = shut + 1
    this.scenery.count += cells.length * 8 + 2
    for (const c of cells) parts[c] = shut
    for (const c of fresh) parts[c] = waits
    // What is on two sides of a wall was not connected here before, so only what belongs together is looked at.
    let first = waits + 1
    for (const c of fresh) {
      if (parts[c] !== waits) continue
      const own = [c]
      parts[c] = shut
      for (let n = 0; n < own.length; n++) for (const d of beside(own[n]!)) if (parts[d] === waits) { parts[d] = shut; own.push(d) }
      const [cut, next] = this.splits(own, shut, first, needs, pockets)
      if (cut) return cut
      first = next
    }
    return null
  }

  /** The same for closed cells that hang together. The parts that the ground falls into are numbered from `first` on. */
  private splits(cells: readonly number[], shut: number, first: number, needs: (c: number) => string | null, pockets: number[]): [cut: string | null, next: number] {
    const { parts } = this.scenery, grounds: { cells: number[]; next: number; into: number; needs: string | null }[] = [], rim = new Set<number>()
    // The cells around them, as parts that hang together without a detour.
    for (const c of cells) for (const d of around(c)) if (parts[d] !== shut && this.free(d)) rim.add(d)
    for (const c of rim) {
      const id = first + grounds.length, own = [c]
      rim.delete(c)
      parts[c] = id
      for (let n = 0; n < own.length; n++) for (const d of beside(own[n]!)) if (rim.delete(d)) { parts[d] = id; own.push(d) }
      grounds.push({ cells: own, next: 0, into: grounds.length, needs: null })
    }
    const next = first + grounds.length
    // Spreads out from all parts in turn until they have met or are found to be closed all around.
    const root = (i: number): number => { while (grounds[i]!.into !== i) i = grounds[i]!.into; return i }
    let left = grounds.length
    const done = new Set<number>()
    for (let steps = 0; left > 1 && steps < FAR;) {
      for (let i = 0; i < grounds.length && left > 1; i++) {
        const g = grounds[i]!, id = first + i
        for (let n = 0; n < 16 && g.next < g.cells.length; n++, steps++) {
          const c = g.cells[g.next++]!
          g.needs ??= needs(c)
          for (const d of beside(c)) {
            const p = parts[d]!
            if (p === id || p === shut) continue
            if (p >= first) {
              const a = root(i), b = root(p - first)
              if (a !== b) { grounds[Math.max(a, b)]!.into = Math.min(a, b); left-- }
            } else if (this.free(d)) { parts[d] = id; g.cells.push(d) }
          }
        }
      }
      for (let r = 0; r < grounds.length && left > 1; r++) {
        if (grounds[r]!.into !== r || done.has(r)) continue
        const all = grounds.filter((_, i) => root(i) === r)
        if (all.some(g => g.next < g.cells.length)) continue
        const name = all.find(g => g.needs)?.needs, size = all.reduce((n, g) => n + g.cells.length, 0)
        if (name || size > SMALL) return [name ?? "a part of the ground", next]
        for (const g of all) pockets.push(...g.cells)
        done.add(r)
        left--
      }
    }
    return [null, next]
  }
}
