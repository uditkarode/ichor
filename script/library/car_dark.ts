import { model } from "ichor"

/** What the file in assets/props does not say. */
export default model({
  weight: 1450,
  made_of: "metal",
  stands: "floor",
  drives: {
    wheels: [{ at: [-0.744, 0.32, -1.208], radius: 0.32, steers: true }, { at: [0.744, 0.32, -1.208], radius: 0.32, steers: true }, { at: [-0.744, 0.32, 1.289], radius: 0.32 }, { at: [0.744, 0.32, 1.289], radius: 0.32 }],
    seats: [[-0.36, 0.42, 0.12], [0.36, 0.42, 0.12]],
    lamps: { front: [[-0.6, 0.665, -1.965], [0.6, 0.665, -1.965]], rear: [[-0.64, 0.84, 1.9], [0.64, 0.84, 1.9]] },
    doors: true,
  },
})
