import { model } from "ichor"

export default model({
  size: [1.7, 0.42, 1.7],
  made_of: "plaster",
  parts: [
    { box: [1.6, 0.05, 1.6], material: { color: "#101113", rough: 0.6 } },
    { box: [1.7, 0.33, 1.7], round: 0.008, at: [0, 0.05, 0], material: { of: "plaster", color: "#e9e4d8" } },
    { box: [1.7, 0.04, 1.7], round: 0.008, at: [0, 0.38, 0], material: "marble_01" },
  ],
})
