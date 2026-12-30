import { each, model } from "ichor"

const brass = { of: "brass", color: "#b98d3f", rough: 0.3 } as const

/** A table with a glass top for small things to look at. */
export default model({
  size: [1.5, 1.3, 0.7],
  made_of: "wood",
  top: 0.86,
  parts: [
    { box: [1.42, 0.06, 0.62], material: { color: "#101113", rough: 0.6 } },
    { box: [1.5, 0.76, 0.7], round: 0.006, at: [0, 0.06, 0], material: "walnut" },
    { box: [1.42, 0.04, 0.62], round: 0.004, at: [0, 0.82, 0], material: { of: "cloth", color: "#2b0d10", rough: 0.9 } },
    each([-1, 1], x => each([-1, 1], z => ({ box: [0.018, 0.46, 0.018], round: 0.002, at: [x * 0.738, 0.82, z * 0.338], material: brass }))),
    each([-1, 1], z => ({ box: [1.494, 0.018, 0.018], round: 0.002, at: [0, 1.28, z * 0.338], material: brass })),
    each([-1, 1], x => ({ box: [0.018, 0.018, 0.694], round: 0.002, at: [x * 0.738, 1.28, 0], material: brass })),
  ],
})
