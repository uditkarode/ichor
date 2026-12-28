/** Rectangles on the ground that may be turned. Headings are in radians clockwise from north, which is -z. */
import type { Block, Q4, V3 } from "./host.js"

export const RADIANS = Math.PI / 180
export type Side = "north" | "east" | "south" | "west"
export const SIDES: readonly Side[] = ["north", "east", "south", "west"]
/** The heading of each side of an area that is not turned. */
export const HEADING: Readonly<Record<Side, number>> = { north: 0, east: Math.PI / 2, south: Math.PI, west: -Math.PI / 2 }
export const OPPOSITE: Readonly<Record<Side, Side>> = { north: "south", east: "west", south: "north", west: "east" }

/** Axes on the ground: u goes to their east and v to their south. */
export interface Axes { readonly x: number; readonly z: number; readonly turn: number; readonly cos: number; readonly sin: number }
export const axes = (x: number, z: number, turn: number): Axes => ({ x, z, turn, cos: Math.cos(turn), sin: Math.sin(turn) })
export const inward = (a: Axes, x: number, z: number): [u: number, v: number] =>
  [(x - a.x) * a.cos + (z - a.z) * a.sin, (z - a.z) * a.cos - (x - a.x) * a.sin]
export const outward = (a: Axes, u: number, v: number): [x: number, z: number] =>
  [a.x + u * a.cos - v * a.sin, a.z + u * a.sin + v * a.cos]

/** A rectangle by its middle, its half sizes to its east and south, and its turn. */
export interface Slab { x: number; z: number; hu: number; hv: number; turn: number }
/** A rectangle along some axes. */
export interface Rect { u0: number; u1: number; v0: number; v1: number }

export const slab = (a: Axes, r: Rect): Slab => {
  const [x, z] = outward(a, (r.u0 + r.u1) / 2, (r.v0 + r.v1) / 2)
  return { x, z, hu: (r.u1 - r.u0) / 2, hv: (r.v1 - r.v0) / 2, turn: a.turn }
}

/** The smallest rectangle along the axes that holds a slab. */
export const within = (a: Axes, s: Slab): Rect => {
  const [u, v] = inward(a, s.x, s.z), t = s.turn - a.turn
  const c = Math.abs(Math.cos(t)), n = Math.abs(Math.sin(t))
  const hu = s.hu * c + s.hv * n, hv = s.hu * n + s.hv * c
  return { u0: u - hu, u1: u + hu, v0: v - hv, v1: v + hv }
}

/** Whether two slabs share more than `slack` in every direction. */
export const meet = (a: Slab, b: Slab, slack = 0): boolean => {
  const crosses = (a: Slab, b: Slab): boolean => {
    const r = within(axes(a.x, a.z, a.turn), b)
    return r.u0 < a.hu - slack && r.u1 > slack - a.hu && r.v0 < a.hv - slack && r.v1 > slack - a.hv
  }
  return crosses(a, b) && crosses(b, a)
}

export const overlap = (a: Rect, b: Rect, slack = 0): boolean =>
  a.u0 < b.u1 - slack && a.u1 > b.u0 + slack && a.v0 < b.v1 - slack && a.v1 > b.v0 + slack

/** From -PI to PI. */
export const wrap = (a: number): number => a - 2 * Math.PI * Math.round(a / (2 * Math.PI))
/** The heading from one point to another. */
export const towards = (x0: number, z0: number, x1: number, z1: number): number => Math.atan2(x1 - x0, z0 - z1)
export const turned = (heading: number): Q4 => [0, -Math.sin(heading / 2), 0, Math.cos(heading / 2)]
/** The side of an area that a heading looks to. */
export const sideOf = (heading: number, turn: number): Side => SIDES[((Math.round(wrap(heading - turn) / (Math.PI / 2)) % 4) + 4) % 4]!

export const block = (a: Axes, r: Rect, y0: number, y1: number): Block => {
  const s = slab(a, r)
  return { at: [s.x, (y0 + y1) / 2, s.z] as V3, half: [s.hu, (y1 - y0) / 2, s.hv] as V3, turn: a.turn }
}

/** A length for people to read: 1.2 m. */
export const meters = (n: number): string => `${Math.round(n * 100) / 100 || 0} m`

/** A number from 0 to 1 that depends on nothing but the words. */
export const chance = (...words: (string | number)[]): number => {
  let h = 2166136261
  for (const c of words.join("/")) h = Math.imul(h ^ c.charCodeAt(0), 16777619)
  h = Math.imul(h ^ (h >>> 15), 2246822519)
  h = Math.imul(h ^ (h >>> 13), 3266489917)
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296
}

export type Span = [from: number, to: number]
/** What is left of a line without the blocked parts, in order. */
export const freeSpans = (from: number, to: number, blocked: readonly Span[]): Span[] => {
  if (to < from) return []
  const out: Span[] = []
  let at = from
  for (const [a, b] of [...blocked].sort((p, q) => p[0] - q[0])) {
    if (b <= at) continue
    if (a >= to) break
    if (a >= at) out.push([at, a])
    at = b
  }
  if (at <= to) out.push([at, to])
  return out
}
/** Points of spans, the nearest to a wish first: the nearest one of each span, and then steps away from it. */
export const nearestFirst = (spans: readonly Span[], wish: number, step: number): number[] => {
  const out: number[] = []
  for (const [a, b] of spans) {
    const first = Math.min(Math.max(wish, a), b)
    out.push(first)
    for (let k = 1; first - k * step >= a; k++) out.push(first - k * step)
    for (let k = 1; first + k * step <= b; k++) out.push(first + k * step)
  }
  return out.sort((p, q) => Math.abs(p - wish) - Math.abs(q - wish) || q - p)
}
