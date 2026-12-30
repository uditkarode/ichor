import { each, model } from "ichor"

const brew = { color: "#c2203a", rough: 0.05, glow: 500 } as const

export default model({
  size: [0.09, 0.145, 0.09],
  hold: { grip: "around", at: [0, 0.103, 0], thumb: "top", thick: 0.03 },
  rim: 0.036,
  weight: 0.35,
  made_of: "glass",
  stands: "floor",
  words: "flask, magic potion, health potion, red potion, elixir, vial",
  vessel: true,
  parts: [
    // A round flask with a neck, what is in it with bubbles, and a cork.
    { lathe: [[0.018, 0.0005], [0.024, 0], [0.036, 0.009], [0.0445, 0.028], [0.045, 0.043], [0.038, 0.065], [0.022, 0.08], [0.0145, 0.092], [0.014, 0.115], [0.019, 0.119], [0.019, 0.1235], [0.0165, 0.1255], [0.012, 0.125], [0.0115, 0.092], [0.02, 0.0775], [0.0355, 0.063], [0.0424, 0.0425], [0.0419, 0.0285], [0.034, 0.0112], [0.022, 0.003], [0, 0.0035], [0, 0.001]], round: 0.0006, material: "glass" },
    { lathe: [[0, 0.0036], [0.0218, 0.0031], [0.0339, 0.0113], [0.0418, 0.0286], [0.0423, 0.0425], [0.0384, 0.055], [0.0372, 0.0562], [0, 0.0558]], round: 0.0005, material: brew },
    each(9, i => ({ ball: 0.0012 + (i % 3) * 0.0007, at: [Math.sin(i * 2.4) * 0.0036 * i, 0.0548, Math.cos(i * 2.4) * 0.0036 * i], material: { color: "#f08a98", rough: 0.05, glow: 700 } })),
    { lathe: [[0.0098, 0.107], [0.0112, 0.122], [0.0126, 0.126], [0.0138, 0.143], [0.0125, 0.145], [0, 0.145]], round: 0.0012, material: { of: "pine", color: "#a07a4c", rough: 0.85 } },
    // A string around the neck with a label.
    each(3, i => ({ ring: [0.0152, 0.0011], at: [0, 0.1 + i * 0.002, 0], turn: [0, i * 2 - 2, 0], material: { of: "cloth", color: "#8b7348" } })),
    { tube: [[0.003, 0.101, -0.0165], [0.0042, 0.092, -0.021], [0.0035, 0.083, -0.0285]], radius: 0.0007, material: { of: "cloth", color: "#8b7348" } },
    { parts: [
      { outline: [[-0.011, 0], [0.011, 0], [0.011, 0.025], [0.005, 0.031], [-0.005, 0.031], [-0.011, 0.025]], holes: [[[0.0016, 0.0265], [0, 0.0281], [-0.0016, 0.0265], [0, 0.0249]]], depth: 0.0008, corners: 0.001, round: 0.0002, material: { of: "paper", color: "#c9b489" } },
      { outline: [[0, 0.0065], [0.0062, 0.0125], [0.0062, 0.0162], [0.0035, 0.0182], [0, 0.0158], [-0.0035, 0.0182], [-0.0062, 0.0162], [-0.0062, 0.0125]], depth: 0.0005, corners: 0.001, at: [0, 0, -0.0005], material: { color: "#7c1712", rough: 0.6 } },
    ], at: [0.002, 0.0565, -0.0425], turn: [0, 24, 5] },
  ],
})
