import { kind } from "ichor"
import { COLORS, FABRICS } from "../shared/cloth.js"

export default kind({
  model: { cloth: [1.2, 1.2], fabric: "silk", fabrics: FABRICS, color: COLORS[0]!, settled: 3, points_apart: 0.015 },
  pose: ({ world }) => ({ fabric: world.state.fabric, color: COLORS[world.state.color]! }),
})
