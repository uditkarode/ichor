import type { Q4, V3 } from "./host.js"

export const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
export const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
export const scale = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k]
export const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
export const size = (a: V3): number => Math.sqrt(dot(a, a))
export const distance = (a: V3, b: V3): number => size(sub(a, b))
/** Over the ground, without the height. */
export const flat = (a: V3, b: V3): number => Math.hypot(a[0] - b[0], a[2] - b[2])
export const unit = (a: V3): V3 => { const n = size(a); return n > 1e-6 ? scale(a, 1 / n) : [0, 0, 0] }
export const clamp = (x: number, low: number, high: number): number => Math.min(Math.max(x, low), high)
export const mix = (a: number, b: number, t: number): number => a + (b - a) * t

export const RADIANS = Math.PI / 180
/** Radians between -pi and pi. */
export const wrapped = (a: number): number => a - Math.round(a / (2 * Math.PI)) * 2 * Math.PI
/** Radians clockwise from north, for a way over the ground. */
export const headingTo = (from: V3, to: V3): number => Math.atan2(to[0] - from[0], from[2] - to[2])
export const ahead = (heading: number, pitch = 0): V3 => [Math.sin(heading) * Math.cos(pitch), Math.sin(pitch), -Math.cos(heading) * Math.cos(pitch)]
export const degrees = (radians: number): number => ((radians / RADIANS) % 360 + 360) % 360

export const times = (a: Q4, b: Q4): Q4 => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
]
export const turned = (q: Q4, v: V3): V3 => {
  const [x, y, z, w] = q
  const tx = 2 * (y * v[2] - z * v[1])
  const ty = 2 * (z * v[0] - x * v[2])
  const tz = 2 * (x * v[1] - y * v[0])
  return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx]
}
/** A turn around y by a heading, clockwise from above. */
export const byHeading = (heading: number): Q4 => [0, Math.sin(-heading / 2), 0, Math.cos(heading / 2)]
/** A turn that lifts the front, which is -z. */
export const byTilt = (radians: number): Q4 => [Math.sin(radians / 2), 0, 0, Math.cos(radians / 2)]
/** Where the front of something turned looks. */
export const headingOf = (q: Q4): number => { const f = turned(q, [0, 0, -1]); return Math.atan2(f[0], -f[2]) }
