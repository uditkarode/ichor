import { model } from "ichor"

export default model({
  size: [0.52, 0.95, 0.52],
  made_of: "plaster",
  parts: [
    { box: [0.52, 0.06, 0.52], round: 0.008, material: { of: "plaster", color: "#e4e0d6" } },
    { box: [0.44, 0.84, 0.44], round: 0.006, at: [0, 0.06, 0], material: { of: "plaster", color: "#efece4" } },
    { box: [0.5, 0.05, 0.5], round: 0.008, at: [0, 0.9, 0], material: { of: "walnut" } },
  ],
})
