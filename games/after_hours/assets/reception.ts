import { model } from "ichor"

export default model({
  size: [2.6, 1.08, 0.8],
  made_of: "wood",
  parts: [
    { box: [2.5, 0.08, 0.68], at: [0, 0, 0.02], material: { color: "#101113", rough: 0.6 } },
    { box: [2.56, 0.93, 0.74], round: 0.006, at: [0, 0.08, 0.01], material: "walnut" },
    { box: [2.6, 0.07, 0.8], round: 0.012, at: [0, 1.01, 0], material: "marble_01" },
    { text: "TICKETS", height: 0.14, at: [0, 0.5, -0.365], material: { of: "brass", color: "#d2a24a", rough: 0.25 } },
  ],
})
