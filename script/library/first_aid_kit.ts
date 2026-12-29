import { each, model } from "ichor"

const [w, h, d] = [0.28, 0.225, 0.1]
const shell = { of: "plastic", color: "#d9d9d4", rough: 0.35 } as const
const red = { of: "plastic", color: "#a81a14", rough: 0.35 } as const
/** A cross with arms of this length and width. */
const cross = (r: number, a: number) => [[-a, -r], [a, -r], [a, -a], [r, -a], [r, a], [a, a], [a, r], [-a, r], [-a, a], [-r, a], [-r, -a], [-a, -a]] as const

export default model({
  size: [w, h, d],
  hold: { grip: "handle", at: [0, 0.2185, 0.004], thumb: "left", thick: 0.013 },
  weight: 1.5,
  made_of: "plastic",
  stands: "floor",
  words: "medkit, medicine box, health kit, medical box, health pack, first aid box",
  parts: [
    // Two shells with a seam, ribs at the corners, and a cross on the front.
    each([-1, 1], z => ({ box: [w, 0.182, 0.0485], round: 0.012, at: [0, 0, z * 0.0252], material: shell })),
    { box: [w - 0.008, 0.174, 0.012], round: 0.002, at: [0, 0.004, 0], material: { color: "#55564f", rough: 0.7 } },
    { outline: [[-0.118, 0.018], [0.118, 0.018], [0.118, 0.164], [-0.118, 0.164]], holes: [[[-0.1145, 0.0215], [0.1145, 0.0215], [0.1145, 0.1605], [-0.1145, 0.1605]]], depth: 0.003, corners: 0.01, round: 0.001, at: [0, 0, -0.0493], material: shell },
    { outline: cross(0.046, 0.0155), depth: 0.003, corners: 0.001, round: 0.0008, at: [0, 0.103, -0.0498], material: red },
    { text: "FIRST AID", height: 0.0145, at: [0, 0.031, -0.0494], material: red },
    each([-1, 1], x => each([-0.028, -0.014, 0, 0.014, 0.028], z => ({ box: [0.004, 0.13, 0.005], round: 0.0018, at: [x * (w / 2 - 0.0005), 0.026, z], material: shell }))),
    // Clasps, and the handle on top.
    each([-1, 1], x => ({ parts: [
      { box: [0.036, 0.006, 0.044], round: 0.002, material: red },
      { box: [0.036, 0.022, 0.004], round: 0.0015, at: [0, -0.018, -0.022], material: red },
      { box: [0.03, 0.003, 0.008], round: 0.001, at: [0, 0.005, -0.012], material: red },
    ], at: [x * 0.094, 0.1795, -0.0285] })),
    each([-1, 1], x => ({ box: [0.016, 0.014, 0.022], round: 0.003, at: [x * 0.056, 0.178, 0.004], material: red })),
    { tube: [[-0.056, 0.186, 0.004], [-0.055, 0.215, 0.004], [-0.04, 0.2185, 0.004], [0.04, 0.2185, 0.004], [0.055, 0.215, 0.004], [0.056, 0.186, 0.004]], radius: [0.005, 0.0055, 0.0065, 0.0065, 0.0055, 0.005], bend: 0.01, material: red },
  ],
})
