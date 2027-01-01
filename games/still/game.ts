import { game } from "ichor"
import { standardSettings } from "ichor/standard"

export default game({
  title: "Still",
  first: "alley",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: {
    /** The number of the hour in shared/hours.ts. */
    hour: 0,
    /** When the player touched the light. */
    opened: -1,
  },
  player: { view: "eyes", figure: "Female_Adult_01", walk: 1.2, run: 2.6 },
  keys: { hour: "t" },
})
