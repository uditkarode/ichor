import { model } from "ichor"

/** A globe of opal glass on a small foot of brass. */
export default model({
  size: [0.3, 0.36, 0.3],
  parts: [
    { lathe: [[0.078, 0], [0.08, 0.006], [0.074, 0.014], [0.03, 0.022], [0.024, 0.034], [0.026, 0.05], [0.046, 0.062], [0.05, 0.07], [0.048, 0.076], [0, 0.076]], round: 0.002, material: "brass" },
    { ball: 0.15, at: [0, 0.06, 0], material: { color: "#ffe2b4", glow: 5200, rough: 0.35 } },
  ],
})
