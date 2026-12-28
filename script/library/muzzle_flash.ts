import { each, model } from "ichor"

export default model({
  size: [0.16, 0.16, 0.26],
  words: "muzzle flash, flash of a shot",
  parts: [
    // The front is at -z, and it begins at the end of the barrel.
    { ball: [0.026, 0.026, 0.26], at: [0, 0.067, 0], material: { color: "#fff1c4", glow: 90000 } },
    each(5, i => ({ parts: [{ ball: [0.009, 0.08, 0.012], at: [0, 0, 0], material: { color: "#ffc76a", glow: 50000 } }], at: [0, 0.08, 0.05], turn: [0, 0, i * 72] })),
  ],
})
