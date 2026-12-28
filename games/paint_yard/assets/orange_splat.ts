import { model } from "ichor"
import { ORANGE } from "../shared/colors.js"
import { splash } from "../shared/splat.js"

export default model({ size: [0.32, 0.004, 0.32], words: "orange splash of paint", parts: splash(ORANGE) })
