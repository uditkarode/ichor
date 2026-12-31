import { place, put } from "ichor"
import { moveCamera, reframe } from "../shared/camera.js"
import { HOURS } from "../shared/hours.js"
import { FRONT } from "../shared/visitor.js"

// Face both figures toward the opening camera.
const SIDE = 0.6
const ANGLE = Math.atan(SIDE / FRONT.far) * 180 / Math.PI

export default place({
  base: "alley",
  clothBoxes: [
    // Paving and walls of the court and the passage.
    { at: [0, -0.16, -4.5], size: [8, 0.2, 19], rough: 0.8 },
    { at: [0, 1.5, -14.13], size: [8, 3, 0.26], rough: 0.9 },
    { at: [-3.74, 1.5, -9.7], size: [0.24, 3, 8.6] },
    { at: [4.1, 1.5, -9.5], size: [0.2, 3, 9] },
    { at: [-2.31, 1.5, 0], size: [0.2, 3, 10] },
    { at: [2.22, 1.5, 0.9], size: [0.28, 3, 8.2] },
    // Seat, back and the edges of the armrests.
    { at: [-2.85, 0.435, -7.2], size: [0.6, 0.03, 1.84] },
    { at: [-3.165, 0.68, -7.2], size: [0.09, 0.36, 1.68] },
    { at: [-2.845, 0.66, -6.24], size: [0.59, 0.04, 0.08] },
    { at: [-2.845, 0.66, -8.16], size: [0.59, 0.04, 0.08] },
    // Tree, table, bins, cabinet and exposed pipe.
    { at: [-2.35, 1.2, -9.24], size: [0.32, 2.4, 0.32], rough: 0.9 },
    { at: [-2.685, 0.66, -11.365], size: [0.89, 0.06, 0.89] },
    { at: [-2.51, 0.455, -13.625], size: [0.72, 0.91, 0.7] },
    { at: [1.52, 0.445, -2.815], size: [0.72, 1.01, 0.7] },
    { at: [2.825, 0.515, -13.615], size: [0.93, 1.13, 0.45] },
    { at: [3.845, 1.395, -13.19], size: [0.21, 1.89, 0.21] },
    { at: [3.815, 0.715, -12.67], size: [0.21, 0.21, 1.16] },
  ],
  look: HOURS[0]!.look,
  // Align the file's origin with the point between the feet in the figure profile.
  things: { original: put("original", { at: [1.1 + SIDE, 0, -8.805], height: -0.033, facing: 180 + ANGLE }) },
  start: { at: [1.1 - SIDE, 0, -8.8], facing: 180 - ANGLE },
  on: {
    start({ world }) {
      world.camera.orbit(0, 0, { ...FRONT, right: SIDE })
    },
    tick(e) { moveCamera(e, SIDE) },
    press(e) {
      const { key, world } = e
      if (key === "view" || key === "reset") {
        reframe(e, key === "reset", FRONT, FRONT)
        if (key === "reset") world.state.aim.turn += ANGLE
      }
      if (key === "hour") {
        world.state.hour = (world.state.hour + 1) % HOURS.length
        world.look(HOURS[world.state.hour]!.look)
      }
    },
  },
})
