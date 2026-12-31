import { room } from "ichor"

export const hall = room("9x9 m", {
  walls: "#878889", ceiling: "#e1e2de", floor: "#6d645b", trim: "#838385", height: 4.55, light: 0,
  windows: [
    // Keep the daylight above the wearer so the back of the jacket stays visible on a turn.
    { side: "west", wide: 6, low: 2.85, high: 1.5, shift: 1 },
    { side: "south", wide: 4, low: 3, high: 1.35, shift: -1.5 },
    { side: "north", wide: 4, low: 3, high: 1.35, shift: -1.5 },
    { side: "east", wide: 3, low: 3.1, high: 1.25 },
  ],
})
