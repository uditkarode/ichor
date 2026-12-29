import { each, model } from "ichor"

const [w, h, d] = [0.56, 0.38, 0.29]
const cloth = { of: "cloth", color: "#2c3335" } as const
const strap = { of: "cloth", color: "#15181a" } as const

export default model({
  size: [w, h, d],
  hold: { grip: "handle", at: [0, 0.365, 0], thumb: "left", thick: 0.035 },
  weight: 6,
  made_of: "fabric",
  stands: "floor",
  words: "bag, money bag, sports bag, holdall, gym bag, travel bag, black bag",
  parts: [
    // A soft roll with flat ends, seams around its ends and a zip on top.
    { parts: [{ lathe: [[0.1, 0], [0.122, 0.006], [0.131, 0.03], [0.136, 0.14], [0.138, 0.28], [0.135, 0.42], [0.131, 0.53], [0.122, 0.554], [0.1, 0.56], [0, 0.56]], oval: 1, round: 0.004, material: cloth }], at: [0.28, 0.135, 0], turn: [0, 0, 90] },
    { box: [0.53, 0.09, 0.25], round: 0.04, swell: 0.006, at: [0, 0, 0], material: cloth },
    each([-1, 1], x => ({ ring: [0.1315, 0.0032], at: [x * 0.262, 0.135, 0], turn: [0, 0, 90], material: strap })),
    { box: [0.46, 0.003, 0.034], round: 0.001, at: [0, 0.2715, 0], material: strap },
    each(56, i => ({ box: [0.0045, 0.0024, 0.007], round: 0.0008, at: [0.2255 - i * 0.0082, 0.2738, 0], grain: "z", material: "steel" })),
    { box: [0.012, 0.004, 0.01], round: 0.001, at: [0.18, 0.2755, 0], grain: "x", material: "steel" },
    { tube: [[0.178, 0.278, 0], [0.16, 0.2785, -0.004], [0.147, 0.2745, -0.012]], radius: 0.004, flat: 0.25, material: "steel" },
    // Two straps go around the bag and become the handles.
    each([-1, 1], z => [
      each([-1, 1], x => ({ tube: [[x * 0.125, 0.002, z * 0.03], [x * 0.125, 0.012, z * 0.112], [x * 0.125, 0.07, z * 0.1395], [x * 0.125, 0.15, z * 0.1405], [x * 0.124, 0.23, z * 0.112]], radius: 0.0175, flat: 0.12, material: strap })),
      { tube: [[-0.124, 0.215, z * 0.119], [-0.12, 0.285, z * 0.078], [-0.085, 0.352, z * 0.036], [0, 0.366, z * 0.022], [0.085, 0.352, z * 0.036], [0.12, 0.285, z * 0.078], [0.124, 0.215, z * 0.119]], radius: 0.0165, flat: 0.14, material: strap },
    ]),
    { box: [0.07, 0.034, 0.05], round: 0.012, at: [0, 0.347, 0], material: { of: "leather", color: "#1c1a19" } },
    // A pocket on the front.
    { box: [0.19, 0.11, 0.03], round: 0.013, swell: 0.006, at: [0, 0.075, -0.128], turn: [0, 4, 0], material: cloth },
    { box: [0.17, 0.005, 0.004], round: 0.001, at: [0, 0.158, -0.1375], grain: "x", material: "steel" },
  ],
})
