import { game } from "ichor"
import { standardSettings } from "ichor/standard"
import type { Item } from "./shared/items.js"

export default game({
  title: "After Hours",
  first: "museum",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: {
    begun: false,
    tries: 0,
    /** What Ines does for the player. */
    help: "none" as "none" | "lights" | "phone" | "tins",
    taken: [] as readonly Item[],
    /** How often a guard has seen the player. */
    seen: 0,
    /** The alarm rings until then. */
    alarm_until: -1,
    alarms: 0,
    told_lasers: false,
    /** They are on their way out, and how long it took them. */
    leaving: false,
    took: 0,
  },
  player: { view: "angle", figure: "Male_Scan_walks_hoodie", label: "Rafe", click_to_walk: true, camera_far: 17, camera_down: 42, camera_cut: 2.5, walk: 2, run: 4, sneak: 1.15, reach: 1.7 },
})
