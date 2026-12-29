import type { Q4, V3 } from "./host.js"

// These run many times in each tick, and a script finds its own constants faster than what is in `Math`.
const { atan2, cos, hypot, max, min, round, sin, sqrt, PI } = Math

export const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
export const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
export const scale = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k]
export const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
export const size = (a: V3): number => sqrt(dot(a, a))
export const distance = (a: V3, b: V3): number => { const x = a[0] - b[0], y = a[1] - b[1], z = a[2] - b[2]; return sqrt(x * x + y * y + z * z) }
/** Over the ground, without the height. */
export const flat = (a: V3, b: V3): number => hypot(a[0] - b[0], a[2] - b[2])
export const unit = (a: V3): V3 => { const n = size(a); return n > 1e-6 ? scale(a, 1 / n) : [0, 0, 0] }
export const clamp = (x: number, low: number, high: number): number => min(max(x, low), high)
export const mix = (a: number, b: number, t: number): number => a + (b - a) * t

export const RADIANS = PI / 180
/** Radians between -pi and pi. */
export const wrapped = (a: number): number => a - round(a / (2 * PI)) * 2 * PI
/** Radians clockwise from north, for a way over the ground. */
export const headingTo = (from: V3, to: V3): number => atan2(to[0] - from[0], from[2] - to[2])
export const ahead = (heading: number, pitch = 0): V3 => [sin(heading) * cos(pitch), sin(pitch), -cos(heading) * cos(pitch)]
export const degrees = (radians: number): number => ((radians / RADIANS) % 360 + 360) % 360

export const times = (a: Q4, b: Q4): Q4 => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
]
export const turned = (q: Q4, v: V3): V3 => {
  const x = q[0], y = q[1], z = q[2], w = q[3], a = v[0], b = v[1], c = v[2]
  const tx = 2 * (y * c - z * b)
  const ty = 2 * (z * a - x * c)
  const tz = 2 * (x * b - y * a)
  return [a + w * tx + y * tz - z * ty, b + w * ty + z * tx - x * tz, c + w * tz + x * ty - y * tx]
}
/** A turn around y by a heading, clockwise from above. */
export const byHeading = (heading: number): Q4 => [0, sin(-heading / 2), 0, cos(heading / 2)]
/** A turn that lifts the front, which is -z. */
export const byTilt = (radians: number): Q4 => [sin(radians / 2), 0, 0, cos(radians / 2)]
/** Where the front of something turned looks. */
export const headingOf = (q: Q4): number => { const f = turned(q, [0, 0, -1]); return atan2(f[0], -f[2]) }
