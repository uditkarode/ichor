import { model } from "ichor"
import { rng } from "../shared/road.js"
const r = rng(77)
const lobes = [
  [0, 5, 0, 1.55],
  [1.1, 4.7, 0.3, 1.15],
  [-1, 4.9, -0.5, 1.2],
  [0.1, 5.9, 0.5, 1.1],
  [-0.4, 4.5, 1, 1],
  [0.5, 5.2, -1, 1.05],
] as const
export default model({
  size: [5, 8, 5],
  made_of: "wood",
  body: "thin",
  parts: Array.from({ length: 17 }, (_, i) => {
    const [x, y, z, w] = lobes[i % 6]!,
      a = i < 6 ? w * 0.88 : w * 0.55
    return {
      ball: [2 * a, a * 1.68, 2 * a],
      at: [x + r.range(-0.41, 0.41), y - a + r.range(-0.36, 0.37), z + r.range(-0.32, 0.32)],
      material: "#476052",
    }
  }),
})
