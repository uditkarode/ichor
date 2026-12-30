import { model } from "ichor"

const slot = (y: number) => ({ box: [0.3, 0.015, 0.035], at: [0, y, 0], material: { color: "#101412" } }) as const

export default model({
  size: [0.6, 1.8, 0.035],
  made_of: "metal",
  handle: [0.23, 1.02, -0.02],
  hinge: "left",
  parts: [
    { box: [0.58, 1.76, 0.02], at: [0, 0.04, 0], material: { color: "#5a6f69", metal: true, rough: 0.55 } },
    slot(1.55), slot(1.6), slot(1.65),
    { box: [0.02, 0.14, 0.035], at: [0.23, 0.95, 0], material: "steel" },
  ],
})
