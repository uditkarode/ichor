import { model } from "ichor"

/** A cut stone on a cushion, large enough to be made out from above. */
export default model({
  size: [0.32, 0.22, 0.32],
  parts: [
    { box: [0.32, 0.07, 0.32], swell: 0.025, round: 0.02, material: { of: "cloth", color: "#3a0a14" } },
    { lathe: [[0, 0.075], [0.085, 0.16], [0.077, 0.183], [0.045, 0.2], [0, 0.2]], sides: 8, material: { of: "glass", color: "#5aa4ff", rough: 0.02, glow: 1800 } },
  ],
})
