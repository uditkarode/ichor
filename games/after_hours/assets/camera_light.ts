import { model } from "ichor"

/** The light of the camera in the main hall, which shows what it is looking at. */
export default model({ size: [0.08, 0.08, 0.08], parts: [{ box: [0.062, 0.006, 0.062], round: 0, at: [0, 0.04, 0], turn: [0, 90 - 34, 0], lens: "bottom", material: { color: "#eaf3ff", glow: 260000, beam: 26 } }] })
