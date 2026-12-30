import { each, model } from "ichor"

export default model({
  size: [0.07, 1.7, 0.1],
  made_of: "metal",
  parts: [
    { box: [0.07, 1.7, 0.06], round: 0.006, at: [0, 0, 0.02], material: { of: "steel", color: "#24272b", rough: 0.35 } },
    each([0.25, 0.65, 1.05, 1.45], y => ({ cylinder: [0.018, 0.02], at: [0, y, -0.01], turn: [0, 90, 0], material: { color: "#5a0d08", rough: 0.1 } })),
  ],
})
