import type { World } from "ichor"
import type { Entry } from "./patterns.js"
import { VA, VB, PATTERNS, next } from "./patterns.js"
import { STAGE, lerp, smooth, damp, clamp, roll } from "./road.js"
import { CAR, fleet } from "./cars.js"
import { award, crash, clip, pop } from "./events.js"
import { sound } from "./audio.js"
import type { Ride, Car } from "./state.js"

const LANES = [-4.85, -1.72, 1.72, 4.85]
type Group = Ride["patterns"][number]
function put(g: Ride, p: Group | null, [lane, t, k, cue]: Entry, s: number, v: number) {
  const swap = (n: number) => (p?.flip ? n ^ 1 : n)
  const li = swap(lane),
    x = LANES[li]! + (roll(g) - 0.5) * 0.28
  const c: Car = {
    id: ++g.serial,
    k,
    T: CAR[k],
    li,
    tl: li,
    nt: li,
    x,
    x0: x,
    s,
    d: li < 2 ? -1 : 1,
    v,
    v0: v,
    seed: roll(g),
    spin: 0,
    yaw: 0,
    blink: 0,
    brake: 0,
    lt: p ? 99 : 6,
    done: false,
    hit: false,
    honk: false,
    pat: p?.id ?? 0,
    t,
    cue: cue ? [swap(cue[0]), cue[1]] : null,
    bt: 0,
    p: 0,
    min: 9,
    on: 0,
    slung: false,
  }
  if (k !== "taxi") roll(g)
  g.cars.push(c)
}
function direct(g: Ride, dt: number) {
  g.tail += VA * dt
  for (const p of g.patterns) p.s += VA * dt
  while (g.tail < g.S + 350) {
    const d = Math.max(0, g.dist + (g.tail - g.S) * 1.5),
      heat = clamp(d / 2400)
    const close = 12 + 9 * (1 - Math.exp(-d / 2000)) - VA
    const def = next(d, g.director, () => roll(g))
    const p = {
      index: PATTERNS.indexOf(def),
      id: ++g.serial,
      s: g.tail,
      flip: !!def.flip && roll(g) > 0.5,
      on: false,
      hit: false,
    }
    g.patterns.push(p)
    for (const q of def.c) if (q[0] > 1) put(g, p, q, p.s + q[1] * close, VA)
    const end = Math.max(...def.c.map((q) => q[1]))
    g.tail += (end + lerp(3.1, 1.55, heat) * (d % STAGE > STAGE - 170 ? 0.7 : 1)) * close
  }
  g.patterns = g.patterns.filter((p) => {
    const tt = (p.s - g.S) / Math.max(3, g.speed - VA)
    const def = PATTERNS[p.index]!
    if (!p.on && tt * (g.speed + VB) < 375) {
      p.on = true
      for (const q of def.c) if (q[0] < 2) put(g, p, q, g.S + (g.speed + VB) * Math.max(3, tt + q[1]), VB)
    }
    let done = p.on
    for (const c of g.cars)
      if (c.pat === p.id) {
        if (c.hit) p.hit = true
        if (c.s >= g.S - 3) done = false
        const m = tt + c.t
        if (c.d < 0 && c.s > g.S && m > 0.7) c.v0 = clamp((c.s - g.S) / m - g.speed, 7, 16)
      }
    if (!done) return true
    g.pats++
    if (!def.rest && !p.hit) {
      const pts = 100 + Math.round(def.at / 100) * 20
      g.score += pts
      if (!g.noticeT) pop(g, def.n, pts)
    }
    return false
  })
}
export function traffic(g: Ride, dt: number) {
  const cars = g.cars,
    X = g.crossing
  if (g.mode === "ride") direct(g, dt)
  else if (g.mode === "menu" || g.mode === "how") {
    for (let lane = 0; lane < 4; lane++) {
      let far = g.S - 12 + roll(g) * 27
      for (const c of cars) if (c.li === lane) far = Math.max(far, c.s + 40)
      while (far < g.S + 310) {
        const k = fleet[Math.floor(roll(g) * 6)]!
        put(g, null, [lane, 0, k], far, lane > 1 ? 6.5 : 10.5)
        far += 36 + roll(g) * 42
      }
    }
  }
  for (const c of cars) {
    let want = c.v0
    for (const o of cars)
      if (o !== c && !(c.pat && o.pat && (c.d > 0 || o.pat === c.pat)) && (o.li === c.li || o.tl === c.li)) {
        const g = (o.s - c.s) * c.d - o.T.hl - c.T.hl
        if (g > -2 && g < 16) want = Math.min(want, Math.max(0, o.v * clamp((g - 2.5) / 9, 0, 1.05)))
      }
    if (X) {
      const sl = (X.J - 13.8 * c.d - c.s) * c.d - c.T.hl
      if (sl > -1 && sl < 18 && X.x * X.dir < 13) want = Math.min(want, c.v0 * clamp((sl - 0.3) / 13, 0, 1))
    }
    c.brake = damp(c.brake, want < c.v - 0.5 ? 1 : 0, 8, dt)
    c.v = damp(c.v, want, want < c.v ? 3 : 1, dt)
    c.s += c.v * c.d * dt
    c.spin -= (c.v * dt) / c.T.w[2]
    // lane changes: same-direction only, always signalled
    if (c.d > 0 && (c.pat || c.k !== "bus")) {
      if (c.pat) {
        if (c.cue && !c.blink && (c.s - g.S) / Math.max(2, g.speed - c.v) < c.cue[1] + 0.8) {
          c.nt = c.cue[0]
          c.blink = c.nt === 3 ? 1 : -1
          c.bt = 0.8
          c.cue = null
        }
      } else c.lt -= dt
      if (c.lt < 0 && c.tl === c.li && !c.blink && c.s - g.S > 28 && c.s - g.S < 150) {
        const t = c.li === 2 ? 3 : 2
        if (!cars.some((o) => o !== c && (o.li === t || o.tl === t) && Math.abs(o.s - c.s) < 13)) {
          c.blink = t === 3 ? 1 : -1
          c.bt = 1.3
          c.nt = t
        }
        c.lt = 7 + roll(g) * 9 - clamp(g.dist / 2700) * 4
      }
      if (c.blink && c.tl === c.li) {
        c.bt -= dt
        if (c.bt < 0) {
          c.tl = c.nt
          c.p = 0
          c.x0 = c.x
        }
      }
      if (c.tl !== c.li) {
        c.p += dt / 1.5
        const e = smooth(Math.min(1, c.p)),
          nx = LANES[c.tl]!
        c.x = lerp(c.x0, nx, e)
        c.yaw = -Math.sin(Math.min(1, c.p) * Math.PI) * 0.13 * Math.sign(nx - c.x0)
        if (c.p >= 1) {
          c.li = c.tl
          c.blink = 0
          c.yaw = 0
        }
      }
    }
  }
  g.cars = cars.filter((c) => c.s > g.S - 26 && c.s < g.S + 430)
}
export function hazards(world: World, dt: number) {
  const g = world.state,
    J = Math.ceil(g.S / 180) * 180
  if (g.mode !== "ride") return
  if (!g.crossing && J !== g.lastJ && J - g.S < 118 && g.dist > 420) {
    g.lastJ = J
    const tJ = (J - g.S) / g.speed
    const busy = g.patterns.some((p) => {
      const tt = (p.s - g.S) / Math.max(3, g.speed - VA)
      return PATTERNS[p.index]!.c.some((q) => Math.abs(tt + q[1] - tJ) < (q[2] === "bus" ? 1.3 : 0.85))
    })
    if (!busy && roll(g) < 0.8) {
      const dir = roll(g) > 0.5 ? 1 : -1,
        v = 8.5 + roll(g) * 2.5
      const k = (["sedan", "suv", "van", "sport", "taxi"] as const)[Math.floor(roll(g) * 5)]!
      g.crossing = {
        J,
        dir,
        v,
        k,
        x: clamp(g.x * 0.5 + (roll(g) > 0.5 ? 1 : -1) * (2.2 + roll(g) * 2.4), -6, 6) - dir * v * tJ,
        honk: false,
        gap: 99,
        done: false,
      }
    }
  }
  const X = g.crossing
  if (X) {
    X.x += X.v * X.dir * dt
    const ds = X.J - g.S,
      T = CAR[X.k]
    if (!X.honk && ds < 42) {
      X.honk = true
      sound(world, "hl_horn")
    }
    if (Math.abs(ds) < T.hw + 0.82) {
      const gap = Math.abs(X.x - g.x) - T.hl - 0.3
      if (gap < 0) {
        crash(world, X.k, Math.sign(g.x - X.x) || 1)
        return
      }
      X.gap = Math.min(X.gap, gap)
    }
    if (ds < -3 && !X.done) {
      X.done = true
      if (X.gap < 2.6) award(world, "Threaded", 300, 20, true)
    }
    if (X.x * X.dir > 75 || ds < -25) g.crossing = null
  }
  for (const p of g.parked) {
    const ds = p.s - g.S
    if (ds < -12 || ds > 70) continue
    if (g.dist > 90 && p.r < 0.26 + clamp(g.dist / 2700) * 0.3 && !p.cue && ds < 8 + g.speed * 1.15 && ds > 6) p.cue = 0.0001
    if (!p.cue) continue
    p.cue += dt
    p.open = smooth(clamp((p.cue - 0.12) / 0.38))
    if (!p.hit && p.open > 0.5 && Math.abs(ds + 0.25 * p.sd) < 0.95 && Math.abs(g.x) + 0.3 > 7.72 - CAR[p.k].hw - 1) {
      p.hit = true
      clip(world, "door", -p.sd)
    }
  }
}
