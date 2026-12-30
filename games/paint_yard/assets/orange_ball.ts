import { model } from "ichor"
import { ORANGE } from "../shared/colors.js"

export default model({ size: [0.05, 0.05, 0.05], weight: 0.07, made_of: "rubber", words: "orange ball of paint", parts: [{ ball: 0.025, at: [0, 0.025, 0], material: { color: ORANGE, rough: 0.15, glow: 6 } }] })
