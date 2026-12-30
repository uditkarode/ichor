import { model } from "ichor"

/** A round rug of undyed wool, which shows the colored light that falls to the floor. */
export default model({
  size: [2.2, 0.014, 2.2],
  weight: 7,
  made_of: "fabric",
  stands: "rug",
  body: "thin",
  parts: [{ lathe: [[1.1, 0], [1.1, 0.011], [1.09, 0.014], [0, 0.014]], round: 0.003, material: { of: "cloth", color: "#cfc4ae", fabric: "wool" } }],
})
