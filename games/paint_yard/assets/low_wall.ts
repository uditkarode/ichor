import { model } from "ichor"

export default model({
  size: [2.4, 1.05, 0.3],
  made_of: "brick",
  words: "low wall",
  parts: [
    { box: [2.36, 0.97, 0.26], at: [0, 0, 0], material: "brick" },
    { box: [2.4, 0.08, 0.3], at: [0, 0.97, 0], round: 0.01, material: "concrete" },
  ],
})
