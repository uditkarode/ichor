import { model } from "ichor"

const [w, h, d] = [0.075, 0.118, 0.011]
const white = { of: "plastic", color: "#e4e1d6", rough: 0.3 } as const

export default model({
  size: [w, h, d],
  weight: 0.1,
  made_of: "plastic",
  stands: "wall",
  handle: [0, 0.059, -0.0055],
  words: "wall switch, switch, rocker switch, lightswitch",
  parts: [
    { outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], holes: [[[-0.0168, 0.0255], [0.0168, 0.0255], [0.0168, 0.0925], [-0.0168, 0.0925]]], depth: 0.006, corners: 0.005, round: 0.0022, at: [0, 0, d / 2 - 0.003], material: white },
    // The rocker is pressed at its bottom, inside a frame.
    { box: [0.0336, 0.067, 0.002], at: [0, 0.0255, d / 2 - 0.001], material: { color: "#4a4842", rough: 0.8 } },
    { outline: [[-0.0032, 0], [0.0052, 0], [0.0025, 0.0325], [0.0075, 0.065], [-0.0032, 0.065]], depth: 0.032, round: 0.0008, corners: 0.0012, at: [0, 0.0265, d / 2 - 0.0036], turn: [-90, 0, 0], material: white },
    { lathe: [[0.0032, 0], [0.0028, 0.0009], [0, 0.0011]], at: [0, 0.0125, d / 2 - 0.006], turn: [0, -90, 0], material: white },
    { lathe: [[0.0032, 0], [0.0028, 0.0009], [0, 0.0011]], at: [0, h - 0.0125, d / 2 - 0.006], turn: [0, -90, 0], material: white },
  ],
})
