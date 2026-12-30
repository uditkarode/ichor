import { each, model } from "ichor"

const [w, h, d] = [0.16, 0.34, 0.175]
const back = d / 2
const plate = { of: "iron", color: "#5d6263", rough: 0.5 } as const

export default model({
  size: [w, h, d],
  weight: 3,
  made_of: "metal",
  stands: "wall",
  handle: [0, 0.3, -0.05],
  words: "wall lever, pull switch, power switch, handle, knife switch",
  parts: [{ parts: [
    // The plate on the wall with its bolts, and a box with a slot that the arm moves in.
    { outline: [[-w / 2, 0.02], [w / 2, 0.02], [w / 2, 0.36], [-w / 2, 0.36]], depth: 0.008, corners: 0.012, round: 0.001, at: [0, 0, back - 0.004], material: plate },
    each([-1, 1], x => each([0.04, 0.34], y => ({ parts: [{ cylinder: [0.0085, 0.0015], at: [0, 0, 0], material: "steel" }, { lathe: [[0.0062, 0.001], [0.0062, 0.005], [0, 0.0056]], round: 0.0008, material: "steel" }], at: [x * 0.062, y, back - 0.008], turn: [0, -90, 0] }))),
    each([-1, 1], x => ({ outline: [[0, 0.09], [0.012, 0.09], [0.05, 0.12], [0.05, 0.26], [0.012, 0.29], [0, 0.29]], depth: 0.024, round: 0.0025, corners: 0.004, at: [x * 0.029, 0, back - 0.006], turn: [-90, 0, 0], material: { of: "plastic", color: "#a3281c", rough: 0.42 } })),
    { box: [0.036, 0.02, 0.008], at: [0, 0.09, back - 0.012], material: plate },
    { box: [0.036, 0.02, 0.008], at: [0, 0.27, back - 0.012], material: plate },
    each([-1, 1], x => ({ cylinder: [0.014, 0.004], round: 0.001, at: [x * 0.041, 0.19, back - 0.036], turn: [0, 0, -90 * x], material: "steel" })),
    // The arm points up and to the front.
    { parts: [
      { cylinder: [0.018, 0.03], round: 0.002, at: [0.015, 0, 0], turn: [0, 0, 90], material: "steel" },
      { lathe: [[0.011, 0], [0.0095, 0.03], [0.008, 0.1], [0.0085, 0.125]], material: "steel" },
      { lathe: [[0.009, 0.118], [0.0135, 0.121], [0.0135, 0.126], [0.012, 0.13], [0.0155, 0.15], [0.0165, 0.175], [0.0145, 0.2], [0.008, 0.211], [0, 0.213]], material: { of: "rubber", color: "#17181a", rough: 0.45 } },
    ], at: [0, 0.19, back - 0.036], turn: [0, -38, 0] },
    { text: "ON", height: 0.012, at: [0.052, 0.31, back - 0.008], material: { color: "#e5e2d4", rough: 0.6 } },
    { text: "OFF", height: 0.012, at: [0.052, 0.058, back - 0.008], material: { color: "#e5e2d4", rough: 0.6 } },
  ], at: [0, -0.02, 0] }],
})
