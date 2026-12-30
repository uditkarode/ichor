import { model } from "ichor"

/** What the file in assets/props does not say. */
export default model({
  weight: 1000,
  made_of: "metal",
  stands: "floor",
  drives: {
    wheels: [{ at: [-0.597, 0.291, -0.908], radius: 0.291, steers: true }, { at: [0.597, 0.291, -0.908], radius: 0.291, steers: true }, { at: [-0.597, 0.291, 0.903], radius: 0.291 }, { at: [0.597, 0.291, 0.903], radius: 0.291 }],
    seats: [[-0.35, 0.72, -0.48], [0.35, 0.72, -0.48]],
    lamps: { front: [[-0.56, 0.72, -1.56], [0.56, 0.72, -1.56]], rear: [[-0.59, 0.85, 1.53], [0.59, 0.85, 1.53]] },
    doors: true, speed: 32,
  },
})
