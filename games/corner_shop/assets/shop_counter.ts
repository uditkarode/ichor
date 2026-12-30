import { model } from "ichor"

export default model({
  size: [2.2, 0.95, 0.6],
  made_of: "wood",
  parts: [
    { box: [2.1, 0.9, 0.52], at: [0, 0, 0.02], material: "#3d5a4c" },
    { box: [2.2, 0.05, 0.6], at: [0, 0.9, 0], material: "oak" },
  ],
})
