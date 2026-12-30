import { each, model } from "ichor"

const [w, h, d] = [0.14, 0.032, 0.21]
const cover = { of: "cloth", color: "#5a2420" } as const
const thick = 0.0026

export default model({
  size: [w, h, d],
  hold: { grip: "flat", thumb: "back", palm: "bottom" },
  weight: 0.6,
  made_of: "fabric",
  stands: "floor",
  body: "thin",
  words: "novel, diary, red book, closed book, old book",
  parts: [
    // It lies on its back cover, with the spine on the left.
    { box: [w - 0.007, thick, d], round: 0.0009, at: [-0.0035, 0, 0], material: cover },
    { box: [w - 0.007, thick, d], round: 0.0009, at: [-0.0035, h - thick, 0], material: cover },
    { parts: [{ outline: [[0, 0], [0.004, 0.001], [0.0075, 0.007], [0.0085, h / 2], [0.0075, h - 0.007], [0.004, h - 0.001], [0, h], [0, h - thick], [0.0028, h - thick - 0.001], [0.0052, h - 0.0085], [0.006, h / 2], [0.0052, 0.0085], [0.0028, thick + 0.001], [0, thick]], depth: d, round: 0.0005, at: [w / 2 - 0.0085, 0, 0], material: cover }] },
    // The pages: a rounded block with fine lines, and a ribbon.
    { box: [w - 0.014, h - 2 * thick, d - 0.008], round: 0.0015, at: [-0.0005, thick, 0], material: { of: "paper", color: "#ddd2b6" } },
    each(11, i => ({ box: [w - 0.0134, 0.00025, d - 0.0074], at: [-0.0005, thick + 0.0022 + i * 0.0022, 0], material: { of: "paper", color: "#a99c7e" } })),
    { tube: [[0.02, h - 0.007, -d / 2 + 0.02], [0.02, h - 0.0075, -d / 2 - 0.002], [0.021, h - 0.016, -d / 2 - 0.006], [0.024, 0.004, -d / 2 - 0.0045]], radius: 0.0022, flat: 0.12, material: { of: "cloth", color: "#b08a2e" } },
    // Gold on the front.
    { parts: [
      { outline: [[-0.054, -0.09], [0.054, -0.09], [0.054, 0.09], [-0.054, 0.09]], holes: [[[-0.0525, -0.0885], [0.0525, -0.0885], [0.0525, 0.0885], [-0.0525, 0.0885]]], depth: 0.0003, material: "brass" },
      { outline: [[0, -0.022], [0.013, 0], [0, 0.022], [-0.013, 0]], holes: [[[0, -0.0165], [-0.0097, 0], [0, 0.0165], [0.0097, 0]]], depth: 0.0003, at: [0, -0.02, 0], material: "brass" },
      { text: "THE HOUSE", height: 0.0092, at: [0, 0.049, 0], material: "brass" },
      { text: "BY THE LAKE", height: 0.0062, at: [0, 0.036, 0], material: "brass" },
    ], at: [-0.0045, h, 0], turn: [0, 90, 0] },
  ],
})
