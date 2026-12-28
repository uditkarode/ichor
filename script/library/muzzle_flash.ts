import { each, model } from "ichor"

export default model({
  size: [0.16, 0.16, 0.3],
  words: "muzzle flash, flash of a shot",
  parts: [
    // The front is at -z, and it begins at the end of the barrel.
    { ball: [0.026, 0.026, 0.1], at: [0, 0.08, -0.02], material: { color: "#fff1c4", glow: 90000 } },
    each(5, i => ({ parts: [{ ball: [0.008, 0.05, 0.012], at: [0, 0.035, 0], turn: [0, 25, 0], material: { color: "#ffc76a", glow: 50000 } }], at: [0, 0.08, 0.06], turn: [0, 0, i * 72] })),
  ],
})
