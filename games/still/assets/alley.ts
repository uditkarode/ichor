import { base } from "ichor"

export default base({
  file: "alley/alley.gltf",
  about: "A back alley between brick houses, with a gate at its south end, and a small court with a tree and a painted wall at its north end.",
  start: { at: "alley.south", facing: "north" },
  areas: {
    alley: { from: [-2.1, -5], to: [2, 4.4], floor: 0, spots: { south: [-0.1, 3.7], north: [0, -4.4] } },
    court: { from: [-3.4, -14.1], to: [3.8, -5], floor: 0 },
  },
  credit: "Hidden Alley by Poly Haven, CC0, https://blog.polyhaven.com/hidden-alley/",
})
