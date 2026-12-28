import { game } from "ichor"

export default game({
  title: "Paint at dusk",
  first: "yard",
  player: { walk: 2.4, run: 5 },
  keys: { fire: "click", bomb: "right_click", begin: "space" },
  state: {
    begun: false,
    /** The wave that is on, from 1, and the second when the next one comes. */
    wave: 0,
    next_wave: 0,
    points: 0,
    hits: 0,
    bombs: 3,
    /** Seconds of the last shot, of the last one that hit, and of the last paint on the player. */
    fired: -9,
    marked: -9,
    stained: -9,
    shots: 0,
    good: 0,
  },
})
