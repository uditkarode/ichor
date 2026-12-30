import { each, model } from "ichor"

const [w, h, d] = [0.44, 0.03, 0.31]
const ink = { color: "#2b3350", rough: 0.8 } as const
const page = { of: "paper", color: "#e6ddc3" } as const
/** Half a book, seen from its foot: the pages rise from the cover to a curve and fall into the fold. */
const half = [[0, 0.004], [0.208, 0.004], [0.2095, 0.0075], [0.204, 0.0145], [0.16, 0.0205], [0.1, 0.0255], [0.045, 0.0255], [0.014, 0.019], [0, 0.009]] as const

export default model({
  size: [w, h, d],
  hold: { grip: "two_hands", at: [0, 0.01, 0] },
  weight: 1.2,
  made_of: "fabric",
  stands: "floor",
  body: "thin",
  words: "open book, account book, logbook, register, record book, guest book",
  parts: [
    // The covers with corners of brass, and the pages that lie open.
    { box: [w, 0.004, d], round: 0.0014, material: { of: "leather", color: "#3a2417" } },
    each([-1, 1], x => each([-1, 1], z => ({ outline: [[0, 0], [0.03, 0], [0, 0.03]], depth: 0.0046, round: 0.0006, corners: 0.002, at: [x * (w / 2 + 0.0004), 0.0021, z * (d / 2 + 0.0004)], turn: [x > 0 ? (z > 0 ? 180 : 90) : (z > 0 ? 270 : 0), 90, 0], material: "brass" }))),
    { outline: half, depth: d - 0.014, round: 0.0006, material: page },
    { outline: half.map(([x, y]) => [-x, y] as const).reverse(), depth: d - 0.014, round: 0.0006, material: page },
    // Lines and columns, on the flat middle of each page.
    each([-1, 1], x => ({
      parts: [
        each(15, i => ({ box: [0.112, 0.00025, 0.0004], at: [0, 0, 0.108 - i * 0.0158], material: { color: "#8d9fb0", rough: 0.9 } })),
        each([-0.048, 0.016, 0.034], i => ({ box: [0.0005, 0.0003, 0.25], at: [i, 0, -0.004], material: { color: "#a8473a", rough: 0.9 } })),
        each(11, i => [
          { box: [0.022 + (i * 7 % 5) * 0.006, 0.0004, 0.0024], at: [0.014 - (0.022 + (i * 7 % 5) * 0.006) / 2 - 0.004, 0, 0.1035 - i * 0.0158], material: ink },
          { text: `${(i * 377 + 129) % 900 + 100}.${(i * 5) % 9}0`, height: 0.0052, at: [-0.0445, 0.0004, 0.1105 - i * 0.0158], turn: [0, 90, 0], material: ink },
        ]),
      ],
      at: [x * 0.12, 0.0236, 0], turn: [0, 0, x * -5.6],
    })),
    { tube: [[0.003, 0.0135, 0.15], [0.002, 0.0145, 0], [-0.004, 0.0165, -0.144], [-0.006, 0.006, -0.154], [-0.012, 0.002, -0.165]], radius: 0.0035, flat: 0.1, material: { of: "cloth", color: "#7b1d1a" } },
  ],
})
