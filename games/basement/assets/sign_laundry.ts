import { model } from "ichor"

export default model({
  size: [0.56, 0.16, 0.02],
  made_of: "metal",
  parts: [
    { box: [0.56, 0.16, 0.012], at: [0, 0, 0.004], material: { color: "#d8d2bf", rough: 0.7 } },
    { text: "LAUNDRY", height: 0.08, at: [0, 0.04, -0.004], material: { color: "#23211d" } },
  ],
})
