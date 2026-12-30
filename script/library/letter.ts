import { each, model } from "ichor"

const [w, h, d] = [0.21, 0.015, 0.297]
const ink = { color: "#1b2036", rough: 0.8 } as const
const page = { of: "paper", color: "#e9e2cc" } as const
const third = d / 3
/** How far it rises at a fold. */
const tilt = 8

export default model({
  size: [w, h, d],
  hold: { grip: "flat", thumb: "back", palm: "bottom" },
  weight: 0.005,
  made_of: "fabric",
  stands: "floor",
  body: "thin",
  words: "paper, note, written letter, document, page, sheet of paper, handwritten note, contract",
  parts: [
    // It was folded in three, and its outer thirds stand up a little.
    { box: [w, 0.0006, third], round: 0.0002, at: [0, 0, 0], material: page },
    each([-1, 1], z => ({
      parts: [
        { box: [w, 0.0006, third + 0.0004], round: 0.0002, at: [0, 0, z * third / 2], material: page },
        z > 0 ? { text: "Dear friend,", height: 0.0058, at: [0.054, 0.0006, 0.034], turn: [0, 90, 0], material: ink } : { tube: [[0.03, 0.0007, -0.03], [0.02, 0.0007, -0.018], [0.014, 0.0007, -0.034], [0.002, 0.0007, -0.024], [-0.006, 0.0007, -0.033], [-0.02, 0.0007, -0.024], [-0.04, 0.0007, -0.029]], radius: 0.0007, flat: 0.4, at: [-0.03, 0, -0.03], material: ink },
        each(z > 0 ? 3 : 2, i => ({ box: [0.158 - (i * 29 % 4) * 0.012, 0.0002, 0.0013], at: [(i * 29 % 4) * 0.006, 0.0006, z > 0 ? 0.022 - i * 0.0095 : -0.008 - i * 0.0095], material: ink })),
      ],
      at: [0, 0, z * third / 2], turn: [0, z * -tilt, 0],
    })),
    each(9, i => ({ box: [0.16 - (i * 13 % 7) * 0.007, 0.0002, 0.0013], at: [(i * 13 % 7) * 0.0035, 0.0006, 0.04 - i * 0.0095], material: ink })),
  ],
})
