import { model } from "ichor"

/** What the file in assets/props does not say. */
export default model({
  weight: 1150,
  made_of: "metal",
  stands: "floor",
  drives: {
    wheels: [{ at: [-0.744, 0.32, -1.169], radius: 0.32, steers: true }, { at: [0.744, 0.32, -1.169], radius: 0.32, steers: true }, { at: [-0.744, 0.32, 1.344], radius: 0.32 }, { at: [0.744, 0.32, 1.344], radius: 0.32 }],
    seats: [[-0.37, 0.53, 0.12], [0.37, 0.53, 0.12], [-0.37, 0.53, 0.95], [0.37, 0.53, 0.95]],
    lamps: { front: [[-0.6, 0.75, -1.74], [0.6, 0.75, -1.74]], rear: [[-0.71, 0.93, 1.77], [0.71, 0.93, 1.77]] },
    doors: true,
  },
})
