import { model } from "ichor"

const [w, h, d] = [0.22, 0.0075, 0.11]
const paper = { of: "paper", color: "#d8c79f" } as const
const wax = { color: "#7c1712", rough: 0.28 } as const

export default model({
  size: [w, h, d],
  hold: { grip: "flat", thumb: "back", palm: "bottom" },
  weight: 0.02,
  made_of: "fabric",
  stands: "floor",
  body: "thin",
  words: "sealed letter, mail, sealed envelope, invitation",
  parts: [
    // It lies on its face, so that the flap and its seal show.
    { box: [w, 0.0022, d], round: 0.001, swell: 0.0012, at: [0, 0.0004, 0], material: paper },
    { parts: [
      { outline: [[-w / 2 + 0.001, 0.001], [-0.008, 0.052], [0.008, 0.052], [w / 2 - 0.001, 0.001], [w / 2 - 0.001, 0]], depth: 0.0005, corners: 0.002, at: [0, 0, 0.0003], material: { of: "paper", color: "#cfbd93" } },
      { outline: [[-w / 2 + 0.001, d - 0.0008], [w / 2 - 0.001, d - 0.0008], [w / 2 - 0.006, d - 0.006], [0.012, 0.036], [0, 0.033], [-0.012, 0.036], [-w / 2 + 0.006, d - 0.006]], depth: 0.0006, corners: 0.004, at: [0, 0, -0.0004], material: { of: "paper", color: "#dccca6" } },
    ], at: [0, 0.0034, -d / 2], turn: [0, 90, 0] },
    // Wax that ran out a little under the stamp.
    { lathe: [[0.0128, 0], [0.0137, 0.0012], [0.0125, 0.0026], [0.0105, 0.0028], [0.0098, 0.0019], [0, 0.0019]], round: 0.0004, oval: 0.94, at: [0.001, 0.0038, -0.0135], material: wax },
    { ball: [0.008, 0.0032, 0.007], at: [0.0125, 0.0036, -0.0085], material: wax },
    { text: "R", height: 0.0105, at: [0.001, 0.0058, -0.0188], turn: [0, 90, 0], material: wax },
  ],
})
