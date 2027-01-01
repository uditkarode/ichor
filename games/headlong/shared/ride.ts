import { storage, graphics } from "ichor"
import type { Event, World } from "ichor"
import { fresh } from "./state.js"
import { upscaling } from "./quality.js"
import { flick, bell, pop } from "./events.js"
import { sound } from "./audio.js"
import { traffic, hazards } from "./traffic.js"
import { clamp, roadK, damp, STAGE } from "./road.js"
import { ride } from "./physics.js"
import { CALM } from "./words.js"

function start(world: World, menu = false) {
  const g = world.state,
    { best, tier, clock, S, seed } = g
  Object.assign(g, fresh(g.city), { best, tier, clock, S, s0: S, seed, tail: S + 46 })
  if (!menu) Object.assign(g, { mode: "ride", x: 3.28, speed: 9, free: 3.5, msg: "let’s ride", msgT: 2.4, fov: 74 })
}
export function menuOptions(g: World["state"]) {
  const fullscreen = graphics.full_screen ? 5 : 6
  switch (g.mode) {
    case "how":
      return [11]
    case "over":
      return [10, 9]
    case "pause":
      return [7, 8, 9, fullscreen]
    default:
      return [0, 1, 4 - g.tier, fullscreen]
  }
}
export function choose(world: World, index: number) {
  if (index === 0 || index === 10) {
    start(world)
    return
  }
  const action = [
    "",
    "help",
    "quality",
    "quality",
    "quality",
    "fullscreen",
    "fullscreen",
    "menu",
    "retry",
    "home",
    "",
    "menu",
  ][index]
  if (action) press(world, action)
}
export function press(world: World, key: string) {
  const g = world.state,
    m = g.mode
  if (m !== "ride" && m !== "crash") {
    const options = menuOptions(g)
    const dir = key === "north" || key === "west" ? -1 : key === "slow" || key === "east" ? 1 : 0
    if (dir) {
      g.selection = (g.selection + dir + options.length) % options.length
      sound(world, "hl_blip")
      return
    }
    if (key === "ring" || key === "start") {
      choose(world, options[g.selection] ?? options[0]!)
      return
    }
  }
  if (key === "fullscreen") {
    graphics.full_screen = !graphics.full_screen
    storage.write("fullscreen", graphics.full_screen)
    sound(world, "hl_blip")
    return
  }
  if (key === "quality") {
    g.tier = (g.tier + 1) % upscaling.length
    graphics.upscaling = upscaling[g.tier]!
    storage.write("quality", g.tier)
    sound(world, "hl_blip")
    return
  }
  if (key === "home" && m !== "ride") {
    start(world, true)
    return
  }
  if (key === "help" && m === "menu") {
    g.mode = "how"
    g.selection = 0
    return
  }
  if (key === "menu") {
    g.selection = 0
    if (m === "ride") {
      g.mode = "pause"
      g.hold = -1
    } else if (m === "pause") {
      g.mode = "ride"
      g.slow = 0.05
      g.slowT = 0.7
    } else if (m === "how") g.mode = "menu"
    else if (m === "over") start(world, true)
    return
  }
  if (key === "retry" && (m === "over" || m === "pause")) {
    start(world)
    return
  }
  if (key !== "ring" && key !== "start") return
  if (m === "ride" && key === "ring") {
    if (g.nerve >= 100) g.hold = 0
    else flick(world)
  }
}
function step(world: World, rdt: number, steer: number, brake: boolean, ring: boolean) {
  const g = world.state
  if (g.mode === "pause" || g.mode === "over") return
  if (g.hold >= 0) {
    g.hold += rdt
    if (g.hold >= 0.42) {
      g.hold = -1
      bell(world)
    } else if (!ring) {
      g.hold = -1
      flick(world)
    }
  }
  for (const name of ["noticeT", "cut", "actT", "slowT", "denied"] as const) g[name] = Math.max(0, g[name] - rdt)
  const sl = g.mode === "crash" ? (g.crashT < 0.1 ? 0.14 : 0.85) : g.slowT > 0 ? 0.38 : g.hot > 0 && g.tti < 0.75 ? 0.58 : 1
  g.slow = damp(g.slow, sl, g.mode === "crash" ? 30 : 16, rdt)
  const dt = rdt * g.slow
  g.clock += dt
  g.wave += dt
  if (g.mode === "ride") ride(world, dt, rdt, steer, brake)
  else if (g.mode === "crash") {
    g.crashT += dt
    g.cv = damp(g.cv, 0, 1.5, dt)
    g.S += g.cv * dt
    g.pull = damp(g.pull, 0, 6, dt)
    g.speed = g.cv
    if (g.crashT > 1.75) {
      g.mode = "over"
      g.resultsAt = world.time
      sound(world, "hl_stamp")
    }
  } else g.S += 8.5 * dt
  traffic(g, dt)
  hazards(world, dt)
  const q = g.dist / STAGE,
    i = Math.floor(q)
  g.light = i + clamp((q - i - 0.72) / 0.28)
  const ai = Math.floor(g.light + 0.5)
  if (g.mode === "ride" && ai !== g.act) {
    g.act = ai
    g.actT = 3.7
    g.letter = g.S + (ai ? 62 : 38)
    if (ai) {
      sound(world, "hl_act")
      g.score += 1000 * ai
      pop(g, "Stage clear", 1000 * ai)
    }
  }
  const j = Math.ceil((g.S - 360) / 540) * 540 + 360
  if (j !== g.trainS) {
    g.trainS = j
    g.trainX = -190
  }
  if (j - g.S < 150) g.trainX += dt * 19
  g.trainNear = g.trainX < 170 ? clamp(1 - (j - g.S) / 110) : 0
  g.bob += dt * g.speed * 0.55
  g.shake = damp(g.shake, 0, 4.5, rdt)
  g.lean = damp(
    g.lean,
    g.mode === "ride" ? clamp(-g.vx * 0.046 - roadK(g.S) * g.speed * g.speed * 0.03, -0.36, 0.36) : 0,
    9,
    dt,
  )
  g.bar = damp(g.bar, clamp(-g.steer * 0.16 - g.force * 0.0085, -0.32, 0.32), 14, dt)
  g.fov = damp(
    g.fov,
    g.mode === "menu" || g.mode === "how" ? 52 : 72 + clamp((g.speed - 11) / 14) * 13 - (g.slow < 0.8 ? 5 : 0),
    4,
    rdt,
  )
  g.msgT -= dt
  if (g.msgT < 0 && g.mode === "ride" && g.lock < 0) {
    g.msg = CALM[Math.floor(g.clock) % CALM.length]!
    g.msgT = 3
  }
  g.hurt = damp(g.hurt, g.scr > 0 ? 0.28 : 0, 3, rdt)
  g.flash = damp(g.flash, 0, 7, rdt)
  g.shown = g.score - g.shown < 2 ? g.score : damp(g.shown, g.score, 12, rdt)
}
export function update({ world, player }: Event) {
  const g = world.state,
    was = g.mode
  if (graphics.rejectedUpscaling === upscaling[g.tier]) {
    // Keep the saved preference for the next launch if the GPU ran out of room.
    g.tier = Math.max(
      0,
      upscaling.findIndex((mode) => mode === graphics.upscaling),
    )
    graphics.upscaling = upscaling[g.tier]!
  }
  const steer = clamp((player.isDown("east") ? 1 : 0) - (player.isDown("west") ? 1 : 0) + player.stick.x, -1, 1)
  const n = Math.max(1, Math.ceil(world.dt * 30))
  for (let i = 0; i < n; i++)
    step(world, world.dt / n, steer, player.isDown("slow") || player.stick.y < -0.55, player.isDown("ring"))
  if (was === "ride" && g.mode === "crash") player.rumble(0.85, 0.32)
  else if (g.snap > 0.95) player.rumble(0.4, 0.09)
}
