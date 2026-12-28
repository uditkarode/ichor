import { kind } from "ichor"

/** The sack over the head of whoever walks around down there. It is placed at [4.24, 0, -1], and its pose carries it along. */
export default kind({
  model: "sack",
  body: "thin",
  pose: ({ world }) => {
    const walker = world.thing("walker")
    const [x, y, z] = walker.at
    // The head is a bit in front of where someone stands.
    const way = (walker.heading * Math.PI) / 180
    return { slide: [x + Math.sin(way) * 0.1 - 4.24, y, -1 - z + Math.cos(way) * 0.1], turn: walker.heading }
  },
})
