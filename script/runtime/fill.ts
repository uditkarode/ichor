/**
 * Puts the things of a place where their relations say. What refers to another thing comes after it, and the rest in an
 * order that depends on their names, sizes and relations, so that the order in the file does not matter. Each thing looks
 * through its places in a fixed order and takes the first that fits: it stands on something, cuts into nothing, leaves
 * doorways and the start free, keeps all free ground connected, and has room for a person before it if it can be used.
 */
import { ANYBODY } from "./figures.js"
import type { Block, host, Q4, V3 } from "./host.js"
import { STANDS } from "./facts.js"
import type { Stands } from "./facts.js"
import { axes, chance, freeSpans, HEADING, inward, meet, meters, nearestFirst, outward, overlap, RADIANS, SIDES, sideOf, slab, towards, turned, within, wrap } from "./flat.js"
import type { Axes, Rect, Side, Slab, Span } from "./flat.js"
import { areaOf, floorAt, isIn, outer, pointIn } from "./areas.js"
import { Ground, Scenery } from "./ground.js"
import type { AreaAt, DoorAt, Facing, Layout, PlaceFacts, PutFacts, WhereFacts } from "./areas.js"
import { Refusal, unknown } from "./refusal.js"
import { inBlock } from "./scenery.js"
import type { Solid } from "./solids.js"

/** What has to be known about a kind to put things of it somewhere. */
export interface KindFacts {
  readonly person: boolean
  /** The model whose size the engine knows. */
  readonly model: string
  /** Width, height and depth, for a kind whose size is known already: a box, or a person. */
  readonly size?: V3
  /** How high the eyes of a person are who stands. */
  readonly eyes?: number
  /** Where the middle of its bottom is from the origin of its file, for one that a place puts by that. */
  readonly from?: V3
  /** Tells the solid parts of its model, when the game made that out of some. To work them out takes a while. */
  readonly parts?: () => readonly Solid[]
  /** Meters above its bottom where things on it stand. Its top by default. */
  readonly top?: number
  readonly body: "still" | "loose" | "thin"
  /** Whether it is a cloth, which hangs over the edges of what it lies on. */
  readonly drapes?: boolean
  /** Whether someone has to get at it: it has a rule for `use`, or can be carried. */
  readonly use: boolean
  /** The edge that it turns about, as seen from its front, for doors and lids. They need room to swing open. */
  readonly hinge?: "left" | "right"
  /** Kilograms. */
  readonly weight?: number | undefined
  readonly stands?: Stands | undefined
  /** Whether someone can be in it, or walk through it. */
  readonly inside?: "room" | "way" | undefined
  /** Whether it meets others like it at corners and in a row. */
  readonly joins?: boolean | undefined
}
export type KindsFacts = Readonly<Record<string, KindFacts>>
/** The questions that are asked here. */
export type Asked = Pick<typeof host, "size" | "floor" | "open" | "way" | "overlaps" | "cells">

export interface Placed {
  readonly name: string
  readonly kind: string
  readonly person: boolean
  readonly body: "still" | "loose" | "thin"
  /** The origin of its model, or the feet of a person. */
  readonly at: V3
  readonly heading: number
  readonly turn: Q4
  /** What it takes up. */
  readonly block: Block
  readonly area: string | null
  /** The thing or surface that it stands on. */
  readonly on: string | null
  /** Whether the place says where its front looks, for what stands on something. It is used from there. */
  readonly faces?: boolean
  /** The height at which things on it stand. */
  readonly top: number
  /** Whether it has a wall at its back. */
  readonly walled: boolean
  /** Where someone stands to use it, on the ground before it, or nothing when nobody has to. */
  readonly front: V3 | null
  /** The ground that it swings over, for what has a hinge and is in no doorway. */
  readonly swing: Slab | null
}
export interface Filled {
  readonly things: Readonly<Record<string, Placed>>
  /** Where the player begins, with the heading in radians. */
  readonly start: { readonly at: V3; readonly heading: number }
  /** Spots of the level, moved to open ground beside what stands on them. */
  readonly spots: Readonly<Record<string, V3>>
  /** `at` of each is where in the place: "things.safe". */
  readonly refused: readonly Refusal[]
}

/** Meters of free ground that using something needs before it, and what a person takes up. */
export const FRONT = 0.8
const PERSON: V3 = [0.5, ANYBODY.height, 0.5]
const BODY = 0.3
/** How much two things may share and still not cut into each other. */
const TOUCH = 0.005
/** How far above something a cloth begins that is laid on it. */
const LAID = 0.03
/** Heights that a foot steps over. */
const STEP = 0.03
/** What hangs and sticks out less than this leaves the ground below it to those who walk there. */
const FLAT = 0.3
/** Kilograms of loose things that those who walk push aside. */
const PUSHED = 10

/** A solid part of something, turned as that is. */
interface Part { readonly at: Slab; readonly y0: number; readonly y1: number }
/** What a model leaves free inside of the box around it. */
interface Hollow {
  /** Its solid parts, or nothing when it is about as solid as its box. They are worked out when something first comes near enough. */
  readonly parts: () => readonly Solid[] | null
  /** Someone can be inside, as in a house or a tent, so that things find a place there by themselves. */
  readonly room: boolean
  /** Someone can walk through it, as through a wall with a doorway. */
  readonly gap: boolean
}
/** A model that nobody can be in counts as solid where its parts fill more of its box than this, or where there are more parts than `MANY`. */
const FULL = 0.6
const MANY = 80
/** How high a floor or a sill can be that someone steps over. */
const SILL = 0.12
/** Up to this much two walls can share where they meet at a corner. */
const CORNER = 0.45

/** Something that a new thing has to stay clear of, along the axes of an area. */
interface Taken extends Rect {
  /** Its solid parts, when it leaves room inside of it. */
  hollow?: { readonly parts: () => readonly Part[] | null; readonly room: boolean }
 y0: number; y1: number; name: string; of: string; what: "thing" | "front" | "door" | "start" | "patrol" | "window"; hard: boolean }

interface Item {
  name: string
  kind: string
  facts: KindFacts
  where: PutFacts["where"]
  size: V3
  middle: V3
  hollow: Hollow | null
  /** Whether it does not show at first, so that it is in the way of nothing. */
  hidden: boolean
  /** Whether it belongs to the ways on the ground: it stands there, and nobody walks through or pushes it aside. */
  blocks: boolean
}
/** How a place is tried. */
interface Try {
  /** Whether to stay away from what is only better left free, and further from other things. */
  loose: boolean
  /** The thing that this one belongs to, which may stand in its front and has its own there. */
  beside: string | null
  /** The height that it stands or hangs at, and what it is on. Without it, the ground. */
  y: number | null
  on: string | null
  walled: Side | null
  /** Whether a doorway may be stood in. */
  doors: boolean
  /** Whether a character may stand where there is just room for a body, such as behind a narrow counter, and no way leads. */
  narrow: boolean
  /** Whether what is kept free for doors and for those who use things does not count. */
  passes: boolean
  /** Whether the game told the point itself, which can be between the parts of another model, such as in a shelf. */
  exact: boolean
  /** Whether the place names the point for the origin of its file, and not for the middle of its bottom. */
  origin: boolean
}
const TRY: Try = { loose: true, beside: null, y: null, on: null, walled: null, doors: false, narrow: false, passes: false, exact: false, origin: false }

/** The same answer each time, worked out when it is first asked for. */
const once = <T>(make: () => T): (() => T) => { let made: { readonly it: T } | null = null; return () => (made ??= { it: make() }).it }
const isAlong = (s: Side): boolean => s === "north" || s === "south"
const signOf = (s: Side): number => s === "south" || s === "east" ? 1 : -1
const isSide = (s: string | undefined): s is Side => (SIDES as readonly string[]).includes(s ?? "")
const doorName = (d: DoorAt, area: string): string => d.spots.includes(`${area}.door`) ? "the door" : `the door to ${d.of === area ? d.to : d.of}`

/** One area with all that is in it. */
interface Board { readonly area: AreaAt; readonly taken: Taken[] }

class Filler {
  readonly level: Layout
  readonly host: Asked
  readonly kinds: KindsFacts
  readonly placed: Record<string, Placed> = {}
  /** Why the last try did not work, for people. */
  why = ""
  /** What the kind of the last thing does not say, and has to for that place. */
  lacks: Refusal | null = null
  /** How often each reason came up, when someone wants to know. */
  tally: Map<string, number> | null = null
  private readonly boards: Record<string, Board> = {}
  private readonly sizes: Sizes
  private readonly hidden: ReadonlySet<string>
  private readonly zones: { slab: Slab; name: string; of: string; what: Taken["what"]; hard: boolean; y0: number; y1: number }[] = []

  readonly ground: Ground
  /** While a place runs the engine tells what is in the way, and this is how it counts the things. */
  private readonly running: ((name: string) => number) | null

  constructor(level: Layout, kinds: KindsFacts, host: Asked, scenery: Scenery, sizes: Sizes, patrols: readonly (readonly [spot: string, who: string])[], running: ((name: string) => number) | null = null, hidden: ReadonlySet<string> = new Set()) {
    this.level = level
    this.ground = new Ground(scenery)
    this.running = running
    this.kinds = kinds
    this.host = host
    this.sizes = sizes
    this.hidden = hidden
    if (running) return
    const s = level.start.at
    this.ground.need(s[0], s[2], "the start")
    this.zones.push({ slab: { x: s[0], z: s[2], hu: 0.35, hv: 0.35, turn: 0 }, name: "the start", of: "", what: "start", hard: true, y0: s[1], y1: s[1] + 1.8 })
    for (const [spot, who] of patrols) {
      const p = level.spots[spot], name = `${spot}, where ${who} goes`
      if (!p) continue
      this.zones.push({ slab: { x: p[0], z: p[2], hu: 0.35, hv: 0.35, turn: 0 }, name, of: who, what: "patrol", hard: false, y0: p[1], y1: p[1] + 1.8 })
      this.ground.need(p[0], p[2], name)
    }
    for (const d of level.doors) for (const s of [-1, 1]) this.ground.need(...outward(axes(d.at[0], d.at[2], d.heading), 0, s * (d.deep / 2 + 0.45)), doorName(d, s > 0 ? d.of : d.to))
  }

  board(name: string): Board {
    const had = this.boards[name]
    if (had) return had
    const it = this.level.areas[name]!, a = this.running === null ? it : { ...it, empty: false }, b: Board = { area: a, taken: [] }, mine = { u0: -a.hu, u1: a.hu, v0: -a.hv, v1: a.hv }
    this.boards[name] = b
    const add = (r: Rect, t: Omit<Taken, keyof Rect>): void => { if (overlap(r, mine)) b.taken.push({ ...r, ...t }) }
    for (const d of this.level.doors) {
      const x = axes(d.at[0], d.at[2], d.heading), w = d.wide / 2 + 0.05
      for (const s of [-1, 1]) {
        const near = d.deep / 2, far = near + 0.9
        add(within(a.axes, slab(x, { u0: -w, u1: w, v0: s < 0 ? -far : near, v1: s < 0 ? -near : far })), { y0: d.at[1], y1: d.at[1] + d.high, name: doorName(d, name), of: "", what: "door", hard: true })
      }
    }
    for (const n in this.level.areas) {
      const r = this.level.areas[n]!
      if (r.kind !== "room" || r === it || a.kind === "zone" && Math.abs(inward(r.axes, a.axes.x, a.axes.z)[0]) < r.hu && Math.abs(inward(r.axes, a.axes.x, a.axes.z)[1]) < r.hv) continue
      const o = within(a.axes, outer(r))
      add(o, { y0: r.floor, y1: r.floor + (r.height ?? 0), name: n, of: "", what: "thing", hard: true })
    }
    for (const w of this.level.windows) if (w.area === name) {
      const s = signOf(w.side), half = isAlong(w.side) ? a.hv : a.hu, [p, q] = s > 0 ? [half - 0.3, half] : [-half, 0.3 - half]
      add(isAlong(w.side) ? { u0: w.at - w.wide / 2, u1: w.at + w.wide / 2, v0: p, v1: q } : { u0: p, u1: q, v0: w.at - w.wide / 2, v1: w.at + w.wide / 2 }, { y0: a.floor + w.low, y1: a.floor + w.low + w.high, name: "the window", of: "", what: "window", hard: false })
    }
    for (const z of this.zones) add(within(a.axes, z.slab), z)
    for (const n in this.placed) this.mark(b, this.placed[n]!)
    return b
  }

  /** The size of a model, asked once. */
  size(f: KindFacts): { size: V3; middle: V3 } | null {
    if (f.size) return { size: f.size, middle: [0, f.size[1] / 2, 0] }
    if (f.person) return { size: PERSON, middle: [0, PERSON[1] / 2, 0] }
    return this.sizes.whole[f.model] ??= this.host.size(f.model)
  }
  /** What a model leaves free, or nothing for one that is small or has no parts. */
  hollow(f: KindFacts): Hollow | null {
    if (!f.parts) return null
    const had = this.sizes.hollow[f.model]
    if (had !== undefined) return had
    const s = this.size(f)?.size, told = f.parts, { inside } = f
    return this.sizes.hollow[f.model] = !s || !inside && Math.max(...s) <= 0.35 ? null : {
      parts: once(() => {
        const all = told()
        return all.length < 1 || !inside && (all.length > MANY || all.reduce((sum, p) => sum + p.size[0] * p.size[1] * p.size[2], 0) > FULL * s[0] * s[1] * s[2]) ? null : all
      }),
      room: inside === "room", gap: inside !== undefined,
    }
  }
  /** What to say when a point or a way is closed by something that has room between its parts, and does not say that someone can be there. */
  private closedBy(kind: KindFacts, name: string): string { return !kind.inside && this.hollow(kind)?.parts() ? `. If people can be in ${name} or walk through it, its model says so: with \`inside: "room"\` or \`inside: "way"\`` : "" }
  /** The same for a point of the ground: empty when nothing that is hollow stands there. */
  closedAt(x: number, z: number): string {
    for (const n in this.placed) {
      const { block: b, kind } = this.placed[n]!, [u, v] = inward(axes(b.at[0], b.at[2], b.turn), x, z), facts = this.kinds[kind]
      if (facts && Math.abs(u) < b.half[0] && Math.abs(v) < b.half[2]) { const why = this.closedBy(facts, n); if (why) return why }
    }
    return ""
  }
  /** The solid parts of a model whose origin is at a point. */
  private partsAt(parts: readonly Solid[], at: V3, heading: number): Part[] {
    const a = axes(at[0], at[2], heading)
    return parts.map(({ size: [w, high, d], middle: [x, y, z] }) => { const [px, pz] = outward(a, x, z); return { at: { x: px, z: pz, hu: w / 2, hv: d / 2, turn: heading }, y0: at[1] + y - high / 2, y1: at[1] + y + high / 2 } })
  }
  /** The cells of the ground that a thing closes: those below it, or only below its parts where someone fits between them. */
  private closing(h: Hollow | null, b: Block, at: V3, floor: number): number[] {
    const parts = h?.gap ? h.parts() : null
    if (!parts) return this.ground.under(b)
    const out = new Set<number>()
    for (const p of this.partsAt(parts, at, b.turn)) if (p.y1 > floor + 0.25 && p.y0 < floor + 1.8) for (const c of this.ground.under({ at: [p.at.x, (p.y0 + p.y1) / 2, p.at.z], half: [p.at.hu, (p.y1 - p.y0) / 2, p.at.hv], turn: b.turn })) out.add(c)
    return [...out]
  }

  /** Takes a thing into the picture, so that others stay clear of it. */
  add(p: Placed): void {
    this.placed[p.name] = p
    if (this.running || this.hidden.has(p.name)) return
    for (const n in this.boards) this.mark(this.boards[n]!, p)
    if (p.person) this.ground.need(p.at[0], p.at[2], p.name)
    else if (isObstacle(this.kinds[p.kind] ?? NOBODY) && !this.level.doors.some(d => Math.hypot(d.at[0] - p.block.at[0], d.at[2] - p.block.at[2]) < 0.05)) {
      const y0 = p.block.at[1] - p.block.half[1], area = this.level.areas[p.area ?? ""], floor = area ? floorAt(area, p.at[0], p.at[2]) : y0, cells = this.closing(this.hollow(this.kinds[p.kind]!), p.block, p.at, floor), pockets: number[] = []
      if (y0 < floor + 1.8 && y0 + 2 * p.block.half[1] > floor + 0.25) {
        this.ground.cuts(cells, pockets)
        this.ground.close(cells)
        this.ground.close(pockets)
        // Whoever uses what it was put before stands behind it from now on.
        for (const n in this.placed) {
          const o = this.placed[n]!, near = o.front && !this.ground.isOpen(o.front[0], o.front[2]) ? this.standing(this.level.areas[o.area!]!, axes(o.block.at[0], o.block.at[2], o.heading), o.block.half, []) : null
          if (!near) continue
          this.placed[n] = { ...o, front: [near[0], o.front![1], near[1]] }
          this.ground.forget(`the front of ${n}`)
          if (this.kinds[o.kind]?.use) this.ground.need(...near, `the front of ${n}`)
        }
      }
    }
    if (p.front && this.kinds[p.kind]?.use) this.ground.need(p.front[0], p.front[2], `the front of ${p.name}`)
  }
  /** The nearest open ground before something, or else at another side of it, when some cells are closed too. */
  private standing(a: AreaAt, at: Axes, half: V3, closes: readonly number[], sides = true): [x: number, z: number] | null {
    const isOpen = (u: number, v: number): [number, number] | null => {
      const [x, z] = outward(at, u, v), [au, av] = inward(a.axes, x, z)
      // Nobody reaches through a wall.
      if (a.walls.north && av < -a.hv || a.walls.south && av > a.hv || a.walls.west && au < -a.hu || a.walls.east && au > a.hu) return null
      return this.ground.isOpen(x, z) && !closes.includes(this.ground.cell(x, z)) ? [x, z] : null
    }
    // In a corner that is a little to the side.
    for (const u of [0, 0.3, -0.3]) for (const d of [0.45, 0.6, 0.75, 0.9]) { const p = isOpen(u, -half[2] - d); if (p) return p }
    if (!sides) return null
    for (const d of [0.4, 0.5, 0.6]) { const p = isOpen(half[0] + d, 0) ?? isOpen(-half[0] - d, 0) ?? isOpen(0, half[2] + d); if (p) return p }
    return null
  }
  private mark(b: Board, p: Placed): void {
    if (this.hidden.has(p.name)) return
    const a = b.area, k = p.block
    const r = within(a.axes, { x: k.at[0], z: k.at[2], hu: k.half[0], hv: k.half[2], turn: k.turn }), mine = { u0: -a.hu, u1: a.hu, v0: -a.hv, v1: a.hv }
    if (!overlap(r, mine)) return
    const y0 = k.at[1] - k.half[1], y1 = k.at[1] + k.half[1]
    const h = this.hollow(this.kinds[p.kind] ?? NOBODY)
    b.taken.push({ ...r, y0, y1, name: p.name, of: p.name, what: "thing", hard: true, ...(h ? { hollow: { parts: once(() => { const all = h.parts(); return all && this.partsAt(all, p.at, p.heading) }), room: h.room } } : {}) })
    if (p.swing) b.taken.push({ ...within(a.axes, p.swing), y0, y1, name: `the room that ${p.name} swings in`, of: p.name, what: "front", hard: true })
    if (p.front && !p.person) {
      const f = this.before(p.block, p.heading, p.block.half)
      b.taken.push({ ...within(a.axes, f), y0: p.front[1], y1: p.front[1] + 1.8, name: `the room before ${p.name}`, of: p.name, what: "front", hard: this.kinds[p.kind]?.use ?? false })
    }
  }
  /** The free ground before something. */
  private before(b: Block, heading: number, half: V3): Slab {
    const wide = Math.min(Math.max(half[0], BODY), 0.45), x = axes(b.at[0], b.at[2], heading)
    return slab(x, { u0: -wide, u1: wide, v0: -half[2] - FRONT, v1: -half[2] })
  }
  /** The parts of something that count for a try, or nothing when it is solid for that. */
  private open(o: Taken, how: Try): readonly Part[] | null { return o.hollow && (how.exact || !how.loose && o.hollow.room) ? o.hollow.parts() : null }
  /** Whether some of these parts share more than a touch with some of those. */
  private crosses(these: readonly Part[], those: readonly Part[]): boolean {
    return these.some(a => those.some(b => a.y0 < b.y1 - TOUCH && a.y1 > b.y0 + TOUCH && meet(a.at, b.at, TOUCH)))
  }
  /** Whether no other thing is in the free ground before something. */
  private isClear(b: Board, t: Item, at: Axes, half: V3, floor: number, how: Try): boolean {
    const front = this.before({ at: [at.x, 0, at.z], half, turn: at.turn }, at.turn, half), r = within(b.area.axes, front), slack = 0.01
    const isIn = (o: Taken): boolean => { const parts = this.open(o, how); return !parts || this.crosses([{ at: front, y0: floor + 0.25, y1: floor + 1.7 }], parts) }
    for (const o of b.taken) if (o.what === "thing" && o.of !== t.name && o.u0 < r.u1 - slack && o.u1 > r.u0 + slack && o.v0 < r.v1 - slack && o.v1 > r.v0 + slack && o.y0 < floor + 1.7 && o.y1 > floor + 0.25 && isIn(o)) { this.why = `nobody could stand before it, because ${o.name} is there`; return false }
    return true
  }
  /** What something with a hinge swings over up to 120 degrees: to its front, or to its back when what it belongs to is before it. */
  private swing(at: Axes, half: V3, hinge: "left" | "right", back: boolean): Slab {
    const more = half[0], [v0, v1] = back ? [half[2], half[2] + 2 * half[0]] : [-half[2] - 2 * half[0], -half[2]]
    return slab(at, { u0: -half[0] - (hinge === "right" ? more : 0), u1: half[0] + (hinge === "left" ? more : 0), v0, v1 })
  }

  /** The heading of a front that is told where to look, or nothing when that is not there yet. */
  facing(f: Facing, a: AreaAt, x: number, z: number, wall: Side | null, snap: boolean): number | null {
    if (typeof f === "number") return wrap(f * RADIANS)
    if (isSide(f)) return wrap(a.axes.turn + HEADING[f])
    if (f === "wall") {
      if (wall) return wrap(a.axes.turn + HEADING[wall])
      const [u, v] = inward(a.axes, x, z), far = (s: Side): number => a.walls[s] ? (isAlong(s) ? a.hv - signOf(s) * v : a.hu - signOf(s) * u) : Infinity
      return wrap(a.axes.turn + HEADING[[...SIDES].sort((p, q) => far(p) - far(q))[0]!])
    }
    const to = f === "middle" ? [a.axes.x, 0, a.axes.z] : this.placed[f]?.block.at ?? this.level.spots[f]
    if (!to) return null
    if (Math.hypot(to[0]! - x, to[2]! - z) < 0.05) return wrap(a.axes.turn + Math.PI)
    const h = towards(x, z, to[0]!, to[2]!)
    // Furniture stays along the walls as long as its front still looks there about right.
    const quarter = a.axes.turn + Math.round(wrap(h - a.axes.turn) / (Math.PI / 2)) * Math.PI / 2
    return wrap(snap && Math.abs(wrap(h - quarter)) < 30 * RADIANS ? quarter : h)
  }

  /** Tries one place for the middle of a thing, along the axes of an area. Nothing when it can't be there, and `why` tells the reason. */
  try(t: Item, b: Board, u: number, v: number, heading: number, how: Try): Placed | null {
    const a = b.area, turn = wrap(heading - a.axes.turn), c = Math.abs(Math.cos(turn)), s = Math.abs(Math.sin(turn))
    const hu = t.size[0] / 2 * c + t.size[2] / 2 * s, hv = t.size[0] / 2 * s + t.size[2] / 2 * c
    if (Math.abs(u) + hu > a.hu + TOUCH || Math.abs(v) + hv > a.hv + TOUCH) { this.why = `it would leave ${a.name}`; return null }
    const [x, z] = outward(a.axes, u, v), onGround = how.y === null, high = t.size[1]
    if (a.uneven && !a.uneven.holds(x, z)) { this.why = `that is not in ${a.name}`; return null }
    let floor = how.y ?? floorAt(a, x, z)
    if (onGround && t.facts.person && !how.narrow) {
      const h = this.ground.isOpen(x, z) ? this.host.open(x, z) : null
      if (h === null || Math.abs(h - floor) > 0.35) { this.why = `nobody can stand there${this.closedAt(x, z)}`; return null }
      floor = h
    }
    if (a.height !== null && floor + high > a.floor + a.height + TOUCH) { this.why = `it is ${meters(high)} high, and the ceiling of ${a.name} is ${meters(a.height)} above the floor`; return null }
    // On the floor of a house that is one model it stands as high as that is.
    let lift = 0
    if (onGround) for (const o of b.taken) if (u > o.u0 && u < o.u1 && v > o.v0 && v < o.v1) for (const p of this.open(o, how) ?? []) if (p.y1 > floor + lift && p.y1 < floor + 0.35 && p.y0 < floor + 0.05 && o.of !== t.name) { const [pu, pv] = inward(axes(p.at.x, p.at.z, p.at.turn), x, z); if (Math.abs(pu) < p.at.hu && Math.abs(pv) < p.at.hv) lift = p.y1 - floor }
    const air = how.loose && onGround && !t.facts.person ? 0.08 : 0, y0 = floor + lift + (onGround ? STEP : TOUCH), y1 = floor + lift + high
    const xz = axes(x, z, heading), [ox, oz] = outward(xz, -t.middle[0], -t.middle[2])
    /** What it takes up itself: its parts, where it leaves room for others inside of it. */
    const inner = (): readonly Solid[] | null => t.hollow && (how.exact || !how.loose && t.hollow.room) ? t.hollow.parts() : null
    const mine = once((): readonly Part[] => {
      const parts = inner()
      return parts ? this.partsAt(parts, [ox, floor + lift + high / 2 - t.middle[1], oz], heading) : [{ at: { x, z, hu: t.size[0] / 2, hv: t.size[2] / 2, turn: heading }, y0, y1 }]
    })
    // What is thin lies where people walk, and a picture hangs beside them.
    const isThin = t.facts.body === "thin", isFlat = !onGround && t.size[2] < FLAT
    for (const o of b.taken) {
      if (o.u0 >= u + hu + air - TOUCH || o.u1 <= u - hu - air + TOUCH || o.v0 >= v + hv + air - TOUCH || o.v1 <= v - hv - air + TOUCH || o.y0 >= y1 - TOUCH || o.y1 <= y0) continue
      if (o.of === t.name || o.what === "thing" && (o.of === how.on || t.hidden)) continue
      // A stain or a rug can be below someone's feet.
      if (o.what === "thing" && this.placed[o.of] && (t.facts.person && this.placed[o.of]!.body === "thin" || t.facts.body === "thin" && this.placed[o.of]!.person)) continue
      if (o.what !== "thing") {
        if (how.passes || isThin || how.on || isFlat && o.what !== "door" && o.what !== "window" || !o.hard && !how.loose || o.of !== "" && o.of === how.beside) continue
        if (o.what === "door" && how.doors) continue
        if (o.what === "window" && onGround && y1 < o.y0 + 0.3) continue
      } else if (air && (o.u0 >= u + hu - TOUCH || o.u1 <= u - hu + TOUCH || o.v0 >= v + hv - TOUCH || o.v1 <= v - hv + TOUCH) && o.of === how.beside) continue
      const there = this.open(o, how)
      if (o.what === "thing" && (how.exact || !how.loose)) {
        // A floor or a rug can be below what stands on the ground.
        const other = this.placed[o.of], its = other && this.kinds[other.kind]
        if (onGround && other && other.on === null && (t.facts.stands === "rug" || its?.stands === "rug") && Math.abs(o.y0 - floor) < 0.1) continue
        // Walls meet at corners.
        if (how.exact && t.facts.joins && its?.joins && Math.min(o.u1, u + hu) - Math.max(o.u0, u - hu) < CORNER && Math.min(o.v1, v + hv) - Math.max(o.v0, v - hv) < CORNER) continue
      }
      if ((there || inner()) && !this.crosses(mine(), there ?? [{ at: slab(a.axes, o), y0: o.what === "thing" ? o.y0 : o.y0 + SILL, y1: o.y1 }])) continue
      this.why = o.what === "thing" ? `${o.name} is in the way` : o.what === "door" ? `it would block ${o.name}` : o.what === "front" ? `it would take ${o.name}` : `it would stand on ${o.name}`
      return null
    }
    const half: V3 = [t.size[0] / 2, high / 2, t.size[2] / 2]
    // What uses it has to have room before it.
    let front: V3 | null = null
    const faces = how.beside !== null && how.on === null && this.isBefore(xz, how.beside)
    const wants = onGround && !t.facts.person && t.facts.body === "still" && t.facts.stands !== "rug" && !faces && !t.hidden && (t.facts.use || how.loose)
    if (wants && !this.isClear(b, t, xz, half, floor, how)) return null
    const closes = onGround && t.blocks && !t.hidden ? this.closing(t.hollow, { at: [x, floor + high / 2, z], half, turn: heading }, [ox, floor + high / 2 - t.middle[1], oz], floor) : []
    if (wants) {
      const p = this.standing(a, xz, half, closes, false)
      if (p) front = [p[0], floor, p[1]]
      else { this.why = "nobody could stand before it"; return null }
    }
    let swing: Slab | null = null
    if (onGround && t.facts.hinge) {
      swing = this.swing(xz, half, t.facts.hinge, faces)
      const r = within(a.axes, swing)
      const into = b.taken.find(o => o.what === "thing" && o.of !== t.name && o.of !== how.beside && o.u0 < r.u1 - TOUCH && o.u1 > r.u0 + TOUCH && o.v0 < r.v1 - TOUCH && o.v1 > r.v0 + TOUCH && o.y0 < y1 && o.y1 > y0)?.name
        ?? SIDES.map(s => a.walls[s] && (s === "north" ? r.v0 < -a.hv : s === "south" ? r.v1 > a.hv : s === "west" ? r.u0 < -a.hu : r.u1 > a.hu) ? `the ${s} wall` : null).find(s => s !== null)
        ?? (!a.empty && this.host.overlaps({ at: [swing.x, floor + 0.1 + high / 2, swing.z], half: [swing.hu, high / 2, swing.hv], turn: swing.turn }, this.running?.(t.name) ?? -1).some(n => n < 0 || n !== (how.beside === null ? -1 : this.running?.(how.beside))) ? "the scenery" : null)
      if (into) { this.why = `it would swing into ${into}`; return null }
    }
    // The scenery.
    if (!a.empty && !(t.facts.person && onGround && !how.narrow)) {
      const slack = onGround ? (a.uneven ? 0.35 : 0.07) : 0.02, stands = onGround || how.on !== null && !this.placed[how.on]
      if (stands) {
        const h = this.host.floor([x, floor + 0.4, z])
        if (h === null || Math.abs(h - floor) > (onGround ? 0.3 : slack)) { this.why = h === null || h < floor ? "nothing is below it there" : this.inTheWay({ at: [x, floor + high / 2, z], half, turn: heading }); return null }
        floor = h
      }
      const low = floor + (onGround ? (a.uneven ? 0.3 : 0.05) : 0.015)
      const block: Block = { at: [x, (low + floor + high) / 2, z], half: [Math.max(half[0] - 0.01, 0.005), Math.max((floor + high - low) / 2, 0.005), Math.max(half[2] - 0.01, 0.005)], turn: heading }
      if (this.host.overlaps(block, this.running?.(t.name) ?? -1).some(n => n < 0 || n !== (how.on === null ? -1 : this.running?.(how.on)))) {
        if (this.running) this.why = "something is in the way"
        // Between the walls of a house that is one model there can be something of the scene.
        else if (inner() && !this.crossed(mine(), low)) this.why = ""
        else this.why = this.inTheWay(block)
        if (this.why) return null
      }
      if (stands) {
        const h = this.under(xz, half, floor, slack, !!a.uneven)
        if (h === null) return null
        floor = h
      }
      if (how.walled && !this.hasWall(a, how.walled, x, z, floor + Math.min(high / 2, 1), isAlong(how.walled) ? hv : hu)) { this.why = `there is no wall to the ${how.walled}`; return null }
    }
    if (onGround && t.blocks && !t.hidden) {
      if (!front && !this.standing(a, xz, half, closes)) { this.why = "nobody could get to it"; return null }
      const by = how.beside === null ? undefined : this.placed[how.beside]
      if (by?.front && this.kinds[by.kind]?.use && !this.standing(this.level.areas[by.area!]!, axes(by.block.at[0], by.block.at[2], by.heading), by.block.half, closes)) { this.why = `nobody could get to ${by.name}`; return null }
      const cut = this.ground.cuts(closes, [], by && `the front of ${by.name}`)
      if (cut) { this.why = `it would close the way to ${cut}${this.closedBy(t.facts, t.name)}`; return null }
    }
    if (front) front[1] = floor
    floor += lift
    return {
      name: t.name, kind: t.kind, person: t.facts.person, body: t.facts.body, at: [ox, floor + high / 2 - t.middle[1], oz], heading, turn: turned(heading),
      block: { at: [x, floor + high / 2, z], half, turn: heading }, area: a.name, on: how.on, top: floor + (t.facts.top ?? high), walled: how.walled !== null, front, swing,
    }
  }
  /** Whether the scenery is in one of the parts, from a height on. */
  private crossed(parts: readonly Part[], low: number): boolean {
    return parts.some(p => p.y1 > low + 0.01 && this.host.overlaps({ at: [p.at.x, (Math.max(p.y0, low) + p.y1) / 2, p.at.z], half: [Math.max(p.at.hu - 0.01, 0.005), (p.y1 - Math.max(p.y0, low)) / 2, Math.max(p.at.hv - 0.01, 0.005)], turn: p.at.turn }).some(n => n < 0))
  }
  /** What of the scenery is in a block, with its place and how to get rid of it. */
  private inTheWay(b: Block): string {
    const s = inBlock(this.level.standing, b)
    return s ? `${s.name} of the scene is in the way at [${Math.round(s.foot.x * 10) / 10}, ${Math.round(s.foot.z * 10) / 10}], which without: ["${s.name}"] takes away` : "the scenery is in the way"
  }
  /** The height of the ground below something, which has to be as high at its corners as in its middle. */
  private under(at: Axes, half: V3, y: number, slack: number, slopes: boolean): number | null {
    let low = y, high = y
    for (let i = 0; i < 4; i++) {
      const [x, z] = outward(at, (i & 1 ? 0.8 : -0.8) * half[0], (i & 2 ? 0.8 : -0.8) * half[2]), h = this.host.floor([x, y + 0.4, z])
      if (h === null || Math.abs(h - y) > slack) { this.why = "the ground is not even there"; return null }
      low = Math.min(low, h)
      high = Math.max(high, h)
    }
    if (high - low > slack) { this.why = "the ground is not even there"; return null }
    // On a slope it goes into the ground on the upper side, so that nothing of it is in the air.
    return slopes ? low : high
  }
  private hasWall(a: AreaAt, side: Side, x: number, z: number, y: number, deep: number): boolean {
    const [px, pz] = outward(axes(x, z, a.axes.turn + HEADING[side]), 0, -deep - 0.25)
    return this.host.overlaps({ at: [px, y, pz], half: [0.05, 0.05, 0.25], turn: a.axes.turn + HEADING[side] }).length > 0
  }
  /** Whether a thing is right before something that looks along the axes. */
  private isBefore(at: Axes, name: string): boolean {
    const p = this.placed[name]
    if (!p) return false
    const [u, v] = inward(at, p.block.at[0], p.block.at[2])
    return v < 0 && Math.abs(u) < -v
  }

  // --- Relations. Each returns the first place that fits.

  /** The middles along a line that nothing in a band beside it takes, for something with some half extents. */
  private along(t: Item, b: Board, side: Side, across: number, hl: number, ha: number, y0: number, y1: number, loose: boolean): Span[] {
    const flat = isAlong(side), long = (flat ? b.area.hu : b.area.hv) - hl, air = loose ? 0.08 : 0, blocked: Span[] = []
    for (const o of b.taken) {
      if ((flat ? o.v0 : o.u0) >= across + ha - TOUCH || (flat ? o.v1 : o.u1) <= across - ha + TOUCH) continue
      if (o.of === t.name || o.y0 >= y1 - TOUCH || o.y1 <= y0 + STEP || !o.hard && !loose || o.what === "window" && y1 < o.y0 + 0.3 || y0 > b.area.floor && t.size[2] < FLAT && (o.what === "front" || o.what === "start" || o.what === "patrol")) continue
      blocked.push([(flat ? o.u0 : o.v0) - hl - air + TOUCH, (flat ? o.u1 : o.v1) + hl + air - TOUCH])
    }
    return freeSpans(-long, long, blocked)
  }
  /** With its back to a wall, the nearest to a wish first. `some` looks at a few places only, for what can go elsewhere. */
  against(t: Item, w: WhereFacts, b: Board, side: Side, wish: number | null, how: Try, near: Span | null = null, some = false): Placed | null {
    const a = b.area, wall = a.walls[side]
    if (!wall) { this.why = `${a.name} has no wall to the ${side}`; return null }
    const away = wrap(a.axes.turn + HEADING[side] + Math.PI)
    const quarter = (h: number): number => a.axes.turn + Math.round(wrap(h - a.axes.turn) / (Math.PI / 2)) * Math.PI / 2
    const heading = w.facing === undefined ? away : typeof w.facing === "number" ? wrap(w.facing * RADIANS) : quarter(this.facing(w.facing, a, a.axes.x, a.axes.z, side, true) ?? away)
    const turn = wrap(heading - a.axes.turn), c = Math.abs(Math.cos(turn)), s = Math.abs(Math.sin(turn))
    const hu = t.size[0] / 2 * c + t.size[2] / 2 * s, hv = t.size[0] / 2 * s + t.size[2] / 2 * c, [hl, ha] = isAlong(side) ? [hu, hv] : [hv, hu]
    const y0 = a.floor + (w.height ?? 0), hung = w.height !== undefined, half = isAlong(side) ? a.hv : a.hu
    // To the right as one faces the wall.
    const right = side === "north" || side === "east" ? 1 : -1
    const told = w.shift === undefined ? null : w.shift * right
    const go = { ...how, walled: side, y: hung ? y0 : how.y }
    // Rails and panels keep things a little away from some walls.
    for (const gap of w.gap !== undefined ? [w.gap] : hung ? [0.005, wall.gap, wall.gap + 0.1] : a.empty ? [wall.gap] : [wall.gap, wall.gap + 0.1]) {
      const across = signOf(side) * (half - gap - ha)
      let spans = this.along(t, b, side, across, hl, ha, y0, y0 + t.size[1], how.loose)
      if (near) spans = spans.flatMap(([p, q]): Span[] => { const f = Math.max(p, near[0]), e = Math.min(q, near[1]); return e >= f ? [[f, e]] : [] })
      if (told !== null) spans = [[told, told]]
      const places = nearestFirst(spans, told ?? wish ?? 0, some ? 0.25 : 0.1)
      for (const p of some ? places.slice(0, 8) : places) {
        const got = isAlong(side) ? this.try(t, b, p, across, heading, go) : this.try(t, b, across, p, heading, go)
        if (got) return got
      }
      if (!spans.length) this.why = "nothing is free along it"
    }
    return null
  }

  private corner(t: Item, w: WhereFacts, b: Board, corner: string, how: Try): Placed | null {
    const a = b.area, [ns, ew] = corner.split("_") as [Side, Side], wu = a.walls[ew], wv = a.walls[ns]
    if (!wu || !wv) { this.why = `${a.name} has no walls that meet to the ${ns} ${ew}`; return null }
    const [x, z] = outward(a.axes, signOf(ew) * Math.max(a.hu - t.size[0] / 2, 0), signOf(ns) * Math.max(a.hv - t.size[2] / 2, 0))
    for (const back of [ns, ew]) {
      const heading = w.facing === undefined ? wrap(a.axes.turn + HEADING[back] + Math.PI) : this.facing(w.facing, a, x, z, back, true) ?? 0
      const turn = wrap(heading - a.axes.turn), c = Math.abs(Math.cos(turn)), s = Math.abs(Math.sin(turn))
      const hu = t.size[0] / 2 * c + t.size[2] / 2 * s, hv = t.size[0] / 2 * s + t.size[2] / 2 * c
      for (const more of a.empty ? [0] : [0, 0.1, 0.2]) {
        const got = this.try(t, b, signOf(ew) * (a.hu - (w.gap ?? wu.gap) - more - hu), signOf(ns) * (a.hv - (w.gap ?? wv.gap) - more - hv), heading, { ...how, walled: back, y: w.height === undefined ? how.y : a.floor + w.height })
        if (got) return got
      }
    }
    return null
  }

  /** On top of a thing or on a surface: along its width first, then further to its front and back. */
  private onTop(t: Item, w: WhereFacts, on: string, how: Try): Placed | null {
    const s = this.level.surfaces[on], p = this.placed[on]
    const tops: { slab: Slab; y: number; heading: number }[] = p ? [{ slab: { x: p.block.at[0], z: p.block.at[2], hu: p.block.half[0], hv: p.block.half[2], turn: p.block.turn }, y: p.top, heading: p.heading }]
      : s!.tops.map(slab => ({ slab, y: s!.height, heading: s!.heading }))
    const area = p ? p.area : s!.area
    if (!area) { this.why = `${on} is in no area`; return null }
    const b = this.board(area), beside = w.next_to ? this.placed[w.next_to]?.block.at ?? this.level.spots[w.next_to] ?? null : null
    // What has its top below its upper edge holds things inside.
    const inside = p ? p.block.at[1] + p.block.half[1] - p.top : 0, rim = inside > 0.01 ? 0.05 : -0.02
    if (t.facts.drapes) {
      // It lies above the highest part, and falls over the rest from there.
      const top = tops[0]!, a = axes(top.slab.x, top.slab.z, top.heading), [x, z] = outward(a, w.shift === undefined ? 0 : -w.shift, 0), [u, v] = inward(b.area.axes, x, z)
      const heading = w.facing === undefined ? top.heading : this.facing(w.facing, b.area, top.slab.x, top.slab.z, null, true) ?? top.heading
      return this.try(t, b, u, v, heading, { ...how, y: top.y + Math.max(inside, 0) + LAID, on, beside: null, exact: true })
    }
    if (inside > 0.01 && t.size[1] > inside) { this.why = `it is ${meters(t.size[1])} high, and there is ${meters(inside)} inside ${on}`; return null }
    let small = true
    for (const top of tops) {
      // Axes that look out of its front, so that u goes to the left of who faces it.
      const x = axes(top.slab.x, top.slab.z, top.heading), r = within(x, top.slab)
      const heading = w.facing === undefined ? top.heading : this.facing(w.facing, b.area, top.slab.x, top.slab.z, null, true) ?? top.heading
      const turn = wrap(heading - x.turn), c = Math.abs(Math.cos(turn)), n = Math.abs(Math.sin(turn))
      const hu = t.size[0] / 2 * c + t.size[2] / 2 * n, hv = t.size[0] / 2 * n + t.size[2] / 2 * c, lu = r.u1 - hu - rim, lv = r.v1 - hv - rim
      if (lu < 0 || lv < 0) continue
      small = false
      const [nu, nv] = beside ? inward(x, beside[0], beside[2]) : [w.shift === undefined ? 0 : -w.shift, 0]
      if (w.shift !== undefined && Math.abs(w.shift) > lu) { this.why = `with a shift of ${meters(w.shift)} it would hang over the edge of ${on}`; continue }
      const spanU: Span = [w.side === "left" ? Math.max(nu, -lu) : -lu, w.side === "right" ? Math.min(nu, lu) : lu]
      const spanV: Span = [w.side === "behind" ? Math.max(nv, -lv) : -lv, w.side === "front" ? Math.min(nv, lv) : lv]
      if (spanU[0] > spanU[1] || spanV[0] > spanV[1]) { this.why = `nothing is free on that side of ${w.next_to}`; continue }
      for (const v of nearestFirst([spanV], nv, 0.12)) for (const u of w.shift !== undefined ? [nu] : nearestFirst([spanU], nu, 0.08)) {
        const [wx, wz] = outward(x, u, v), [bu, bv] = inward(b.area.axes, wx, wz)
        const got = this.try(t, b, bu, bv, heading, { ...how, y: top.y, on, beside: null })
        if (got) return got
      }
    }
    if (small) this.why = `it is ${meters(t.size[0])} x ${meters(t.size[2])} on the ground, and ${on} only ${meters(2 * tops[0]!.slab.hu)} x ${meters(2 * tops[0]!.slab.hv)}`
    return null
  }

  private nextTo(t: Item, w: WhereFacts, to: string, only: string | null, how: Try): Placed | null {
    let p = this.placed[to]
    // What stands on something has its neighbors there too, as long as they are no people.
    if (p?.on && !t.facts.person) {
      const got = this.onTop(t, { ...w, next_to: to }, p.on, how)
      if (got || !w.side) return got
    }
    const s = p ? null : this.level.surfaces[to]
    if (p?.on && t.facts.person) p = this.placed[p.on] ?? p
    if (!p && !s) return this.nearSpot(t, w, to, only, how)
    const anchors = p ? [{ at: [p.block.at[0], p.block.at[2]] as const, hu: p.block.half[0], hv: p.block.half[2], turn: p.block.turn, heading: p.heading }]
      : s!.tops.map(o => ({ at: [o.x, o.z] as const, hu: o.hu, hv: o.hv, turn: o.turn, heading: s!.heading }))
    const area = only ?? (p ? p.area : s!.area)
    if (!area) { this.why = `${to} is in no area`; return null }
    // Beside what hangs on a wall, what hangs too is at the height of its middle. The rest stands on the floor.
    if (p && how.y === null && w.height === undefined && !p.on && t.facts.body === "still" && !t.facts.person && p.block.at[1] - p.block.half[1] > this.level.areas[area]!.floor + 0.3) {
      if (!t.facts.stands) { this.lacks = unsaid(t, `beside ${to}, which hangs`); return null }
      if (t.facts.stands === "wall") how = { ...how, y: Math.max(p.block.at[1] - t.size[1] / 2, this.level.areas[area]!.floor) }
    }
    if (w.height !== undefined) how = { ...how, y: this.level.areas[area]!.floor + w.height }
    // Beside what belongs to the scene there can be a rail or a foot in the way.
    const least = t.facts.person ? 0.3 : 0.05, gaps = w.gap !== undefined ? [w.gap] : s ? [least, least + 0.1, least + 0.2] : [least]
    for (const gap of gaps) for (const o of anchors) {
      const x = axes(o.at[0], o.at[1], o.heading)
      const r = within(x, { x: o.at[0], z: o.at[1], hu: o.hu, hv: o.hv, turn: o.turn })
      for (const side of w.side === undefined ? ["right", "left", "front", "behind"] : [w.side]) {
        // Along the axes of what it is next to, whose front is north there and whose right, as one faces it, is west.
        const way = isSide(side) ? sideOf(this.level.areas[area]!.axes.turn + HEADING[side], o.heading) : ({ right: "west", left: "east", front: "north", behind: "south" } as const)[side as "right"]
        if (!way) { this.why = `there is no side ${side}`; return null }
        const flat = isAlong(way), back = wrap(o.heading + (way === "north" ? Math.PI : 0))
        const home = this.board(area), own = this.spin(t, w, home.area, o.at[0], o.at[1], back, x)
        const across = signOf(way) * ((flat ? r.v1 + own.hv : r.u1 + own.hu) + gap)
        // With a wall behind both, their backs are in one line.
        const wish = !flat && p?.walled ? r.v1 - own.hv : 0, reach = Math.max((flat ? r.u1 + own.hu : r.v1 + own.hv) - 0.1, Math.abs(wish))
        // A door belongs right before what it closes.
        for (const l of t.facts.hinge ? [0] : nearestFirst([[-reach, reach]], wish, 0.1)) {
          const [wx, wz] = flat ? outward(x, l, across) : outward(x, across, l)
          let b = home, [u, v] = inward(b.area.axes, wx, wz)
          if (Math.abs(u) > b.area.hu || Math.abs(v) > b.area.hv) {
            const other = only ? null : areaOf(this.level, [wx, floorAt(home.area, wx, wz) + 0.1, wz])
            if (!other) { this.why = `it would leave ${area}`; continue }
            b = this.board(other);
            [u, v] = inward(b.area.axes, wx, wz)
          }
          const heading = w.facing === undefined ? back : this.facing(w.facing, b.area, wx, wz, null, !t.facts.person) ?? back
          const got = this.try(t, b, u, v, heading, { ...how, beside: p?.name ?? null })
          if (got) return got
        }
      }
    }
    return null
  }
  /** The half extents of a thing along some axes, with the heading that it will have. */
  private spin(t: Item, w: WhereFacts, a: AreaAt, x: number, z: number, usual: number, along: Axes): { hu: number; hv: number } {
    const heading = w.facing === undefined ? usual : this.facing(w.facing, a, x, z, null, !t.facts.person) ?? usual
    const turn = wrap(heading - along.turn), c = Math.abs(Math.cos(turn)), s = Math.abs(Math.sin(turn))
    return { hu: t.size[0] / 2 * c + t.size[2] / 2 * s, hv: t.size[0] / 2 * s + t.size[2] / 2 * c }
  }

  /** Beside a doorway, or around another spot. */
  private nearSpot(t: Item, w: WhereFacts, spot: string, only: string | null, how: Try): Placed | null {
    const at = this.level.spots[spot]!, area = only ?? spot.split(".")[0]!, b = this.board(area), door = this.level.doors.find(d => d.spots.includes(spot))
    const [u, v] = inward(b.area.axes, at[0], at[2]), half = Math.max(t.size[0], t.size[2]) / 2
    if (door) {
      const side = SIDES.find(s => b.area.walls[s] && Math.abs((isAlong(s) ? v - signOf(s) * b.area.hv : u - signOf(s) * b.area.hu)) < door.deep + 0.1)
      if (side) {
        const l = isAlong(side) ? u : v, far = door.wide / 2 + half + 1.2
        const got = this.against(t, w, b, side, l + 0.01, { ...how }, [l - far, l + far])
        if (got) return got
      }
    }
    return this.around(t, w, b, u, v, (w.gap ?? 0.3) + half, (w.gap ?? 0.3) + half + 1.2, how)
  }
  /** The nearest place around a point, from one distance to another. */
  private around(t: Item, w: WhereFacts, b: Board, u: number, v: number, near: number, far: number, how: Try): Placed | null {
    let why = ""
    if (near === 0) { const got = this.free(t, w, b, u, v, how); if (got) return got; why = this.why }
    const n = Math.ceil(far / 0.2), points: [number, number, number][] = []
    for (let i = -n; i <= n; i++) for (let k = -n; k <= n; k++) { const d = Math.hypot(i, k) * 0.2; if (d > 0 && d >= near - 0.001 && d <= far) points.push([d, i * 0.2, k * 0.2]) }
    for (const [, du, dv] of points.sort((p, q) => p[0] - q[0] || q[2] - p[2] || q[1] - p[1])) {
      const got = this.free(t, w, b, u + du, v + dv, how)
      if (got) return got
      why ||= this.why
    }
    this.why = why
    return null
  }
  /** Somewhere in an area with the front to where it is told, or to the middle. */
  private free(t: Item, w: WhereFacts, b: Board, u: number, v: number, how: Try): Placed | null {
    const a = b.area
    if (Math.abs(u) > a.hu || Math.abs(v) > a.hv) { this.why = `it would leave ${a.name}`; return null }
    const [x, z] = outward(a.axes, u, v), usual = this.facing("middle", a, x, z, null, false)!
    const quarter = a.axes.turn + Math.round(wrap(usual - a.axes.turn) / (Math.PI / 2)) * Math.PI / 2
    const heading = w.facing === undefined ? (t.facts.person ? usual : wrap(quarter)) : this.facing(w.facing, a, x, z, null, !t.facts.person) ?? wrap(quarter)
    const y = w.height === undefined ? how.y : a.floor + w.height
    if (!how.origin || !t.facts.from) return this.try(t, b, u, v, heading, { ...how, y })
    const [dx, dy, dz] = t.facts.from, c = Math.cos(heading), s = Math.sin(heading), to = inward(a.axes, x + dx * c - dz * s, z + dx * s + dz * c)
    return this.try(t, b, to[0], to[1], heading, { ...how, y: Math.abs(dy) > 0.001 ? (y ?? a.floor) + dy : y })
  }

  private at(t: Item, w: WhereFacts, how: Try): Placed | null {
    if (typeof w.at !== "string") {
      const [px, py, pz] = w.at!, at: V3 = this.running ? [px, py, pz] : pointIn(this.level.areas, [px, py, pz])
      const area = w.in ?? areaOf(this.level, [at[0], at[1] + 0.1, at[2]])
      if (!area) { this.why = `that point is in no area. Give the ground around it a name in the areas of the place, such as here: zone([${Math.floor(at[0]) - 2}, ${Math.floor(at[2]) - 2}], [${Math.floor(at[0]) + 3}, ${Math.floor(at[2]) + 3}])`; return null }
      // A house at a point of a yard may be larger than the yard, as long as the open ground around it has room.
      const wider = w.in !== undefined ? [] : Object.values(this.level.areas).filter(a => a.name !== area && a.height === null && isIn(this.level, at, a.name)).sort((a, b) => a.hu * a.hv - b.hu * b.hv).map(a => a.name)
      let why = ""
      for (const name of [area, ...wider]) {
        const b = this.board(name), [u, v] = inward(b.area.axes, at[0], at[2]), up = at[1] - floorAt(b.area, at[0], at[2])
        // A point above the floor tells how high it is.
        const got = this.free(t, w.height === undefined && !t.facts.person && up > 0.05 ? { ...w, height: up } : w, b, u, v, { ...how, exact: true, origin: !this.running })
        if (got) return got
        why = this.why
        if (this.why !== `it would leave ${name}`) break
      }
      this.why = why
      return null
    }
    const at = w.at, p = this.level.spots[at]!, area = w.in ?? at.split(".")[0]!, b = this.board(area), [u, v] = inward(b.area.axes, p[0], p[2])
    return this.around(t, w, b, u, v, 0, 1.6, { ...how, doors: t.facts.person })
  }

  private fills(t: Item, w: WhereFacts, spot: string): Placed | null {
    const d = this.level.doors.find(d => d.spots.includes(spot))
    if (!d) { this.why = `${spot} is no doorway`; return null }
    if (t.size[0] > d.wide + 0.02 || t.size[1] > d.high + 0.02) { this.why = `it is ${meters(t.size[0])} wide and ${meters(t.size[1])} high, and the doorway ${meters(d.wide)} x ${meters(d.high)}`; return null }
    const other = Object.values(this.placed).find(p => p.on === null && Math.hypot(p.block.at[0] - d.at[0], p.block.at[2] - d.at[2]) < 0.3)
    if (other) { this.why = `${other.name} is in that doorway already`; return null }
    // Its front looks out of the area that the spot is named after.
    const area = spot.split(".")[0]!, out = d.of === area ? d.heading : wrap(d.heading + Math.PI)
    const heading = w.facing === undefined ? out : this.facing(w.facing, this.level.areas[area]!, d.at[0], d.at[2], null, true) ?? out
    const x = axes(d.at[0], d.at[2], heading), [ox, oz] = outward(x, -t.middle[0], -t.middle[2]), high = t.size[1]
    return {
      name: t.name, kind: t.kind, person: t.facts.person, body: t.facts.body, at: [ox, d.at[1] + high / 2 - t.middle[1], oz], heading, turn: turned(heading),
      block: { at: [d.at[0], d.at[1] + high / 2, d.at[2]], half: [t.size[0] / 2, high / 2, t.size[2] / 2], turn: heading }, area, on: null, top: d.at[1] + high, walled: false, front: null, swing: null,
    }
  }

  /** Anywhere in an area, by what its kind says about where it stands: at a wall, at the ceiling, or where chance has it. */
  private anywhere(t: Item, w: WhereFacts, b: Board, how: Try): Placed | null {
    const a = b.area, name = t.name, half = Math.min(t.size[0], t.size[2]) / 2, { stands } = t.facts, hangs = stands === "wall"
    if (!stands && t.facts.body === "still" && !t.facts.person) { this.lacks = unsaid(t, `anywhere in ${a.name}`); return null }
    if (stands === "ceiling" && w.height === undefined) {
      if (a.height === null) { this.why = `it hangs from a ceiling, and ${a.name} has none`; return null }
      return this.around(t, { ...w, height: a.height - t.size[1] }, b, 0, 0, 0, Math.max(a.hu, a.hv), how)
    }
    if (hangs && w.height === undefined) { this.why = "it hangs on a wall, and nobody says at which height"; return null }
    if (hangs || stands === "floor" && w.facing === undefined && w.height === undefined) {
      this.why = `${a.name} has no walls`
      const first = Math.floor(chance(name, "side") * 4)
      for (let i = 0; i < 4; i++) {
        const side = SIDES[(first + i) % 4]!, long = isAlong(side) ? a.hu : a.hv
        if (!a.walls[side]) continue
        const got = this.against(t, w, b, side, (chance(name, side) - 0.5) * 2 * long, how, null, true)
        if (got) return got
      }
      if (hangs) return null
    }
    const lu = a.hu - half, lv = a.hv - half
    if (lu < 0 || lv < 0) { this.why = `${a.name} is only ${meters(2 * a.hu)} x ${meters(2 * a.hv)}`; return null }
    const su = chance(name, "u"), sv = chance(name, "v")
    for (let i = 0; i < 24; i++) {
      if (i) this.tally?.set(this.why, (this.tally.get(this.why) ?? 0) + 1)
      const got = this.free(t, w, b, ((su + i * 0.7548776662) % 1 * 2 - 1) * lu, ((sv + i * 0.5698402910) % 1 * 2 - 1) * lv, how)
      if (got) return got
    }
    const step = Math.max(0.25, Math.sqrt(4 * lu * lv / 2000)), nu = Math.floor(2 * lu / step) + 1, nv = Math.floor(2 * lv / step) + 1, from = Math.floor(chance(name) * nu * nv)
    for (let i = 0; i < nu * nv; i++) {
      this.tally?.set(this.why, (this.tally.get(this.why) ?? 0) + 1)
      const c = (from + i) % (nu * nv), got = this.free(t, w, b, -lu + (c % nu) * step, -lv + Math.floor(c / nu) * step, how)
      if (got) return got
    }
    return null
  }

  /** The first place that a relation allows, or nothing. */
  /** `runs` is for a place that runs, where someone can stand in a doorway for a while. */
  find(t: Item, w: WhereFacts, runs = false): Placed | null {
    this.lacks = null
    const tight = { ...TRY, loose: false, narrow: true }
    for (const how of [TRY, { ...TRY, loose: false }, ...(t.facts.person && !t.where.patrol ? [tight] : []), ...(t.facts.person && runs ? [{ ...tight, doors: true, passes: true }] : [])]) {
      const got = this.one(t, w, how)
      if (got) return got.on !== null && w.facing !== undefined ? { ...got, faces: true } : got
    }
    return null
  }
  private one(t: Item, w: WhereFacts, how: Try): Placed | null {
    if (w.fills !== undefined) return this.fills(t, w, w.fills)
    if (w.at !== undefined) return this.at(t, w, how)
    const next = w.next_to === undefined ? null : this.placed[w.next_to] ?? null
    const area = w.in ?? (w.on ? this.placed[w.on]?.area ?? this.level.surfaces[w.on]?.area : undefined) ?? next?.area ?? (w.next_to ? this.level.surfaces[w.next_to]?.area ?? w.next_to.split(".")[0] : undefined)
    if (w.on !== undefined) return this.onTop(t, w, w.on, how)
    if (area === undefined || !this.level.areas[area]) { this.why = "it does not say in which area"; return null }
    const b = this.board(area)
    if (w.corner !== undefined) return this.corner(t, w, b, w.corner, how)
    if (w.against !== undefined) {
      if (w.next_to === undefined) return this.against(t, w, b, w.against as Side, null, how)
      // Along the wall, on either side of its neighbor and near to it.
      const at = next?.block.at ?? this.level.spots[w.next_to] ?? [b.area.axes.x, 0, b.area.axes.z], side = w.against as Side, [u, v] = inward(b.area.axes, at[0], at[2]), l = isAlong(side) ? u : v
      const far = (next ? Math.max(next.block.half[0], next.block.half[2]) : 0.5) + Math.max(t.size[0], t.size[2]) / 2 + (w.gap ?? 0) + 0.4
      const right = side === "north" || side === "east" ? 1 : -1, after = w.side === "right" ? right : w.side === "left" ? -right : w.side === "east" || w.side === "south" ? 1 : w.side === "west" || w.side === "north" ? -1 : 0
      const { gap: _, ...rest } = w
      return this.against(t, rest, b, side, l + 0.001 * right, { ...how, beside: next?.name ?? null }, [after > 0 ? l : l - far, after < 0 ? l : l + far])
    }
    if (w.next_to !== undefined) return this.nextTo(t, w, w.next_to, w.in ?? null, how)
    return this.anywhere(t, w, b, how)
  }

  /** The thing that stands in a part of an area. */
  private thingIn(a: AreaAt, r: Rect): string | null {
    return Object.keys(this.placed).find(n => {
      const b = this.placed[n]!.block
      return overlap(within(a.axes, { x: b.at[0], z: b.at[2], hu: b.half[0], hv: b.half[2], turn: b.turn }), r)
    }) ?? null
  }

  /** The longest free part of a wall for something with a depth and a height, and what is at both of its ends. */
  stretch(t: Item, b: Board, side: Side, y: number): { long: number; from: string; to: string } {
    const a = b.area, deep = t.size[2], flat = isAlong(side), long = flat ? a.hu : a.hv, half = flat ? a.hv : a.hu, wall = a.walls[side]!
    const across = signOf(side) * (half - wall.gap - deep / 2), marks: [Span, string][] = []
    for (const o of b.taken) {
      const [o0, o1, c0, c1] = flat ? [o.u0, o.u1, o.v0, o.v1] : [o.v0, o.v1, o.u0, o.u1]
      if (o.hard && o.y0 < y + t.size[1] && o.y1 > y + STEP && c0 < across + deep / 2 - TOUCH && c1 > across - deep / 2 + TOUCH) marks.push([[o0, o1], o.name])
    }
    if (!a.empty) for (let l = -long; l < long; l += 0.2) {
      const [x, z] = flat ? outward(a.axes, l + 0.1, across) : outward(a.axes, across, l + 0.1)
      const wide = 0.09, box: V3 = flat ? [wide, t.size[1] / 2 - 0.04, deep / 2 - 0.01] : [deep / 2 - 0.01, t.size[1] / 2 - 0.04, wide]
      if (this.host.overlaps({ at: [x, y + t.size[1] / 2 + 0.05, z], half: box, turn: a.axes.turn }, this.running?.(t.name) ?? -1).length) marks.push([[l, l + 0.2], this.thingIn(a, flat ? { u0: l, u1: l + 0.2, v0: across - deep / 2, v1: across + deep / 2 } : { u0: across - deep / 2, u1: across + deep / 2, v0: l, v1: l + 0.2 }) ?? "what the scene has there"])
    }
    const [low, high] = flat ? ["the west wall", "the east wall"] : ["the north wall", "the south wall"]
    let best = { long: 0, from: low, to: high }
    for (const [p, q] of freeSpans(-long, long, marks.map(m => m[0]))) if (q - p > best.long + 0.001) best = { long: q - p, from: marks.find(m => Math.abs(m[0][1] - p) < 0.001)?.[1] ?? low, to: marks.find(m => Math.abs(m[0][0] - q) < 0.001)?.[1] ?? high }
    return best
  }
}

/** For what is there and has no kind any more. */
const NOBODY: KindFacts = { person: true, model: "", body: "thin", use: false }
/** Whether those who walk have to go around it. */
const isObstacle = (f: KindFacts): boolean => !f.person && f.body !== "thin" && !(f.body === "loose" && (f.weight ?? Infinity) < PUSHED)
/** Asks where a thing stands that a place only puts into an area or beside something. */
const unsaid = (t: Item, where: string): Refusal =>
  new Refusal(`${t.name} is put ${where}, and neither its kind nor its model says where such a thing stands: with \`stands\``, { at: `kinds/${t.kind}`, valid: STANDS.map(s => `stands: "${s}"`), example: 'stands: "floor"' })

const KEYS = ["in", "on", "against", "corner", "next_to", "side", "at", "fills", "gap", "height", "shift", "facing", "patrol"] as const
/** A put as it is in a file. */
const written = (name: string, kind: string, w: PutFacts["where"]): string =>
  `${name}: put("${kind}", { ${KEYS.filter(k => w[k] !== undefined).map(k => `${k}: ${JSON.stringify(w[k]).replaceAll(",", ", ")}`).join(", ")} })`

/** Areas that were refused and are not there. Each has its own refusal, so what names one is not wrong too. */
const refusedAreas = (level: Layout): string[] => level.refused.map(r => r.more.at ?? "").filter(a => a.startsWith("areas.")).map(a => a.slice(6)).filter(a => !level.areas[a])

/** The areas, things and spots that a put names, and what is wrong with them. */
function misnamed(name: string, kind: string, w: PutFacts["where"], level: Layout, things: Readonly<Record<string, unknown>>, at: string): Refusal[] {
  const out: Refusal[] = [], areas = Object.keys(level.areas), spots = Object.keys(level.spots), surfaces = Object.keys(level.surfaces), others = Object.keys(things).filter(n => n !== name)
  const gone = refusedAreas(level)
  const check = (what: string, word: unknown, names: readonly string[], more: object = {}): void => {
    if (typeof word === "string" && !names.includes(word) && !gone.includes(word.split(".")[0]!)) out.push(unknown(what, word, names, { at, ...more }))
  }
  check("area", w.in, areas)
  check("thing or surface", w.on, [...others, ...surfaces])
  check("thing, surface or spot", w.next_to, [...others, ...surfaces, ...spots])
  check("spot", w.at, spots)
  check("wall", w.against, SIDES)
  check("corner", w.corner, ["north_east", "south_east", "south_west", "north_west"])
  if (w.side !== undefined) check("side", w.side, ["left", "right", "front", "behind", ...SIDES])
  const doors = level.doors.flatMap(d => d.spots)
  if (w.fills !== undefined && spots.includes(w.fills) && !doors.includes(w.fills)) out.push(new Refusal(`${w.fills} is no doorway, so ${name} can't fill it`, { at, valid: doors.map(d => `fills: "${d}"`), example: written(name, kind, { ...w, fills: doors[0] ?? "office.door" }) }))
  else check("doorway", w.fills, doors)
  if (typeof w.facing === "string") check("thing, spot or direction", w.facing, [...others, ...spots, ...SIDES, "wall", "middle"])
  for (const p of w.patrol ?? []) check("spot", p, spots)
  return out
}

/** What a put needs before it can be looked at. */
const needs = (w: WhereFacts, things: Readonly<Record<string, unknown>>, name: string): string[] => [w.on, w.next_to].filter((n): n is string => n !== undefined && n in things && n !== name)

/** Relations that can't be told together, by what a thing is put with first. */
const ALONE: Readonly<Record<string, readonly (keyof WhereFacts)[]>> = {
  fills: ["in", "on", "against", "corner", "next_to", "at", "shift", "gap", "height"],
  at: ["on", "against", "corner", "next_to", "shift", "gap"],
  on: ["against", "corner", "height"],
  corner: ["against", "next_to", "shift"],
}

/** Tells what is wrong with a put that found no place, and what would work. */
function explain(f: Filler, t: Item, place: string): Refusal {
  if (f.lacks) return f.lacks
  const w = t.where, at = place, valid: string[] = []
  let example = "", why = f.why
  const offer = (label: string, other: WhereFacts): void => {
    if (valid.length >= 8 || !f.find(t, other)) return
    valid.push(label)
    example ||= written(t.name, t.kind, { ...other, ...(w.patrol ? { patrol: w.patrol } : {}) })
  }
  const { shift: _shift, gap: _gap, ...plain } = w, area = w.in ?? (w.next_to ? f.placed[w.next_to]?.area ?? undefined : undefined)
  const walls = (): void => { if (area) for (const s of SIDES) if (f.level.areas[area]?.walls[s]) offer(`against: "${s}"`, { ...(w.height === undefined ? {} : { height: w.height }), in: area, against: s }) }
  let what = ""
  if (w.against !== undefined && isSide(w.against) && w.on === undefined && area) {
    const a = f.level.areas[area]!, side = w.against
    what = `${t.name} does not fit against the ${side} wall of ${area}`
    if (!a.walls[side]) {
      const has = SIDES.filter(s => a.walls[s])
      const inside = Object.values(f.level.areas).filter(o => SIDES.every(s => o.walls[s])).map(o => o.name)
      why = `${area} has no wall to the ${side}`
      if (!has.length) { why = `${area} has no walls`; for (const n of inside) offer(`in: "${n}"`, { ...plain, in: n }) }
    } else if (a.height !== null && (w.height ?? 0) + t.size[1] > a.height + TOUCH) {
      why = `it is ${meters(t.size[1])} high${w.height ? ` and hangs at ${meters(w.height)}` : ""}, and the ceiling of ${area} is ${meters(a.height)} above the floor`
      for (const n in f.level.areas) if (n !== area) offer(`in: "${n}"`, { in: n })
    } else if (w.shift === undefined) {
      const s = f.stretch(t, f.board(area), side, a.floor + (w.height ?? 0))
      if (s.long < t.size[0]) why = `it is ${meters(t.size[0])} wide and the longest free stretch is ${meters(s.long)}${s.long > 0 ? `, between ${s.from} and ${s.to}` : ""}`
      else why = `it is ${meters(t.size[0])} wide, and where that is free, ${why}`
    } else {
      why = `with a shift of ${meters(w.shift)} ${why}`
      const got = f.find(t, plain)
      if (got) {
        const [u, v] = inward(a.axes, got.block.at[0], got.block.at[2]), l = (isAlong(side) ? u : v) * (side === "north" || side === "east" ? 1 : -1), shift = Math.round(l * 100) / 100
        offer(`shift: ${shift}`, { ...w, shift })
      }
    }
    walls()
  } else if (w.corner !== undefined && area) {
    what = `${t.name} does not fit into the ${w.corner.replace("_", " ")} corner of ${area}`
    for (const c of ["north_east", "south_east", "south_west", "north_west"]) if (c !== w.corner) offer(`corner: "${c}"`, { ...w, corner: c })
    walls()
  } else if (w.on !== undefined) {
    what = `${t.name} does not fit on ${w.on}`
    if (w.shift !== undefined) offer("no shift", plain)
    for (const n in f.level.surfaces) if (n !== w.on) offer(`on: "${n}"`, { on: n })
    const p = f.placed[w.on]
    if (p?.area) for (const n in f.placed) if (n !== w.on && f.placed[n]!.area === p.area && !f.placed[n]!.on && !f.placed[n]!.person) offer(`on: "${n}"`, { on: n })
  } else if (w.next_to !== undefined) {
    what = `${t.name} does not fit ${w.side === undefined ? "next to" : w.side === "front" ? "in front of" : w.side === "behind" ? "behind" : `to the ${w.side} of`} ${w.next_to}`
    for (const s of ["right", "left", "front", "behind"]) if (s !== w.side && w.side !== undefined) offer(`side: "${s}"`, { ...w, side: s })
    if (area) offer(`in: "${area}"`, { in: area })
  } else if (w.at !== undefined) {
    what = `${t.name} can't be at ${typeof w.at === "string" ? w.at : `[${w.at.join(", ")}]`}`
    const high = f.level.areas[typeof w.at === "string" ? w.at.split(".")[0]! : area ?? areaOf(f.level, w.at as V3) ?? ""]?.height
    if (w.height !== undefined && high && w.height + t.size[1] > high) { const height = Math.floor((high - t.size[1]) * 100) / 100; offer(`height: ${height}`, { ...w, height }) }
    const home = typeof w.at === "string" ? w.at.split(".")[0]! : areaOf(f.level, w.at as V3)
    if (home) { for (const s in f.level.spots) if (s.startsWith(`${home}.`) && s !== w.at) offer(`at: "${s}"`, { ...w, at: s }); offer(`in: "${home}"`, { in: home }) }
  } else if (w.fills !== undefined) {
    what = `${t.name} does not fit into the doorway ${w.fills}`
    for (const d of f.level.doors) for (const s of d.spots.slice(0, 1)) offer(`fills: "${s}"`, { fills: s })
    // A doorway of a room of this place can be made to fit.
    const d = f.level.doors.find(d => d.spots.includes(w.fills!)), room = d && [d.of, d.to].find(n => f.level.areas[n]?.kind === "room")
    if (d && room && (t.size[0] > d.wide || t.size[1] > d.high)) {
      const up = (n: number): number => Math.ceil(n * 100 - 0.5) / 100
      const how = `door_to: { to: "${room === d.of ? d.to : d.of}", wide: ${up(Math.max(t.size[0], 0.7))}, high: ${up(Math.max(t.size[1], 1.9))} }`
      valid.unshift(`${how} in ${room}`)
      example ||= `${room}: room("${2 * f.level.areas[room]!.hu}x${2 * f.level.areas[room]!.hv} m", { ${how} })`
    }
  } else if (w.in !== undefined) {
    const a = f.level.areas[w.in]!
    what = `${t.name} finds no place in ${w.in}, which is ${meters(2 * a.hu)} x ${meters(2 * a.hv)}`
    if (t.facts.stands === "wall" && w.height === undefined) offer("height: 1.5", { ...w, height: 1.5 })
    const whys = new Map<string, number>()
    f.tally = whys
    f.find(t, w)
    f.tally = null
    why = `it is ${meters(t.size[0])} x ${meters(t.size[2])}, and mostly ${[...whys].sort((p, q) => q[1] - p[1])[0]?.[0] ?? why}`
    for (const n in f.level.areas) if (n !== w.in) offer(`in: "${n}"`, { in: n })
  } else {
    what = `${t.name} does not say where it is`
    why = "one of in, on, at, next_to and fills has to be there"
    const n = Object.keys(f.level.areas)[0]!
    valid.push(...Object.keys(f.level.areas).slice(0, 8).map(a => `in: "${a}"`))
    example = written(t.name, t.kind, { in: n })
  }
  return new Refusal(`${what}: ${why}`, { at, valid, ...(example ? { example } : {}) })
}

/** The sizes of models, and what they leave free, for all attempts to fill a place. */
interface Sizes { readonly whole: Record<string, { size: V3; middle: V3 } | null>; readonly hollow: Record<string, Hollow | null> }
const itemOf = (f: Filler, name: string, put: PutFacts, hidden = false): Item | null => {
  const facts = f.kinds[put.put], s = facts && f.size(facts)
  return s ? { name, kind: put.put, facts, where: put.where, size: s.size, middle: s.middle, hollow: f.hollow(facts), hidden, blocks: isObstacle(facts) && s.size[1] > 0.25 } : null
}
/** What is bound the most comes first: doorways, points, corners, walls, what refers to others, and last what can be anywhere. */
const rank = (w: WhereFacts): number => w.fills !== undefined ? 0 : w.at !== undefined ? (typeof w.at === "string" ? 2 : 1) : w.corner !== undefined ? 3 : w.on !== undefined ? 5 : w.against !== undefined ? (w.shift !== undefined ? 1 : 4) : w.next_to !== undefined ? 6 : 7

/** `hidden` are the things that do not show at first. They take no room, so that several of them can be at one point. */
export function fill(place: PlaceFacts, level: Layout, kinds: KindsFacts, host: Asked, hidden: ReadonlySet<string> = new Set()): Filled {
  const things = place.things, refused: Refusal[] = []
  const at = (n: string): string => `things.${n}`
  const patrols = Object.keys(things).flatMap(n => (things[n]!.where.patrol ?? []).map(s => [s, n] as const))
  const sizes: Sizes = { whole: {}, hollow: {} }

  // Each put by itself: its names, its kind, and relations that go together.
  const scenery = new Scenery(host.open, host.cells())
  const items: Record<string, Item> = {}, first = new Filler(level, kinds, host, scenery, sizes, patrols, null, hidden)
  // What goes into a refused area waits for that one, and so does what goes on or beside it.
  const gone = refusedAreas(level), waits = new Set<string>()
  for (let before = -1; gone.length && before < waits.size;) {
    before = waits.size
    for (const name in things) {
      const w = things[name]!.where
      if ([w.in, w.at, w.next_to, w.fills].some(x => typeof x === "string" && gone.includes(x.split(".")[0]!)) || [w.on, w.next_to].some(x => x !== undefined && waits.has(x))) waits.add(name)
    }
  }
  for (const name in things) {
    if (waits.has(name)) continue
    const { put: kind, where: w } = things[name]!, wrong = misnamed(name, kind, w, level, things, at(name))
    if (Object.hasOwn(level.areas, name)) wrong.push(new Refusal(`both a thing and an area are called ${name}`, { at: at(name), example: written(`the_${name}`, kind, w) }))
    if (!kinds[kind]) wrong.push(unknown("kind", kind, Object.keys(kinds), { at: at(name) }))
    const item = wrong.length ? null : itemOf(first, name, things[name]!, hidden.has(name))
    if (!item && !wrong.length) wrong.push(new Refusal(`${kind} has the model ${kinds[kind]!.model}, whose size is not known`, { at: at(name) }))
    for (const k in ALONE) if (w[k as keyof WhereFacts] !== undefined) {
      const bad = ALONE[k]!.filter(o => w[o] !== undefined && !(k === "on" && o === "height"))
      if (bad.length) { const kept = Object.fromEntries(Object.entries(w).filter(([o]) => !(bad as string[]).includes(o))); wrong.push(new Refusal(`${k} already says where ${name} is, so ${bad.join(" and ")} can't be told too`, { at: at(name), example: written(name, kind, kept) })) }
      break
    }
    const named = w.in !== undefined && level.areas[w.in] ? w.in : null, inner = named && typeof w.at === "string" ? level.spots[w.at] : named && w.at ? w.at as V3 : null
    if (named && inner && !isIn(level, [inner[0], inner[1] + 0.05, inner[2]], named)) wrong.push(new Refusal(`${name} is told to be in ${named} and at ${JSON.stringify(w.at)}, which is not in ${named}`, { at: at(name), example: written(name, kind, { in: named }) }))
    if (wrong.length) refused.push(...wrong)
    else items[name] = item!
  }

  // Circles: what is only placed after each other.
  const inCircle = new Set<string>()
  for (const name in items) {
    const seen: string[] = []
    const go = (n: string): boolean => {
      if (seen.includes(n)) return n === name
      seen.push(n)
      for (const d of needs(items[n]!.where, items, n)) if (go(d)) return true
      seen.pop()
      return false
    }
    if (inCircle.has(name) || !go(name)) continue
    for (const n of seen) inCircle.add(n)
    const told = seen.map((n, i) => `${n} is ${items[n]!.where.on === seen[(i + 1) % seen.length] ? "on" : "next to"} ${seen[(i + 1) % seen.length]}`)
    refused.push(new Refusal(`${told.join(", and ")}, so none of them has a place of its own`, { at: at(name), example: written(name, items[name]!.kind, { in: items[name]!.where.in ?? Object.keys(level.areas)[0]! }) }))
  }

  /** One way through all things, those in `early` first. */
  const run = (early: readonly string[]): { f: Filler; failed: string[]; left: string[] } => {
    const f = new Filler(level, kinds, host, scenery, sizes, patrols, null, hidden), failed: string[] = [], waiting = new Set(Object.keys(items).filter(n => !inCircle.has(n)))
    // What an early one needs is early too.
    const soon = new Set<string>()
    const hurry = (n: string): void => { if (!soon.has(n)) { soon.add(n); for (const d of needs(items[n]!.where, items, n)) hurry(d) } }
    for (const n of early) hurry(n)
    const size = (n: string): number => Math.round(items[n]!.size[0] * items[n]!.size[2] * 4)
    const order = [...waiting].sort((a, b) => Number(soon.has(b)) - Number(soon.has(a)) || rank(items[a]!.where) - rank(items[b]!.where) || size(b) - size(a) || (a < b ? -1 : 1))
    for (let moved = true; moved;) {
      moved = false
      for (const strict of [true, false]) {
        for (const n of order) {
          if (!waiting.has(n)) continue
          const t = items[n]!, w = t.where, before = needs(w, things, n)
          if (before.some(d => !f.placed[d])) continue
          // It is better to know what a front looks at, but two can look at each other.
          if (strict && typeof w.facing === "string" && waiting.has(w.facing)) continue
          waiting.delete(n)
          moved = true
          const got = f.find(t, w)
          if (got) f.add(got)
          else failed.push(n)
          break
        }
        if (moved) break
      }
    }
    return { f, failed, left: [...waiting] }
  }
  let best = run([])
  const early: string[] = []
  for (let i = 0; i < 3 && best.failed.length; i++) {
    const more = best.failed.filter(n => !early.includes(n))
    if (!more.length) break
    early.unshift(...more)
    const next = run(early)
    if (next.failed.length < best.failed.length) best = next
  }
  const f = best.f, asked = new Set<string>()
  for (const n of best.failed) {
    const w = items[n]!.where, { kind } = items[n]!
    f.find(items[n]!, w)
    // What a kind does not say is asked for once.
    if (f.lacks && asked.has(kind)) continue
    if (f.lacks) asked.add(kind)
    const r = explain(f, items[n]!, at(n)), hangs = best.left.filter(m => needs(items[m]!.where, things, m).includes(n))
    refused.push(hangs.length ? new Refusal(`${r.why} (${hangs.join(" and ")} ${hangs.length > 1 ? "wait" : "waits"} for it)`, r.more) : r)
  }

  // Who looks at something that came later turns to it now.
  for (const n in f.placed) {
    const p = f.placed[n]!, look = items[n]!.where.facing, a = p.area ? level.areas[p.area] : undefined
    if (typeof look !== "string" || !f.placed[look] || !a) continue
    const h = f.facing(look, a, p.block.at[0], p.block.at[2], null, !p.person)!
    if (Math.abs(wrap(h - p.heading)) < 0.01 || p.walled || p.on) continue
    const x = axes(p.block.at[0], p.block.at[2], h), m = items[n]!.middle, [ox, oz] = outward(x, -m[0], -m[2])
    f.placed[n] = { ...p, heading: h, turn: turned(h), at: [ox, p.at[1], oz], block: { ...p.block, turn: h }, front: p.front && ((): V3 => { const [fx, fz] = outward(x, 0, -p.block.half[2] - FRONT / 2); return [fx, p.front![1], fz] })() }
  }

  // Spots that something stands on now move beside it.
  const spots: Record<string, V3> = { ...level.spots }, doorSpots = new Set(level.doors.flatMap(d => d.spots))
  const solids = Object.values(f.placed).filter(o => isObstacle(kinds[o.kind]!)).map(o => ({ x: o.block.at[0], z: o.block.at[2], far: Math.hypot(o.block.half[0], o.block.half[2]) + BODY }))
  for (const s in spots) {
    const area = s.split(".")[0]!, p = spots[s]!
    if (!level.areas[area] || doorSpots.has(s)) continue
    let covered = false
    for (const o of solids) if (Math.abs(o.x - p[0]) < o.far && Math.abs(o.z - p[2]) < o.far) { covered = true; break }
    if (!covered) continue
    if (f.ground.isOpen(p[0], p[2])) continue
    let far = Infinity
    for (let i = -10; i <= 10; i++) for (let k = -10; k <= 10; k++) {
      const d = Math.hypot(i, k) * 0.2
      if (d >= far) continue
      const q: V3 = [p[0] + i * 0.2, p[1], p[2] + k * 0.2]
      if (f.ground.isOpen(q[0], q[2]) && isIn(level, [q[0], q[1] + 0.05, q[2]], area)) { far = d; spots[s] = q }
    }
  }

  // The player's way to all that has a use, and to everyone and where they go.
  const from = level.start.at
  const apart: [thing: string, what: string][] = []
  const reach = (n: string, to: V3, what: string): void => { if (host.way(from, to) === null) apart.push([n, what]) }
  if (host.open(from[0], from[2]) === null) refused.push(new Refusal(`nobody can stand at the start, ${level.start.spot ?? `[${from.join(", ")}]`}`, { at: "start", valid: Object.keys(level.areas).filter(a => { const p = level.spots[a]!; return host.open(p[0], p[2]) !== null }) }))
  else {
    const asked = new Set<string>()
    for (const n in f.placed) {
      const p = f.placed[n]!
      if (p.person) reach(n, p.at, n)
      else if (p.front && kinds[p.kind]!.use) reach(n, p.front, n)
      for (const s of items[n]!.where.patrol ?? []) if (!asked.has(s)) { asked.add(s); if (spots[s]) reach(n, spots[s], s) }
    }
    if (apart.length) refused.push(new Refusal(`nobody can walk from the start, ${level.start.spot ?? "where it is"}, to ${apart.map(a => a[1]).join(", ")}${apart.map(([n]) => f.closedAt(f.placed[n]!.at[0], f.placed[n]!.at[2])).find(why => why) ?? ""}`, { at: at(apart[0]![0]) }))
  }

  // Which way the player looks: where they are told, or to the middle of where they are.
  const home = level.areas[level.start.area ?? Object.keys(level.areas)[0]!]!
  const look = level.start.facing ?? "middle"
  if (typeof look === "string" && look !== "middle" && look !== "wall" && !isSide(look) && !f.placed[look] && !level.spots[look] && !(look in things)) refused.push(unknown("thing, spot or direction", look, [...Object.keys(things), ...Object.keys(level.spots), ...SIDES, "middle"], { at: "start" }))
  return { things: Object.fromEntries(Object.keys(things).filter(n => f.placed[n]).map(n => [n, f.placed[n]!])), start: { at: from, heading: f.facing(look, home, from[0], from[2], null, false) ?? 0 }, spots, refused }
}

/**
 * A place for one more thing while a place runs, or a refusal: for `put` and `goTo`, and for the question whether something
 * fits. `there` are the things as they are now, and `number` tells how the engine counts a thing, or -1.
 */
export function settle(level: Layout, there: Readonly<Record<string, Placed>>, kinds: KindsFacts, host: Asked, name: string, put: PutFacts, number: (name: string) => number): Placed | Refusal {
  const f = new Filler(level, kinds, host, new Scenery(host.open, host.cells()), { whole: {}, hollow: {} }, [], number), wrong = misnamed(name, put.put, put.where, level, there, name)
  if (!kinds[put.put]) wrong.push(unknown("kind", put.put, Object.keys(kinds), { at: name }))
  if (wrong.length) return wrong[0]!
  for (const n in there) if (n !== name) f.add(there[n]!)
  const t = itemOf(f, name, put)
  if (!t) return new Refusal(`the size of ${put.put} is not known`, { at: name })
  return f.find(t, put.where, true) ?? explain(f, t, name)
}
