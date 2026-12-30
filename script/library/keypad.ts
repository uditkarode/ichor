import { each, model } from "ichor"

const [w, h, d] = [0.09, 0.15, 0.03]
const front = -d / 2 + 0.006

export default model({
  size: [w, h, d],
  weight: 0.3,
  made_of: "plastic",
  stands: "wall",
  words: "code lock, number pad, door keypad, access panel, alarm panel",
  parts: [
    // The case on the wall, its face, and a screen under a dark glass.
    { box: [w, h, 0.012], round: 0.003, at: [0, 0, d / 2 - 0.006], material: { of: "plastic", color: "#2a2d30", rough: 0.5 } },
    { box: [w - 0.004, h - 0.004, 0.014], round: 0.005, at: [0, 0.002, front + 0.009], material: { color: "#9b9d9e", rough: 0.35, metal: true } },
    { outline: [[-0.034, 0.11], [0.034, 0.11], [0.034, 0.138], [-0.034, 0.138]], depth: 0.002, corners: 0.003, at: [0, 0, front + 0.0018], material: { color: "#07100c", rough: 0.12 } },
    { text: "____", height: 0.009, at: [0, 0.12, front + 0.0006], material: { color: "#8dffb0", glow: 900 } },
    { cylinder: [0.0018, 0.002], round: 0.0006, at: [-0.0275, 0.1335, front + 0.0014], turn: [0, -90, 0], material: { color: "#ff3a20", glow: 2600 } },
    // Keys in rings of dark rubber.
    each(["7", "8", "9", "4", "5", "6", "1", "2", "3", "C", "0", "E"], (text, i) => ({
      parts: [
        { outline: [[-0.0098, 0.0002], [0.0098, 0.0002], [0.0098, 0.0186], [-0.0098, 0.0186]], depth: 0.002, corners: 0.0044, at: [0, 0, 0.0008], material: { color: "#101112", rough: 0.7 } },
        { outline: [[-0.0084, 0.0014], [0.0084, 0.0014], [0.0084, 0.0174], [-0.0084, 0.0174]], depth: 0.006, corners: 0.0036, round: 0.0012, at: [0, 0, -0.001], material: { of: "plastic", color: text === "C" ? "#8f2a20" : text === "E" ? "#2f6b3c" : "#c9c9c4", rough: 0.4 } },
        { text, height: 0.0078, at: [0, 0.0055, -0.004], material: { color: text === "C" || text === "E" ? "#f0efe8" : "#15171a", rough: 0.6 } },
      ],
      at: [(1 - i % 3) * 0.0235, 0.079 - Math.floor(i / 3) * 0.0235, front + 0.0004],
    })),
    each([-1, 1], x => each([0.005, h - 0.005], y => ({ cylinder: [0.0016, 0.001], at: [x * (w / 2 - 0.007), y, front + 0.0026], turn: [0, -90, 0], material: "steel" }))),
  ],
})
