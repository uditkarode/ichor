import { CAR } from "./cars.js"
import type { Kind } from "./cars.js"
import type { Cue } from "./patterns.js"
import type { City } from "./city.js"

export type Car = {
  k: Kind
  T: (typeof CAR)[Kind]
  id: number
  pat: number
  li: number
  tl: number
  nt: number
  d: number
  s: number
  x: number
  x0: number
  v: number
  v0: number
  seed: number
  t: number
  cue: Cue | null
  blink: number
  bt: number
  p: number
  yaw: number
  spin: number
  brake: number
  hit: boolean
  honk: boolean
  done: boolean
  slung: boolean
  on: number
  min: number
  lt: number
}
export type Crossing = { J: number; dir: number; v: number; k: Kind; x: number; gap: number; honk: boolean; done: boolean }
export type Parked = { s: number; sd: number; x: number; k: Kind; r: number; cue: number; open: number; hit: boolean }
type Formation = { index: number; id: number; s: number; flip: boolean; on: boolean; hit: boolean }

export const fresh = (city: City = { origin: -999, parked: [], next: null }) => ({
  mode: "menu" as "menu" | "how" | "ride" | "pause" | "crash" | "over",
  musicVolume: -1,
  rhythm: 0,
  tier: 2,
  best: 0,
  newBest: false,
  selection: 0,
  S: 26,
  s0: 26,
  x: 0,
  vx: 0,
  speed: 8.5,
  dist: 0,
  score: 0,
  shown: 0,
  chain: 0,
  chainT: 0,
  nerve: 34,
  pull: 0,
  pullTo: 0,
  lock: -1,
  other: -1,
  forced: -1,
  free: 0,
  slow: 1,
  slowT: 0,
  lean: 0,
  bar: 0,
  shake: 0,
  hurt: 0,
  flash: 0,
  near: 0,
  hair: 0,
  maxChain: 0,
  scr: 0,
  t: 0,
  clock: 0,
  act: -1,
  light: 0,
  actT: 0,
  letter: 0,
  crashT: 0,
  resultsAt: 0,
  bob: 0,
  fov: 52,
  top: 0,
  cool: 0,
  boost: 0,
  snap: 0,
  hot: 0,
  slings: 0,
  hold: -1,
  drag: 0,
  lockT: 0,
  pats: 0,
  force: 0,
  kicked: false,
  tti: 10,
  braking: 0,
  edge: false,
  steer: 0,
  side: 1,
  cv: 0,
  by: "sedan" as Kind | "door",
  msg: "hello",
  msgT: 0,
  notice: "",
  points: 0,
  noticeT: 0,
  cut: 0,
  wave: 2,
  snapS: 0,
  snapX: 0,
  denied: 0,
  seed: 1009,
  serial: 0,
  cars: [] as Car[],
  patterns: [] as Formation[],
  tail: 0,
  director: { k: 0, last: [] as string[], seen: {} as Record<string, boolean> },
  crossing: null as Crossing | null,
  lastJ: 0,
  parked: [] as Parked[],
  city,
  trainS: -1,
  trainX: -190,
  trainNear: 0,
})
export type Ride = ReturnType<typeof fresh>
