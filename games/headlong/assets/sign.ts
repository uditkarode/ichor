import { mesh, model } from "ichor"
export default model({
  size: [1, 1, 0.01],
  parts: [
    mesh({
      positions: [
        [-0.5, -0.5, 0],
        [0.5, -0.5, 0],
        [0.5, 0.5, 0],
        [-0.5, 0.5, 0],
      ],
      uvs: [
        [0, 1],
        [1, 1],
        [1, 0],
        [0, 0],
      ],
      indices: [0, 1, 2, 0, 2, 3],
      material: "#ffffff",
    }),
  ],
  made_of: "metal",
  body: "thin",
})
