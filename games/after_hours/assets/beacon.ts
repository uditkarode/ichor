import { model } from "ichor"

/** A red light that turns while the alarm rings. */
export default model({
  size: [0.2, 0.2, 0.2],
  parts: [
    { cylinder: [0.09, 0.03], round: 0.004, at: [0, 0.17, 0], material: { of: "steel", color: "#1a1b1d", rough: 0.4 } },
    { box: [0.09, 0.006, 0.09], round: 0, at: [0, 0.09, -0.02], turn: [0, 70, 0], lens: "bottom", material: { color: "#ff1c10", glow: 380000, beam: 70 } },
  ],
})
