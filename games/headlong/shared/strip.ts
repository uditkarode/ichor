import type { Vec3 } from "ichor"
import { roadX, roadY } from "./road.js"
export const start = -45,
  end = 360
export function asphalt(origin: number) {
  const a: Vec3[] = []
  for (let z = start; z <= end; z += 3) {
    const x = roadX(origin + z), y = 12 + roadY(origin + z)
    a.push([x - 113, y, -z], [x + 113, y, -z])
  }
  return a
}
