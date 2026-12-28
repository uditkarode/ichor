import { game } from "ichor"

export default game({
  title: "After Closing",
  first: "museum",
  state: {
    tries: 0,
    /** What Ines does for the player. */
    help: "none" as "none" | "lights" | "phone" | "tins",
    mask: false, portrait: false, diamond: false,
    seen: 0,
    /** They are on their way out, and how long it took them. */
    leaving: false, took: 0,
  },
  player: { view: "angle", figure: "Male_Adult_10_hood", label: "Rafe", click_to_walk: true, camera_far: 21, walk: 1.9, run: 3.9, sneak: 1.1, reach: 1.7 },
})
