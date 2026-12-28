import type { Part } from "ichor"
import { BOARDS, row, shelf } from "./shelf.js"

const box = (x: number, y: number): Part[] => [
  { box: [0.4, 0.26, 0.29], round: 0.003, at: [x, y, 0], material: { of: "paper", color: "#9a7a52" } },
  { box: [0.41, 0.05, 0.3], round: 0.003, at: [x, y + 0.22, 0], material: { of: "paper", color: "#8a6b45" } },
  { box: [0.14, 0.07, 0.002], at: [x, y + 0.09, -0.146], material: "paper" },
]
const [first = 0, second = 0, third = 0, fourth = 0, fifth = 0] = BOARDS

export default shelf([...box(-0.23, first), ...box(0.21, first), ...row(second, 11, 5), ...row(third, 6, 2), ...box(0.22, third), ...row(fourth, 11, 7), ...box(-0.2, fifth)])
