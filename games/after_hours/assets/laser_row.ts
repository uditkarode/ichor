import { each, model } from "ichor"

/** Red beams across the vault, one above the other. */
export default model({
  size: [5.9, 1.6, 0.04],
  parts: [each([0.25, 0.65, 1.05, 1.45], y => ({ box: [5.86, 0.012, 0.012], round: 0, at: [0, y, 0], material: { color: "#ff1408", glow: 2600 } }))],
})
