import { storage } from "ichor"
import type { World } from "ichor"
import { PULLS } from "./patterns.js"
import type { Car, Ride } from "./state.js"
import type { Kind } from "./cars.js"
import { sound } from "./audio.js"
import { WANTS } from "./words.js"
export function pop(g: Ride, text: string, points = 0) {
  g.notice = text
  g.points = points
  g.noticeT = 1.04
}
export function award(world: World, text: string, base: number, nerve: number, hair: boolean) {
  const g = world.state
  g.chain++
  g.near++
  g.maxChain = Math.max(g.maxChain, g.chain)
  g.chainT = 5.5
  const pts = Math.round((base * (1 + (g.chain - 1) * 0.25)) / 10) * 10
  g.score += pts
  g.nerve = Math.min(100, g.nerve + nerve)
  pop(g, text, pts)
  sound(world, ("hl_near" + Math.min(7, g.chain - 1)) as `hl_near${0 | 1 | 2 | 3 | 4 | 5 | 6 | 7}`)
  if (hair) {
    g.slowT = 0.38
    g.hair++
    g.shake = Math.max(g.shake, 0.3)
  }
}
export function sling(world: World, c: Car, tti: number) {
  const g = world.state,
    q = tti < 0.42 ? 2 : tti < 0.7 ? 1 : 0
  c.slung = true
  g.slings++
  g.boost = Math.min(13, g.boost + [3, 5, 7.5][q]! * PULLS[c.k].boost)
  g.vx += (Math.sign(g.x - c.x) || 1) * 3.2
  g.cool = 1.1
  g.lock = -1
  g.forced = -1
  g.force = 0
  g.snap = 1
  g.snapX = c.x
  g.snapS = c.s - c.T.hl
  g.shake = Math.max(g.shake, 0.2 + q * 0.12)
  g.fov += 3 + q * 4
  award(
    world,
    ["Slingshot", "Great!", "Perfect!"][q]!,
    [150, 350, 800][q]! * (c.d < 0 ? 1.4 : 1) * PULLS[c.k].boost,
    [14, 22, 34][q]!,
    q === 2,
  )
  sound(world, `hl_sling${q}`)
  if (q === 2) g.cut = 0.23
  g.msg = ["wheee", "AGAIN", "I LOVE YOU"][q]!
  g.msgT = 1.1
}
export function flick(world: World) {
  const g = world.state,
    car = g.cars.find((c) => c.id === g.other)
  if (g.nerve < 15 || !car) {
    g.denied = 0.27
    return
  }
  g.nerve -= 15
  g.forced = g.lock = car.id
  g.other = -1
  g.pull = Math.max(g.pull, 0.6)
  g.shake = Math.max(g.shake, 0.15)
  g.msg = WANTS[car.k][0]!
  g.msgT = 1.2
  sound(world, "hl_flick")
}
export function bell(world: World) {
  const g = world.state
  g.nerve = 0
  g.free = 3.6
  g.lock = g.forced = -1
  g.wave = 0
  g.flash = 0.16
  g.shake = 0.35
  g.msg = "hey!! rude"
  g.msgT = 2
  sound(world, "hl_bell")
}
export function crash(world: World, k: Kind | "door", side: number) {
  const g = world.state
  g.mode = "crash"
  g.crashT = 0
  g.by = k
  g.side = side
  g.shake = 1.4
  g.flash = 0.75
  g.hurt = 1
  g.lock = -1
  g.cv = g.speed * 0.42
  sound(world, "hl_crash")
  g.msg = "worth it"
  g.newBest = g.score > g.best
  if (g.newBest) {
    g.best = Math.round(g.score)
    storage.write("best", g.best)
  }
}
export function clip(world: World, k: Kind | "door", side: number) {
  const g = world.state
  if (g.scr > 0) {
    crash(world, k, side)
    return true
  }
  g.scr = 5
  g.chain = 0
  g.hurt = 1
  g.shake = 0.8
  g.speed *= 0.72
  g.slowT = 0.25
  sound(world, "hl_scrape", 1, -side * 0.7)
  pop(g, k === "door" ? "Doored" : "Clipped")
  g.msg = "again!!"
  g.msgT = 1.5
  g.vx = side * 3.6
  return false
}
