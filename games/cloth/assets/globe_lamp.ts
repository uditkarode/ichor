import { model } from "ichor"

/** A globe of opal glass on a small foot of dark metal. */
export default model({
  size: [0.3, 0.36, 0.3],
  made_of: "glass",
  parts: [
    { lathe: [[0, 0], [0.085, 0], [0.088, 0.006], [0.084, 0.014], [0.052, 0.026], [0.046, 0.044], [0.058, 0.06], [0.064, 0.078], [0.06, 0.084], [0, 0.084]], round: 0.002, material: { color: "#1d1a17", metal: true, rough: 0.45 } },
    { ball: 0.15, at: [0, 0.06, 0], material: { of: "opal", color: "#ffe2b4", glow: 1500 } },
  ],
})
