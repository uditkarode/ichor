import { model } from "ichor"

const count = 8
const steps = Array.from({ length: count }, (_, i) => ({
  box: [1.5, 0.19 * (i + 1), 0.22] as const,
  at: [0, 0, -0.77 + 0.22 * i] as const,
  material: "concrete" as const,
}))

export default model({ size: [1.5, 1.52, 1.76], parts: steps })
