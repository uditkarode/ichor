import { model } from "ichor"
export default model({
  size: [0.06, 1.45, 2.2],
  made_of: "metal",
  body: "thin",
  parts: [
    { box: [0.06, 0.66, 1.05], at: [-0.03, 0.29, 0.55], material: "#aaaaaa" },
    { box: [0.06, 0.42, 0.06], at: [-0.03, 0.93, 0.09], material: "#222222" },
    { box: [0.06, 0.42, 0.06], at: [-0.03, 0.93, 1], material: "#222222" },
    { box: [0.06, 0.05, 0.95], at: [-0.03, 1.35, 0.55], material: "#222222" },
  ],
})
