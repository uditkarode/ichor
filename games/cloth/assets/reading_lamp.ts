import { model } from "ichor"

/** A small lamp on a high stand, turned down, so that no side of the cloth is black. */
export default model({
  size: [0.32, 1.55, 0.32],
  made_of: "metal",
  parts: [
    { lathe: [[0.13, 0], [0.13, 0.012], [0.12, 0.018], [0.03, 0.026], [0.012, 0.05]], round: 0.003, material: "brass" },
    { cylinder: [0.009, 1.3], at: [0, 0.03, 0], material: "brass" },
    { lathe: [[0.16, 1.28], [0.11, 1.54], [0.1085, 1.54], [0.1585, 1.28], [0.16, 1.28]], round: 0.0004, material: { of: "cloth", color: "#e8d5b0", glow: 160 } },
    { lathe: [[0.004, 1.32], [0.006, 1.5], [0.012, 1.53], [0, 1.55]], material: "brass" },
  ],
})
