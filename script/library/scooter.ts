import { model } from "ichor"

/** What the file in assets/props does not say. */
export default model({
  weight: 110,
  made_of: "metal",
  stands: "floor",
  drives: {
    wheels: [{ at: [0, 0.23, -0.62], radius: 0.23, wide: 0.15, steers: true }, { at: [0, 0.23, 0.62], radius: 0.23, wide: 0.15 }],
    seats: [[0, 0.82, 0.32]],
    lamps: { front: [[0, 0.9, -0.43]], rear: [[0, 0.62, 0.8]] },
    astride: true, leans: true, motor: 1.7, speed: 25, speeds_up: 3.5, wheels_turn: false,
  },
})
