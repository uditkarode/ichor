import { model } from "ichor"

export default model({
  size: [0.62, 1.02, 0.62],
  made_of: "plaster",
  parts: [
    { box: [0.54, 0.05, 0.54], material: { color: "#101113", rough: 0.6 } },
    { box: [0.62, 0.92, 0.62], round: 0.006, at: [0, 0.05, 0], material: { of: "plaster", color: "#e9e4d8" } },
    { box: [0.62, 0.05, 0.62], round: 0.008, at: [0, 0.97, 0], material: "marble_01" },
  ],
})
