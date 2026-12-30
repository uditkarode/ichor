import { model } from "ichor"

export default model({
  size: [0.6, 0.8, 0.14],
  made_of: "metal",
  parts: [
    { box: [0.6, 0.8, 0.05], at: [0, 0, 0.045], material: { color: "#5d6660", metal: true, rough: 0.55 } },
    { box: [0.03, 0.8, 0.14], at: [-0.285, 0, 0], material: { color: "#5d6660", metal: true, rough: 0.55 } },
    { box: [0.03, 0.8, 0.14], at: [0.285, 0, 0], material: { color: "#5d6660", metal: true, rough: 0.55 } },
    { box: [0.6, 0.03, 0.14], material: { color: "#5d6660", metal: true, rough: 0.55 } },
    { box: [0.6, 0.03, 0.14], at: [0, 0.77, 0], material: { color: "#5d6660", metal: true, rough: 0.55 } },
    { box: [0.1, 0.24, 0.02], at: [-0.17, 0.2, 0.01], material: { color: "#16181a", rough: 0.7 } },
    { box: [0.1, 0.24, 0.02], at: [0, 0.2, 0.01], material: { color: "#16181a", rough: 0.7 } },
    { box: [0.1, 0.24, 0.02], at: [0.17, 0.2, 0.01], material: { color: "#16181a", rough: 0.7 } },
    { box: [0.4, 0.13, 0.01], at: [0, 0.56, 0.015], material: { color: "#d8b21a", rough: 0.6 } },
  ],
})
