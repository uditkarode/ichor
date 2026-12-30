import { model } from "ichor"

/** A wall in the middle of a room, for more paintings. It is also something to hide behind. */
export default model({
  size: [0.32, 2.45, 3.2],
  made_of: "plaster",
  parts: [
    { box: [0.28, 0.08, 3.16], material: { color: "#101113", rough: 0.6 } },
    { box: [0.32, 2.37, 3.2], round: 0.006, at: [0, 0.08, 0], material: "wall_blue" },
  ],
})
