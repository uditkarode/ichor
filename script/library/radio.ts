import { each, model } from "ichor"

const [w, h, d] = [0.3, 0.2, 0.125]
const front = -0.0525
const wood = "walnut"

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.1, 0] },
  weight: 2.5,
  made_of: "wood",
  stands: "floor",
  words: "old radio, vintage radio, music player, tuner",
  parts: [
    // A case of wood with a round-cornered front, on four feet.
    { outline: [[-w / 2, 0.01], [w / 2, 0.01], [w / 2, 0.198], [-w / 2, 0.198]], holes: [[[-w / 2 + 0.012, 0.022], [w / 2 - 0.012, 0.022], [w / 2 - 0.012, 0.186], [-w / 2 + 0.012, 0.186]]], depth: 0.112, corners: 0.024, round: 0.003, at: [0, 0, 0.0055], grain: "x", material: wood },
    { box: [w - 0.02, 0.17, 0.008], at: [0, 0.02, 0.054], material: { of: "plastic", color: "#2a211a", rough: 0.7 } },
    each([-1, 1], x => each([-1, 1], z => ({ lathe: [[0.008, 0], [0.01, 0.011]], at: [x * 0.12, 0, z * 0.036 + 0.004], material: "brass" }))),
    // Cloth over the speaker, and bars of brass across it.
    { box: [0.158, 0.164, 0.006], at: [0.058, 0.022, front + 0.012], material: { of: "cloth", color: "#8c7a52" } },
    { cylinder: [0.062, 0.002], round: 0.001, at: [0.058, 0.104, front + 0.0105], turn: [0, -90, 0], material: { of: "cloth", color: "#7d6c47" } },
    each(6, i => ({ box: [0.154, 0.0032, 0.004], round: 0.0012, at: [0.058, 0.035 + i * 0.0265, front + 0.007], material: "brass" })),
    { box: [0.006, 0.164, 0.01], round: 0.0015, at: [-0.0235, 0.022, front + 0.009], material: "brass" },
    // The scale with its needle, and two knobs.
    { box: [0.112, 0.164, 0.008], at: [-0.0825, 0.022, front + 0.012], material: { of: "plastic", color: "#2b2622", rough: 0.35 } },
    { box: [0.094, 0.054, 0.002], round: 0.0008, at: [-0.0815, 0.122, front + 0.0075], material: { color: "#f0dca8", rough: 0.35, glow: 700 } },
    { outline: [[-0.051, 0], [0.051, 0], [0.051, 0.062], [-0.051, 0.062]], holes: [[[-0.0465, 0.0045], [0.0465, 0.0045], [0.0465, 0.0575], [-0.0465, 0.0575]]], depth: 0.005, corners: 0.003, round: 0.001, at: [-0.0815, 0.118, front + 0.0055], material: "brass" },
    each(17, i => ({ box: [0.0007, i % 4 === 0 ? 0.009 : 0.0055, 0.0006], at: [-0.0415 - i * 0.005, 0.144, front + 0.0062], material: { color: "#2b1c10" } })),
    each(["88", "92", "96", "100", "106"], (text, i) => ({ text, height: 0.0058, at: [-0.0415 - i * 0.02, 0.156, front + 0.0066], material: { color: "#2b1c10" } })),
    { box: [0.001, 0.046, 0.0008], at: [-0.0735, 0.126, front + 0.0054], material: { color: "#c0281a", rough: 0.4 } },
    each([-0.054, -0.109], x => ({ parts: [
      { lathe: [[0.0195, 0], [0.0195, 0.003], [0.0165, 0.0045], [0.0158, 0.015], [0.0135, 0.0175], [0, 0.0175]], round: 0.0008, material: { of: "plastic", color: "#d8cba4", rough: 0.3 } },
      each(20, i => ({ parts: [{ box: [0.0014, 0.009, 0.0012], round: 0.0005, at: [0, 0.0045, -0.0163], material: { of: "plastic", color: "#c4b68c", rough: 0.35 } }], turn: [i * 18, 0, 0] })),
      { lathe: [[0.01, 0.0172], [0.01, 0.0186], [0, 0.0188]], material: "brass" },
      { box: [0.0012, 0.0004, 0.006], at: [0, 0.0187, 0.0062], material: { color: "#2b1c10" } },
    ], at: [x, 0.07, front + 0.0085], turn: [0, -90, 0] })),
    each(3, i => ({ box: [0.018, 0.0075, 0.01], round: 0.0016, at: [-0.0595 - i * 0.022, 0.033, front + 0.0055], material: { of: "plastic", color: "#d8cba4", rough: 0.3 } })),
    { tube: [[0.128, 0.19, 0.045], [-0.1, 0.1995, 0.045]], radius: 0.0011, material: "steel" },
  ],
})
