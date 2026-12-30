import { each, model } from "ichor"

export default model({
  size: [0.075, 0.302, 0.075],
  hold: { grip: "around", at: [0, 0.11, 0], thumb: "top" },
  rim: 0.028,
  weight: 1.3,
  made_of: "glass",
  stands: "floor",
  words: "bottle, bottle of red wine, red wine, wine",
  vessel: true,
  parts: [
    // Glass with a hollow bottom, and wine in it up to the neck.
    { lathe: [[0.0345, 0], [0.0372, 0.003], [0.0375, 0.008], [0.0375, 0.182], [0.0345, 0.2], [0.021, 0.222], [0.0148, 0.24], [0.014, 0.283], [0.0154, 0.2845], [0.0154, 0.2935], [0.0138, 0.2955], [0.0104, 0.2955], [0.0104, 0.2835], [0.0112, 0.24], [0.0174, 0.2215], [0.031, 0.1985], [0.0342, 0.182], [0.0342, 0.012], [0.031, 0.0085], [0.014, 0.0215], [0, 0.026], [0, 0.0225], [0.013, 0.0185], [0.029, 0.0035], [0.0315, 0.0005], [0.0345, 0]], round: 0.0008, material: { of: "glass", color: "#1d2b14" } },
    { lathe: [[0, 0.0262], [0.014, 0.0218], [0.031, 0.009], [0.0341, 0.0124], [0.0341, 0.182], [0.0309, 0.1984], [0.0173, 0.2214], [0.0111, 0.24], [0.0107, 0.252], [0, 0.252]], round: 0.0004, material: { color: "#1c0207", rough: 0.06 } },
    // The capsule, the cork, and labels.
    { lathe: [[0.0144, 0.2475], [0.0146, 0.248], [0.0146, 0.2835], [0.0159, 0.285], [0.0159, 0.2942], [0.0142, 0.2965], [0.0112, 0.302], [0, 0.302]], round: 0.0006, material: { color: "#5a1016", rough: 0.32, metal: true } },
    { lathe: [[0.0377, 0.056], [0.0379, 0.0563], [0.0379, 0.1417], [0.0377, 0.142]], round: 0.0001, material: { of: "paper", color: "#e4dcc6" } },
    { lathe: [[0.0379, 0.0605], [0.0381, 0.0607], [0.0381, 0.0623], [0.0379, 0.0625]], round: 0.0001, material: "brass" },
    { lathe: [[0.0379, 0.1355], [0.0381, 0.1357], [0.0381, 0.1373], [0.0379, 0.1375]], round: 0.0001, material: "brass" },
    // Each letter is turned by itself, so that the words go around the bottle.
    each([..."ROUGE"], (text, i) => ({ parts: [{ text, height: 0.0068, at: [0, 0.109, -0.0378], material: { color: "#4a0d12", rough: 0.7 } }], turn: [(2 - i) * 11, 0, 0] })),
    each([..."1978"], (text, i) => ({ parts: [{ text, height: 0.0092, at: [0, 0.0875, -0.0378], material: { color: "#1c1a17", rough: 0.7 } }], turn: [(1.5 - i) * 11, 0, 0] })),
    each([0.1025, 0.0805], y => each(9, i => ({ parts: [{ box: [0.0034, 0.0007, 0.0004], at: [0, y, -0.0379], material: { color: "#1c1a17", rough: 0.7 } }], turn: [(i - 4) * 5, 0, 0] }))),
  ],
})
