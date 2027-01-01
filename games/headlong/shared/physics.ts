import type { World } from "ichor"
import type { Car, Ride } from "./state.js"
import { PULLS } from "./patterns.js"
import { clamp, damp, smooth, roadK, rain } from "./road.js"
import { WANTS } from "./words.js"
import { sound, big } from "./audio.js"
import { sling, award, crash, clip } from "./events.js"

function want4(g: Ride, c: Car) {
  const gap = c.s - g.S - c.T.hl
  if (gap < 1 || gap > 54 || c.slung) return 1e9
  return (
    (gap / (g.speed - c.v * c.d + 0.1)) * 11 + Math.abs(c.x - g.x) * 2.4 - (g.lock === c.id ? 7 : 0) - (c.k === "bus" ? 4 : 0)
  )
}

export function ride(world: World, dt: number, rdt: number, steer: number, brake: boolean) {
  const g = world.state,
    cars = g.cars
  g.t += dt
  g.steer = damp(g.steer, steer, 11, rdt)
  let target = cars.find((c) => c.id === g.lock) ?? null
  let forced = cars.find((c) => c.id === g.forced) ?? null
  let other: Car | null = null
  g.boost = Math.max(0, g.boost - dt * (0.5 + g.boost * 0.24))
  g.cool = Math.max(0, g.cool - dt)
  g.snap = Math.max(0, g.snap - dt * 3.2)
  const cruise = 10.5 + 9 * (1 - Math.exp(-g.dist / 2000)) + g.boost + g.drag
  g.speed = damp(g.speed, brake ? cruise * 0.52 : cruise, brake ? 2.2 : g.boost > 1 ? 3.5 : 0.9, dt)
  g.top = Math.max(g.top, g.speed)
  g.braking = damp(g.braking || 0, brake ? 1 : 0, 9, dt)
  // the bike picks a car
  g.free = Math.max(0, g.free - dt)
  let bestC: Car | null = null,
    bv = 1e9
  other = null
  if (g.free <= 0 && g.cool <= 0) {
    let nv = 1e9
    for (const c of cars) {
      const v = want4(g, c)
      if (v < bv) {
        if (bestC) {
          nv = bv
          other = bestC
        }
        bv = v
        bestC = c
      } else if (v < nv) {
        nv = v
        other = c
      }
    }
    if (forced && want4(g, forced) < 1e8 && bestC !== forced) {
      other = bestC
      bestC = forced
    } else if (!forced || want4(g, forced) > 1e8) forced = null
    if (other && other.s - g.S < 9) other = null
  }
  if (bestC !== target) {
    target = bestC
    g.lockT = 0
    if (bestC) {
      const w = WANTS[bestC.k]
      g.msg = w[(bestC.seed * w.length) | 0]!
      g.msgT = 1.6
    }
  }
  let force = 0
  if (target) {
    const c = target,
      ds = c.s - g.S - c.T.hl,
      dx = c.x - g.x,
      prox = smooth(clamp(1 - ds / 54, 0, 1)),
      heat = clamp(g.dist / 2800, 0, 1)
    g.pullTo = 0.35 + 0.65 * prox
    const K = PULLS[c.k]
    g.lockT += dt
    force =
      Math.sign(dx) * smooth(clamp(Math.abs(dx) / 0.9, 0, 1)) * (7 + 8 * heat + 7 * prox) * K.f(g.lockT, ds) +
      (K.sway ? K.sway(g.lockT) * (0.35 + prox) : 0)
    if (!K.kick) force = clamp(force, -19, 19)
    /* full steering is worth about 40, so you can always win the argument */ if (K.kick && K.kick(g.lockT) && !g.kicked)
      g.shake = Math.max(g.shake, 0.22 * prox)
    g.kicked = K.kick?.(g.lockT) ?? false
    g.drag = damp(g.drag, (K.drag || 0) * (0.4 + 0.6 * prox), 2.5, dt)
  } else {
    g.pullTo = 0
    g.drag = damp(g.drag, 0, 1.5, dt)
  }
  g.pull = damp(g.pull, g.pullTo, 7, dt)
  g.force = damp(g.force || 0, force, 9, dt)
  const wob = Math.sin(g.t * 2.1) * 0.35 + Math.sin(g.t * 3.7 + 1) * 0.2
  g.vx +=
    ((g.steer * 7.6 - g.vx) * (5.2 - 2.0 * (rain(g.light) || 0)) + g.force + wob - roadK(g.S) * g.speed * g.speed * 0.55) * dt
  g.x += g.vx * dt
  const E = 5.95
  if (Math.abs(g.x) > E) {
    const sgn = Math.sign(g.x)
    g.x = sgn * E
    if (g.vx * sgn > 0) g.vx *= -0.15
    g.shake = Math.max(g.shake, 0.12)
    g.edge = true
  } else g.edge = false
  g.S += g.speed * dt
  g.dist = g.S - g.s0
  g.score += g.speed * dt * (1 + g.chain * 0.25)
  g.scr = Math.max(0, g.scr - dt)
  if (g.chain) {
    g.chainT -= dt
    if (g.chainT <= 0) {
      g.chain = 0
    }
  }
  g.lock = target?.id ?? -1
  g.other = other?.id ?? -1
  g.forced = forced?.id ?? -1
  // the slingshot: let it reel you in, then leave the collision line as late as you dare
  g.hot = 0
  if (target) {
    const c = target,
      ds = c.s - g.S - c.T.hl - 0.82,
      gap = Math.abs(c.x - g.x) - c.T.hw - 0.3,
      tti = ds / Math.max(2, g.speed - c.v * c.d)
    if (gap < 0 && ds > 0) {
      c.on = g.t
      g.hot = clamp(1 - (tti - 0.25) / 1.5, 0, 1)
      g.tti = tti
    } else if (ds > 0 && c.on && g.t - c.on < 0.12 && !c.slung && tti < 1.15) sling(world, c, tti)
  }
  // contact + near misses
  const hw = 0.3,
    hl = 0.82
  for (const c of cars) {
    const ds = c.s - g.S,
      L = c.T.hl + hl,
      gap = Math.abs(c.x - g.x) - c.T.hw - hw
    if (!c.honk && ds > 0 && ds < 30 && gap < 0.1 && c.d < 0 && c.seed > 0.35) {
      c.honk = true
      sound(world, big(c.k) ? "hl_bushorn" : "hl_horn")
    }
    if (Math.abs(ds) < L) {
      c.min = Math.min(c.min ?? 9, gap)
      if (gap < 0 && c.slung && gap > -0.3) {
        g.x = c.x + (Math.sign(g.x - c.x) || 1) * (c.T.hw + hw + 0.01)
        g.vx = Math.sign(g.x - c.x) * 3
      } /* a clean break never punishes a touch of paint */ else if (gap < 0) {
        const nose = ds > c.T.hl - 0.5
        if (nose && gap < -0.24) {
          c.v *= 0.25
          c.v0 = 0
          c.brake = 1
          crash(world, c.k, Math.sign(g.x - c.x) || 1)
          return
        } // a clip: survivable once
        const sd = Math.sign(g.x - c.x) || 1
        if (!c.hit) {
          c.hit = true
          if (clip(world, c.k, sd)) return
        }
        g.x = c.x + sd * (c.T.hw + hw + 0.03)
        g.vx = sd * 3.4
      }
    }
    if (!c.done && ds < 0 && -ds > c.T.hl * 0.2) {
      c.done = true
      const m = c.min ?? 9,
        pan = clamp((c.x - g.x) * 0.4, -1, 1)
      sound(world, big(c.k) ? "hl_buspass" : "hl_pass", clamp(1.3 - gap * 0.22, 0.15, 1), pan)
      if (!c.hit && !c.slung && m < 0.7 && m >= 0) {
        const hair = m < 0.3,
          base = (hair ? 120 : 50) * (c.k === "bus" ? 1.6 : 1) * (c.d < 0 ? 1.3 : 1)
        award(world, hair ? "Hairline" : "Close call", base, hair ? 8 : 4, false)
      }
    }
  }
}
