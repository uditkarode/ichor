import { model } from "ichor"

/** What the file in assets/props does not say. */
export default model({
  weight: 80,
  made_of: "metal",
  stands: "floor",
  drives: {
    wheels: [{ at: [0, 0.278, -0.573], radius: 0.278, wide: 0.15, steers: true }, { at: [0, 0.278, 0.552], radius: 0.278, wide: 0.15 }],
    seats: [[0, 0.93, 0.28]],
    lamps: { front: [[0, 0.86, -0.45]], rear: [[0, 0.7, 0.81]] },
    astride: true, leans: true, motor: 1.7, speed: 14, speeds_up: 3.5,
  },
})
