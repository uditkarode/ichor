import { model } from "ichor"

export default model({
  size: [6, 3, 0.3],
  made_of: "brick",
  words: "wall of the yard",
  parts: [
    { box: [6, 2.88, 0.24], at: [0, 0, 0], material: "brick" },
    { box: [6, 0.12, 0.3], at: [0, 2.88, 0], material: "concrete" },
  ],
})
