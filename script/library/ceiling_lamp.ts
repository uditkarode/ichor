import { each, model } from "ichor"

export default model({
  size: [0.38, 1, 0.38],
  weight: 2.5,
  made_of: "metal",
  stands: "ceiling",
  words: "hanging lamp, pendant lamp, industrial lamp, ceiling light, pendant light",
  parts: [
    // It hangs from its top, which goes to the ceiling.
    { lathe: [[0.05, 0.975], [0.055, 0.985], [0.055, 1]], at: [0, 0, 0], material: { of: "iron", color: "#20211f" } },
    { cylinder: [0.0035, 0.71], at: [0, 0.27, 0], material: "rubber" },
    { lathe: [[0.019, 0.2], [0.024, 0.205], [0.024, 0.25], [0.017, 0.266], [0.0065, 0.275], [0.0065, 0.295]], material: "brass" },
    // A shade of enamel: dark outside and white inside.
    { lathe: [[0.189, 0.0], [0.19, 0.006], [0.178, 0.035], [0.12, 0.1], [0.055, 0.145], [0.036, 0.175], [0.033, 0.208], [0, 0.21], [0, 0.206], [0.031, 0.204], [0.034, 0.174], [0.053, 0.1435], [0.118, 0.0985], [0.176, 0.034], [0.187, 0.004], [0.189, 0]], round: 0.0008, material: { of: "plastic", color: "#22312c", rough: 0.24 } },
    { lathe: [[0, 0.2035], [0.0305, 0.2015], [0.0335, 0.1735], [0.0522, 0.143], [0.117, 0.098], [0.175, 0.0335], [0.1855, 0.0045], [0.1845, 0.0045], [0.174, 0.0338], [0.1162, 0.0988], [0.0514, 0.1437], [0.0325, 0.174], [0.0295, 0.201], [0, 0.2025]], round: 0.0003, material: { color: "#f1ece0", rough: 0.3 } },
    { ring: [0.1885, 0.003], at: [0, -0.001, 0], material: { color: "#141a17", rough: 0.3 } },
    { lathe: [[0, 0.045], [0.022, 0.05], [0.031, 0.072], [0.03, 0.095], [0.0165, 0.13], [0.0145, 0.2]], material: { color: "#fff0d8", glow: 55000 } },
    each(3, i => ({ parts: [{ ball: [0.008, 0.005, 0.008], at: [0, 0.2705, -0.013], material: "steel" }], turn: [i * 120, 0, 0] })),
  ],
})
