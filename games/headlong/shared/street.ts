import { axleOffset, pivot } from "./pivots.js"
import { copies } from "ichor"
import type { Thing, World, Vec3, Copy, ModelName } from "ichor"
import { asphalt } from "./strip.js"
import { point, clamp, smooth, deg, roadK, heading, incline, rider, rain } from "./road.js"
import { city, scenery } from "./city.js"
import { CAR, fleet } from "./cars.js"
import type { Kind } from "./cars.js"
import { PULLS } from "./patterns.js"
import { messages } from "./words.js"

const moving = [...fleet, "wheel", "door", "train", "handlebar", "dash", "frame"] as const
export const shows = [...scenery, ...moving, "roadway"] as const

export function draw(self: Thing, world: World) {
  const g = world.state,
    s = g.S,
    o = Math.floor(s / 60) * 60
  if (g.city.origin !== o) {
    world.render.updateMesh("roadway", asphalt(o))
    self.show(copies([{ at: [0, 0, -o], renderTag: 10, layers: 2 }]), { model: "roadway" })
  }
  city(self, g, o)
  const batch = new Map<ModelName, Copy[]>()
  for (const k of moving) batch.set(k, [])
  function vehicle(k: Kind, x: number, z: number, angle: number, spin: number, brake = 0, blink = 0) {
    const T = CAR[k],
      ds = z - s
    if (ds < -19 || ds > 246) return
    const at = point(z, x, 0.014),
      direction = heading(z),
      pitch = incline(z, direction),
      yaw = angle - direction
    const turn = -yaw * deg,
      tag = 20 + fleet.indexOf(k)
    const rotation: Vec3 = [pitch * Math.cos(angle) * deg, turn, 0]
    const offset = axleOffset(k, rotation)
    batch.get(k)!.push({
      at: [at[0] + offset[0], at[1] + offset[1], at[2] + offset[2]],
      rotation,
      renderTag: tag,
      shaderData: [
        at[0],
        at[1],
        at[2],
        yaw + (brake > 0.33 ? 16 : 0) + (blink && Math.sin(g.clock * 11) > 0 ? blink * 32 : 0),
      ],
    })
    if (ds > 90 || (g.tier === 0 && ds > 40)) return
    const sn = Math.sin(yaw),
      cs = Math.cos(yaw),
      r = T.w[2]
    const wheels = batch.get("wheel")!
    const roll: Vec3 = [spin * deg, turn, 0], scale: Vec3 = [0.33, r, r]
    const shift = axleOffset("wheel", roll, r)
    for (let i = 0; i < 2; i++)
      for (let sign = -1; sign <= 1; sign += 2) {
        const wz = T.w[i]!
        const dx = sign * (T.hw - 0.15),
          dz = -dx * sn + wz * cs
        wheels.push({
          at: [at[0] + dx * cs + wz * sn + shift[0], at[1] + r - dz * pitch + shift[1], at[2] + dz + shift[2]],
          rotation: roll,
          renderTag: 26,
          scale,
        })
      }
  }
  for (const c of g.cars) vehicle(c.k, c.x, c.s, (c.d < 0 ? Math.PI : 0) + c.yaw, c.spin, c.brake, c.blink)
  for (const p of g.parked) {
    vehicle(p.k, p.x, p.s, p.sd < 0 ? Math.PI : 0, 0)
    if (p.open > 0)
      batch.get("door")!.push({
        at: point(p.s + 0.55 * p.sd, p.sd * (7.72 - CAR[p.k].hw), 0),
        rotation: [0, heading(p.s) * deg + (p.sd < 0 ? 180 : 0) + p.open * 1.25 * deg, 0],
        scale: [1, CAR[p.k].h / 1.45, 1],
        renderTag: 27,
      })
  }
  const cross = g.crossing
  if (cross) vehicle(cross.k, cross.x, cross.J, (-cross.dir * Math.PI) / 2, (-g.clock * cross.v) / 0.35)
  if (g.trainS - s < 150 && g.trainX < 170) batch.get("train")!.push(pivot("train", { at: point(g.trainS, g.trainX, 0), renderTag: 17 }))

  const t = g.clock,
    sh = g.shake + (g.speed / 25) * 0.03 + (g.edge ? 0.05 : 0) + g.trainNear * 0.05
  const nz = (a: number) => Math.sin(t * a * 31) * 0.5 + Math.sin(t * a * 47 + 1.3) * 0.5
  const ped = Math.sin(g.bob) * (1 - g.braking * 0.8),
    menu = g.mode === "menu" || g.mode === "how",
    crash = g.mode === "crash" || g.mode === "over"
  const mount = rider(self, s, g.x)
  let eye = mount.local(
    -Math.sin(g.lean) * 0.28 + ped * 0.012,
    1.6 - mount.height + Math.abs(ped) * 0.01 + nz(0.8) * sh * 0.05,
    g.braking * 0.05,
  )
  let turn = g.vx * 0.01 - clamp(-roadK(s + 25) * 9, -0.06, 0.06),
    down = 0.135 - nz(0.7) * sh * 0.022 + g.braking * 0.035,
    roll = g.lean * 0.62 + nz(0.6) * sh * 0.02
  const bar = g.bar + g.pull * nz(1.1) * 0.018 + nz(0.9) * sh * 0.04
  let bike = mount.local(0, nz(1) * sh * 0.012, 0.655)
  let rot: Vec3 = [0, -bar * deg, (g.lean * 0.9 + ped * 0.012) * deg]
  if (menu) {
    eye = mount.local(Math.sin(t * 0.11) * 1.1 - 0.2, 1.75 - mount.height + Math.sin(t * 0.17) * 0.35, 0)
    down = -0.045 - Math.sin(t * 0.13) * 0.012
    turn = 0.05 - Math.sin(t * 0.09) * 0.05
    roll = Math.sin(t * 0.11 + 0.6) * 0.018
  } else if (crash) {
    const k = g.crashT,
      sd = g.side,
      a = Math.min(k / 1.15, 1),
      e = smooth(a)
    const y =
      a < 1 ? 1.6 + 2.6 * a - 4 * a * a : 0.2 + Math.abs(Math.sin((k - 1.15) * 7)) * 0.12 * Math.exp(-(k - 1.15) * 3.5)
    eye = mount.local(sd * k * 1.1 * Math.exp(-k * 0.25), Math.max(0.2, y) - mount.height, a * 1.6)
    down = 0.135 + Math.sin(a * Math.PI) * 0.9 - e * 0.24
    turn = sd * e * 0.35
    roll = -sd * e * 1.25
    bike = mount.local(-sd * k * 0.5, Math.max(0.45 - mount.height, k * 1.5 - 3.4 * k * k), 0.6 + k * 1.1)
    rot = [-k * 3 * Math.exp(-k * 0.5) * deg, -k * 1.2 * deg, sd * k * 1.5 * Math.exp(-k * 0.4) * deg]
  }
  if (!menu)
    for (const name of ["frame", "handlebar", "dash"] as const)
      batch.get(name)!.push(pivot(name, {
        at: bike,
        rotation: [mount.pitch * deg + rot[0], mount.yaw * deg + (name === "frame" && !crash ? 0 : rot[1]), rot[2]],
        layers: 2,
        renderTag: name === "dash" ? 31 : 30,
      }))
  for (const [model, a] of batch) self.show(copies(a), { model })
  turn += mount.yaw
  down -= mount.pitch
  const fov = g.fov
  world.camera.frame({ eye, turn: turn * deg, down: down * deg, roll: roll * deg, fov })
  world.render.camera("wet", {
    eye: [eye[0], 2 * mount.ground - eye[1], eye[2]],
    turn: turn * deg,
    down: -down * deg,
    roll: -roll * deg,
    fov,
  })
  const c = g.cars.find((a) => a.id === g.lock)
  const values = {
    pos: s,
    x: g.x,
    light: g.light % 4,
    rain: rain(g.light),
    clock: t,
    speed: g.speed,
    hot: g.hot,
    pull: g.pull,
    alert: g.pull > 0.72 || crash ? 1 : 0,
    sulk: g.free > 0 && g.t > 3.6 ? 1 : 0,
    look: c ? clamp((c.x - g.x) * 0.6, -1, 1) : 0,
    message: Math.max(0, messages.indexOf(g.msg)),
    flash: g.flash,
    bleed: crash ? 2.2 : clamp((g.pull - 0.42) * 0.85, 0, 0.5) + g.hurt * 0.55,
    rush: menu ? 0 : clamp((g.speed - 13) / 12) + (g.slow < 0.8 ? 0.6 : 0),
    letter: g.act < 0 ? -500 : g.letter,
    act: g.act % 4,
    tip: g.snap > 0 ? g.snapS : c ? c.s - c.T.hl : -1,
    lane: g.snap > 0 ? g.snapX : (c?.x ?? 0),
    style: c ? PULLS[c.k].look : 0,
    snap: g.snap,
    bar: g.bar,
    wave: g.wave,
    tier: g.tier,
  }
  for (const [key, v] of Object.entries(values)) world.render.set(key, v)
}
