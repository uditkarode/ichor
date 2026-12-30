import { each, model } from "ichor"

const dark = { color: "#16191d", rough: 0.5 } as const

export default model({
  size: [0.054, 0.0016, 0.0856],
  hold: { grip: "flat", at: [0, 0.0008, -0.025], thumb: "right", palm: "bottom" },
  weight: 0.006,
  made_of: "plastic",
  stands: "floor",
  body: "thin",
  words: "access card, id card, badge, swipe card, door pass, credit card, hotel key",
  parts: [
    // It lies on its back, with the slot for a clip at the far end.
    { parts: [
      { outline: [[-0.027, 0], [0.027, 0], [0.027, 0.0856], [-0.027, 0.0856]], holes: [[[-0.0065, 0.0788], [0.0065, 0.0788], [0.0065, 0.0816], [-0.0065, 0.0816]]], depth: 0.0009, corners: 0.0034, round: 0.0003, material: { of: "plastic", color: "#d9dcdc", rough: 0.32 } },
      { outline: [[-0.0268, 0.054], [0.0268, 0.054], [0.0268, 0.0725], [-0.0268, 0.0725]], depth: 0.0002, at: [0, 0, -0.0005], material: { of: "plastic", color: "#1f5a8c", rough: 0.3 } },
      { text: "LEVEL 4", height: 0.0058, at: [0, 0.0604, -0.0006], material: { color: "#e6ebee", rough: 0.5 } },
      // The chip with its contacts, a picture of the owner, and lines of small print.
      { outline: [[-0.0062, 0], [0.0062, 0], [0.0062, 0.0098], [-0.0062, 0.0098]], depth: 0.0003, corners: 0.0014, at: [0.0145, 0.0365, -0.0005], material: "brass" },
      each([0.0025, 0.0049, 0.0073], y => ({ box: [0.012, 0.0003, 0.0001], at: [0.0145, 0.0365 + y, -0.0007], material: dark })),
      { box: [0.0003, 0.0095, 0.0001], at: [0.0145, 0.0367, -0.0007], material: dark },
      { outline: [[-0.008, 0], [0.008, 0], [0.008, 0.021], [-0.008, 0.021]], depth: 0.0002, at: [-0.0135, 0.0275, -0.0005], material: { color: "#8fa3b0", rough: 0.4 } },
      { outline: [[-0.0066, 0.0002], [0.0066, 0.0002], [0.0052, 0.0052], [0.0024, 0.0072], [0.0036, 0.011], [0.003, 0.0152], [0, 0.0168], [-0.003, 0.0152], [-0.0036, 0.011], [-0.0024, 0.0072], [-0.0052, 0.0052]], depth: 0.0002, at: [-0.0135, 0.0275, -0.00065], material: { color: "#39434a", rough: 0.4 } },
      each([[0.0195, 0.03], [0.0165, 0.036], [0.0135, 0.024]] as const, ([y, wide]) => ({ box: [wide, 0.0011, 0.0002], at: [0.0215 - wide / 2, y, -0.0005], material: dark })),
      { box: [0.0538, 0.0062, 0.0002], at: [0, 0.0032, -0.0005], material: dark },
    ], at: [0, 0.0006, -0.0428], turn: [0, 90, 0] },
  ],
})
