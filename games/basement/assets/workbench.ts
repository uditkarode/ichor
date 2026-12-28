import { model } from "ichor"

const leg = (x: number, z: number) => ({ box: [0.08, 0.84, 0.08], at: [x, 0, z], material: "pine" }) as const

export default model({
  size: [1.6, 0.9, 0.65],
  parts: [
    { box: [1.6, 0.06, 0.65], at: [0, 0.84, 0], material: "oak" },
    leg(-0.74, -0.26), leg(0.74, -0.26), leg(-0.74, 0.26), leg(0.74, 0.26),
    { box: [1.45, 0.03, 0.55], at: [0, 0.25, 0], material: "pine" },
  ],
})
