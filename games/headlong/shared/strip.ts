import type { Vec3 } from "ichor"
import { roadX, roadY } from "./road.js"
export const start = -45,
  end = 360
export function asphalt(origin: number) {
  const a: Vec3[] = []
  for (let z = start; z <= end; z += 3)
    for (const x of [-113, 113]) a.push([roadX(origin + z) + x, 12 + roadY(origin + z), -z])
  return a
}
