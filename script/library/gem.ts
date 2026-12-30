import { each, model } from "ichor"

export default model({
  size: [0.05, 0.044, 0.05],
  hold: { grip: "around", thumb: "top" },
  weight: 0.05,
  made_of: "glass",
  stands: "floor",
  body: "thin",
  words: "jewel, emerald, green gem, diamond, crystal, gemstone",
  parts: [
    // A cut stone with a flat top and a point below, in a ring with four claws.
    { lathe: [[0, 0.0035], [0.0115, 0.0155], [0.0248, 0.0305], [0.0248, 0.0318], [0.0205, 0.038], [0.0148, 0.0415], [0, 0.0415]], round: 0.0002, sides: 10, material: { of: "glass", color: "#0f8a55" } },
    { lathe: [[0.0118, 0], [0.0125, 0.001], [0.0122, 0.003], [0.0105, 0.0035], [0.009, 0.0025], [0.009, 0], [0.0118, 0]], round: 0.0004, material: "brass" },
    each(4, i => ({ parts: [{ tube: [[0, 0.002, -0.0108], [0, 0.012, -0.0125], [0, 0.022, -0.0192]], radius: [0.0011, 0.0009, 0.0013], material: "brass" }], turn: [i * 90 + 45, 0, 0] })),
  ],
})
