import { each, model } from "ichor"

const brass = { of: "brass", color: "#d2a24a", rough: 0.22 } as const

/** A red rope between two brass posts. */
export default model({
  size: [1.76, 0.98, 0.32],
  made_of: "metal",
  parts: [
    each([-0.72, 0.72], x => ({
      at: [x, 0, 0],
      parts: [
        { lathe: [[0, 0], [0.155, 0], [0.155, 0.015], [0.06, 0.04], [0.02, 0.07], [0.019, 0.88], [0.034, 0.9], [0.034, 0.92], [0.02, 0.935], [0.026, 0.96], [0, 0.98]], material: brass },
      ],
    })),
    { tube: [[-0.7, 0.87, 0], [-0.35, 0.68, 0], [0, 0.62, 0], [0.35, 0.68, 0], [0.7, 0.87, 0]], radius: 0.02, bend: 0.5, material: { of: "cloth", color: "#7a0f16", rough: 0.8 } },
  ],
})
