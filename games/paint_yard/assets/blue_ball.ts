import { model } from "ichor"
import { BLUE } from "../shared/colors.js"

export default model({ size: [0.05, 0.05, 0.05], words: "blue ball of paint", parts: [{ ball: 0.025, at: [0, 0.025, 0], material: { color: BLUE, rough: 0.15, glow: 6 } }] })
