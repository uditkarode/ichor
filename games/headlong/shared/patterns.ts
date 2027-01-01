import type { Kind } from "./cars.js"
export type Cue = [number, number]
export type Entry = [number, number, Kind, Cue?]
export type Pattern = { n: string; at: number; rest?: number; flip?: number; c: Entry[] }
type Pull = {
  say: string
  look: number
  boost: number
  drag?: number
  f: (t: number, ds: number) => number
  sway?: (t: number) => number
  kick?: (t: number) => boolean
}
// Hand-made traffic. Each car is [lane, t, type, cue?] where t = seconds after the pattern starts that you
// draw level with it. Lanes: 0 and 1 are oncoming, 2 and 3 go your way. cue = [newLane, seconds before you arrive].
// flip swaps the two lanes on each side, so a pattern can be learned without being memorised by position.
export const VA = 4.5,
  VB = 11 // everyone on your side does VA, so their formation is rigid; oncoming cars steer VB to arrive on time
export const PATTERNS: Pattern[] = [
  { n: "Lure", at: 0, rest: 1, flip: 1, c: [[2, 0, "sport"]] },
  {
    n: "Pair",
    at: 0,
    rest: 1,
    flip: 1,
    c: [
      [2, 0, "sedan"],
      [1, 0.9, "suv"],
    ],
  },
  {
    n: "Zigzag",
    at: 0,
    flip: 1,
    c: [
      [2, 0, "taxi"],
      [3, 1.9, "taxi"],
      [2, 3.8, "taxi"],
      [1, 1.9, "sedan"],
    ],
  },
  {
    n: "Cut-in",
    at: 0,
    flip: 1,
    c: [
      [3, 0, "taxi", [2, 1.5]],
      [1, 0.3, "sedan"],
      [0, 1.4, "suv"],
    ],
  },
  {
    n: "Squeeze",
    at: 150,
    c: [
      [2, 0, "sedan"],
      [3, 0.1, "van"],
      [0, 0.1, "suv"],
      [1, 2.1, "sedan"],
    ],
  },
  {
    n: "Staircase",
    at: 300,
    c: [
      [3, 0, "sedan"],
      [2, 1.4, "suv"],
      [1, 2.9, "taxi"],
      [0, 3.9, "sedan"],
    ],
  },
  {
    n: "Chicane",
    at: 600,
    c: [
      [2, 0, "van"],
      [3, 0.2, "sedan"],
      [1, 2.3, "suv"],
      [0, 2.4, "sedan"],
      [2, 4.6, "suv"],
      [3, 4.6, "taxi"],
    ],
  },
  {
    n: "Race",
    at: 600,
    flip: 1,
    c: [
      [1, 0, "sport"],
      [1, 0.8, "sport"],
      [1, 1.6, "sport"],
      [2, 0.8, "bus"],
      [3, 3.0, "sedan"],
    ],
  },
  {
    n: "Tailback",
    at: 800,
    flip: 1,
    c: [
      [2, 0, "sedan"],
      [2, 1.2, "suv"],
      [2, 2.4, "van"],
      [3, 1.2, "taxi", [2, 2.0]],
      [1, 0.2, "sedan"],
      [1, 2.6, "suv"],
    ],
  },
  {
    n: "Bus wall",
    at: 1100,
    c: [
      [2, 0, "bus"],
      [3, 0.3, "bus"],
      [0, 0.2, "bus"],
      [1, 3.0, "sedan"],
      [0, 3.1, "taxi"],
    ],
  },
  {
    n: "Slalom",
    at: 1200,
    c: [
      [2, 0, "suv"],
      [1, 1.0, "taxi"],
      [3, 2.5, "sedan"],
      [0, 2.4, "suv"],
      [2, 4.8, "sport"],
      [1, 5.0, "sedan"],
    ],
  },
  {
    n: "Ambush",
    at: 1500,
    flip: 1,
    c: [
      [2, 0, "bus"],
      [2, 3.0, "sport", [3, 1.9]],
      [1, 0.2, "suv"],
      [1, 4.2, "van"],
    ],
  },
  {
    n: "Needle",
    at: 1800,
    c: [
      [0, 0, "sedan"],
      [1, 0, "taxi"],
      [2, 0, "sedan"],
      [3, 0, "suv"],
    ],
  },
  {
    n: "Gauntlet",
    at: 2100,
    c: [
      [2, 0, "taxi"],
      [3, 0.1, "sedan"],
      [1, 1.9, "taxi"],
      [0, 2.0, "bus"],
      [3, 3.6, "van"],
      [2, 5.0, "bus"],
      [1, 5.2, "sport"],
    ],
  },
]
// Chooses what comes next: new ideas soon after they unlock, no repeats, and a breather every fourth.
export function next(
  dist: number,
  director: { k: number; last: string[]; seen: Record<string, boolean> },
  roll: () => number,
) {
  const list = PATTERNS.filter((p) => p.at <= dist && !director.last.includes(p.n))
  const rest = ++director.k % 4 === 1
  const pool = list.filter((p) => !!p.rest === rest)
  const options = pool.length ? pool : list
  let p = options.filter((p) => !director.seen[p.n]).pop()
  if (!p) {
    let x = roll() * options.reduce((a, b) => a + 1 + b.at / 900, 0)
    p = options.find((q) => (x -= 1 + q.at / 900) <= 0) ?? options[0]!
  }
  director.seen[p.n] = true
  director.last = [...director.last, p.n].slice(-2)
  return p
}
// How each car pulls. f: sideways force, drag: extra speed while it has you, boost: slingshot bonus, look: thread style
const TAU = Math.PI * 2
export const PULLS: Record<Kind, Pull> = {
  sedan: { say: "Sedan: steady", look: 0, boost: 1, f: () => 1 },
  taxi: {
    say: "Taxi: jerky",
    look: 1,
    boost: 1.1,
    f: (t) => {
      const p = (t / 0.85) % 1
      return p < 0.26 ? 2.1 : 0.35
    },
    kick: (t) => (t / 0.85) % 1 < 0.26,
  },
  bus: { say: "Bus: heavy", look: 2, boost: 1.5, f: (t) => 0.5 + Math.min(1, t / 1.3) * 0.75 },
  sport: { say: "Sports car: fast", look: 3, boost: 1.25, drag: 5.5, f: () => 0.8 },
  suv: { say: "SUV: sways", look: 4, boost: 1.1, f: () => 0.85, sway: (t) => Math.sin((t * TAU) / 1.5) * 7 },
  van: { say: "Van: grabs late", look: 5, boost: 1.2, f: (_t, ds) => (ds > 17 ? 0.3 : 1.3) },
}
