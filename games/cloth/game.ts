import { game } from "ichor"
import { standardSettings } from "ichor/standard"
import type { Fabric } from "ichor"

export default game({
  title: "Cloth",
  first: "room",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: {
    fabric: "silk" as Fabric,
    /** The number of its color in shared/cloth.ts. */
    color: 0,
  },
  player: { view: "angle", figure: "none", pointer: true, camera_cut: false },
  keys: { pinch: "click", turn: "right_click", fabric: "f", color: "c", drop: "r" },
})
