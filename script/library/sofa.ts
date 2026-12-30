import { each, model } from "ichor"

const cloth = { of: "cloth", color: "#5d6a63" } as const
const [w, h, d] = [2, 0.82, 0.9]

export default model({
  size: [w, h, d],
  top: 0.44,
  weight: 45,
  made_of: "fabric",
  stands: "floor",
  seat: [0, 0.44, -0.09],
  words: "couch, settee, green sofa",
  parts: [
    each([-1, 1], x => each([-1, 1], z => ({ tube: [[x * (w / 2 - 0.13), 0.14, z * (d / 2 - 0.12)], [x * (w / 2 - 0.1), 0, z * (d / 2 - 0.09)]], radius: [0.022, 0.012], material: "walnut" }))),
    { box: [w - 0.08, 0.14, d - 0.06], round: 0.02, at: [0, 0.13, 0], material: cloth },
    { box: [w - 0.14, 0.5, 0.16], round: 0.05, at: [0, 0.2, d / 2 - 0.1], turn: [0, 6, 0], material: cloth },
    each([-1, 1], x => ({ box: [0.13, 0.44, d - 0.05], round: 0.045, swell: 0.012, at: [x * (w / 2 - 0.075), 0.15, -0.005], material: cloth })),
    // Three cushions to sit on, three for the back with a seam around them, and two small ones.
    each([-1, 0, 1], i => [
      { box: [0.57, 0.15, 0.68], round: 0.045, swell: 0.03, at: [i * 0.578, 0.265, -0.09], material: cloth },
      { box: [0.56, 0.4, 0.15], round: 0.055, swell: 0.045, at: [i * 0.576, 0.42, d / 2 - 0.255], turn: [0, 13, 0], material: cloth },
    ]),
    { box: [0.4, 0.4, 0.05], round: 0.024, swell: 0.055, at: [0.68, 0.425, -0.1], turn: [-14, 24, 6], material: { of: "cloth", color: "#b98a3a" } },
    { box: [0.38, 0.38, 0.05], round: 0.024, swell: 0.055, at: [-0.7, 0.425, -0.1], turn: [12, 22, -4], material: { of: "cloth", color: "#33403f" } },
  ],
})
