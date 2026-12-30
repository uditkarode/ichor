import { model } from "ichor"

const china = { color: "#e6e4dc", rough: 0.14 } as const

export default model({
  size: [0.27, 0.024, 0.27],
  hold: { grip: "level" },
  weight: 0.6,
  made_of: "ceramic",
  stands: "floor",
  body: "thin",
  words: "dish, dinner plate, china plate, porcelain plate, white plate",
  parts: [
    { lathe: [[0.078, 0], [0.081, 0.0004], [0.082, 0.003], [0.1, 0.0065], [0.133, 0.0205], [0.135, 0.0226], [0.1335, 0.024], [0.131, 0.0236], [0.099, 0.0115], [0.088, 0.0066], [0.07, 0.0055], [0, 0.0055]], round: 0.0006, material: china },
    // Lines of blue around the rim, on its slope.
    { lathe: [[0.1262, 0.0218], [0.1282, 0.02265], [0.1281, 0.02295], [0.1261, 0.0221], [0.1262, 0.0218]], round: 0.0001, material: { color: "#24406e", rough: 0.14 } },
    { lathe: [[0.121, 0.01985], [0.1217, 0.02015], [0.1216, 0.02045], [0.1209, 0.02015], [0.121, 0.01985]], round: 0.0001, material: { color: "#24406e", rough: 0.14 } },
  ],
})
