import { model, mesh } from "ichor"
import { asphalt, start, end } from "../shared/strip.js"
import type { Vec2 } from "ichor"
const indices: number[] = [],
  uvs: Vec2[] = []
for (let z = start; z <= end; z += 3) {
  const i = uvs.length
  uvs.push([-113, z], [113, z])
  if (i) indices.push(i - 2, i - 1, i, i - 1, i + 1, i)
}
export default model({
  size: [600, 165, 800],
  made_of: "stone",
  body: "thin",
  parts: [mesh({ positions: asphalt(0), indices, uvs, material: "#454545", dynamic: true })],
})
