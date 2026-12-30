import { model } from "ichor"

/** Moonlight from a window in the roof. */
export default model({ size: [0.3, 0.02, 0.3], parts: [{ box: [0.3, 0.004, 0.3], round: 0, at: [0, 0.008, 0], lens: "bottom", material: { color: "#7ea6ff", glow: 700, beam: 100 } }] })
