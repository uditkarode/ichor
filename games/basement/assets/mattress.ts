import { model } from "ichor"

export default model({
  size: [0.9, 0.2, 1.9],
  made_of: "fabric",
  parts: [
    { box: [0.9, 0.18, 1.9], round: 0.05, material: { color: "#6d6656", rough: 1 } },
    { box: [0.6, 0.08, 0.35], round: 0.03, at: [0, 0.12, 0.7], material: { color: "#8a8474", rough: 1 } },
  ],
})
