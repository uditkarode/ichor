import { model } from "ichor"

const post = (x: number, z: number) => ({ box: [0.04, 1.8, 0.04], at: [x, 0, z], material: "iron" }) as const
const board = (y: number) => ({ box: [1.2, 0.03, 0.42], at: [0, y, 0], material: "steel" }) as const

export default model({
  size: [1.2, 1.8, 0.42],
  top: 1.03,
  parts: [post(-0.58, -0.19), post(0.58, -0.19), post(-0.58, 0.19), post(0.58, 0.19), board(0.15), board(1.0), board(1.6)],
})
