import { model } from "ichor"

/** A cut stone on a cushion, large enough to be made out from above. */
export default model({
  size: [0.3, 0.2, 0.3],
  parts: [
    { box: [0.3, 0.06, 0.3], swell: 0.02, round: 0.02, material: { of: "cloth", color: "#5a1420" } },
    { lathe: [[0, 0.07], [0.075, 0.145], [0.068, 0.165], [0.04, 0.18], [0, 0.18]], sides: 8, material: { of: "glass", color: "#2f7bff", rough: 0.02, glow: 260 } },
  ],
})
