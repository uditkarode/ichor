import { model } from "ichor"

/** A round lamp that hangs from the ceiling. */
export default model({
  size: [0.9, 0.12, 0.9],
  parts: [
    { cylinder: [0.45, 0.05], round: 0.01, at: [0, 0.03, 0], material: { of: "steel", color: "#2a2c30", rough: 0.4 } },
    { cylinder: [0.4, 0.03], round: 0.008, material: { color: "#ffe9c8", glow: 9000 } },
  ],
})
