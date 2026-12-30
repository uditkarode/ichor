import { each, model } from "ichor"

const [w, h, d] = [0.3, 0.38, 0.0085]
const black = { color: "#121314", rough: 0.5 } as const
/** A triangle with its middle at the height of its center of mass. */
const triangle = (r: number, y: number) => [[-r * 0.866, y - r / 2], [r * 0.866, y - r / 2], [0, y + r]] as const

export default model({
  size: [w, h, d],
  hold: { grip: "flat", thumb: "top", palm: "back" },
  weight: 0.5,
  made_of: "metal",
  stands: "floor",
  words: "danger sign, high voltage sign, hazard sign, sign, yellow sign",
  parts: [
    { outline: [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]], depth: 0.003, corners: 0.014, round: 0.0008, at: [0, 0, d / 2 - 0.004], material: { color: "#d9a514", rough: 0.4 } },
    { outline: [[-0.142, 0.008], [0.142, 0.008], [0.142, h - 0.008], [-0.142, h - 0.008]], holes: [[[-0.137, 0.013], [0.137, 0.013], [0.137, h - 0.013], [-0.137, h - 0.013]]], depth: 0.0006, corners: 0.008, at: [0, 0, d / 2 - 0.0057], material: black },
    { outline: triangle(0.142, 0.197), holes: [triangle(0.108, 0.197)], depth: 0.0006, corners: 0.012, at: [0, 0, d / 2 - 0.0057], material: black },
    { outline: [[-0.004, 0.274], [0.026, 0.2], [0.006, 0.206], [0.014, 0.166], [0.024, 0.169], [0.007, 0.147], [-0.007, 0.173], [0.002, 0.17], [-0.019, 0.222], [0.001, 0.216]].map(([x, y]) => [-x!, y!] as const), depth: 0.0006, corners: 0.0006, at: [0, 0.002, d / 2 - 0.0057], material: black },
    { text: "DANGER", height: 0.034, at: [0, 0.066, d / 2 - 0.0056], material: black },
    { text: "HIGH VOLTAGE", height: 0.0185, at: [0, 0.032, d / 2 - 0.0056], material: black },
    each([-1, 1], x => each([0.02, h - 0.02], y => ({ parts: [{ lathe: [[0.0058, 0], [0.0052, 0.0016], [0.003, 0.0024], [0, 0.0026]], material: "steel" }, { box: [0.0078, 0.0004, 0.0012], at: [0, 0.0022, 0], turn: [30 * x + y * 90, 0, 0], material: black }], at: [x * 0.124, y, d / 2 - 0.0056], turn: [0, -90, 0] }))),
    each([-1, 1], x => ({ box: [0.02, h * 0.7, 0.003], at: [x * 0.09, h * 0.15, d / 2 - 0.0015], material: "steel" })),
  ],
})
