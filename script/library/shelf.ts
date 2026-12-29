import { each, model } from "ichor"

const [w, h, d] = [0.9, 1.8, 0.32]
const boards = [0.08, 0.44, 0.8, 1.16, 1.48]

export default model({
  size: [w, h, d],
  weight: 25,
  made_of: "wood",
  stands: "floor",
  words: "empty shelf, shelving, storage rack, metal shelf, rack",
  parts: [
    each([-1, 1], x => ({ box: [0.022, h - 0.024, d], round: 0.002, at: [x * (w / 2 - 0.011), 0, 0], material: "pine" })),
    { box: [w + 0.02, 0.026, d + 0.015], round: 0.006, at: [0, h - 0.026, -0.004], grain: "x", material: "pine" },
    each(boards, y => ({ box: [w - 0.044, 0.022, d - 0.012], round: 0.0025, at: [0, y, -0.002], grain: "x", material: "pine" })),
    { box: [w - 0.044, 0.075, 0.018], round: 0.002, at: [0, 0, -d / 2 + 0.03], grain: "x", material: "pine" },
    // The back is of narrow boards.
    each(9, i => ({ box: [(w - 0.044) / 9 - 0.001, h - 0.1, 0.007], round: 0.0015, at: [(i - 4) * ((w - 0.044) / 9), 0.08, d / 2 - 0.006], material: "pine" })),
    // Screws in the sides.
    each([-1, 1], x => each(boards, y => each([-1, 1], z => ({ lathe: [[0.0045, 0], [0.004, 0.0008], [0, 0.0009]], at: [x * w / 2, y + 0.011, z * 0.1], turn: [0, 0, x * -90], material: "steel" })))),
  ],
})
