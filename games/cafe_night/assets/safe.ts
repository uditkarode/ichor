import { model } from "ichor"

const WALL = 0.05

/** Open at its front, with a shelf where things stand. */
export default model({
  size: [0.62, 0.8, 0.56],
  made_of: "metal",
  top: 0.4,
  parts: [
    { box: [WALL, 0.8, 0.56], at: [-0.285, 0, 0], material: "steel" },
    { box: [WALL, 0.8, 0.56], at: [0.285, 0, 0], material: "steel" },
    { box: [0.52, WALL, 0.56], at: [0, 0, 0], material: "steel" },
    { box: [0.52, WALL, 0.56], at: [0, 0.75, 0], material: "steel" },
    { box: [0.52, 0.7, WALL], at: [0, 0.05, 0.255], material: "steel" },
    { box: [0.52, 0.015, 0.46], at: [0, 0.385, 0], material: "oak" },
  ],
})
