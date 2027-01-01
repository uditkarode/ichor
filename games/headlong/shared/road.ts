import type { Thing, Vec3 } from "ichor"
export const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x))
export const lerp = (a: number, b: number, x: number) => a + (b - a) * x
export const smooth = (x: number) => x * x * (3 - 2 * x)
export const damp = (a: number, b: number, k: number, t: number) => lerp(a, b, 1 - Math.exp(-k * t))
export const deg = 180 / Math.PI
export const STAGE = 600
export const acts = ["Golden hour", "Blue hour", "Midnight rain", "Rush hour"]
export const rain = (act: number) => clamp(1 - Math.abs((act % 4) - 2))
const AX = 46,
  FX = 0.0066,
  BX = 7,
  HX = 0.0171,
  AY = 4.2,
  FY = 0.0083,
  BY = 1.1,
  HY = 0.021
export const roadX = (s: number) => AX * Math.sin(s * FX) + BX * Math.sin(s * HX)
export const roadDX = (s: number) => AX * FX * Math.cos(s * FX) + BX * HX * Math.cos(s * HX)
export const roadK = (s: number) => -AX * FX * FX * Math.sin(s * FX) - BX * HX * HX * Math.sin(s * HX)
export const roadY = (s: number) => AY * Math.sin(s * FY) + BY * Math.sin(s * HY)
export const roadDY = (s: number) => AY * FY * Math.cos(s * FY) + BY * HY * Math.cos(s * HY)

// A distance along the route always maps to the same world position.
export const point = (s: number, x: number, y: number): Vec3 => [roadX(s) + x, 12 + roadY(s) + y, -s]
export const heading = (s: number) => Math.atan(roadDX(s))
export const incline = (s: number, yaw = heading(s)) => Math.atan(roadDY(s) * Math.cos(yaw))

// Both the rider's eyes and the handlebars are offsets from the bike.
// Ichor supplies the heading transform. Tilt the offsets with the hill.
export function rider(bike: Thing, s: number, x: number) {
  const yaw = heading(s),
    pitch = incline(s, yaw)
  const rise = Math.sin(pitch),
    run = Math.cos(pitch)
  const height = 1.195
  bike.put({ at: point(s, x, height), facing: yaw * deg }, { moves: true })
  function local(right: number, up: number, ahead: number): Vec3 {
    return bike.toWorld([right, up * run + ahead * rise, up * rise - ahead * run])
  }
  return { local, yaw, pitch, height, ground: bike.at[1] - height }
}

export function roll(g: { seed: number }) {
  const a = (g.seed = (g.seed + 0x6d2b79f5) | 0)
  let t = Math.imul(a ^ (a >>> 15), 1 | a)
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296
}
export function rng(seed: number) {
  const state = { seed: (seed * 2654435761) >>> 0 || 1 }
  const r = () => roll(state)
  r.range = (x: number, y: number) => lerp(x, y, r())
  r.int = (x: number, y: number) => Math.floor(r.range(x, y + 1))
  r.pick = <T>(arr: T[]): T => arr[Math.floor(r() * arr.length)]!
  return r
}
