import { game } from "ichor"
import type { Fabric } from "ichor"

export default game({
  title: "Cloth",
  first: "room",
  state: {
    fabric: "silk" as Fabric,
    /** The number of its color in shared/cloth.ts. */
    color: 0,
  },
  player: { view: "angle", figure: "none", pointer: true, camera_cut: false },
  keys: { pinch: "click", turn: "right_click", fabric: "f", color: "c", drop: "r" },
  menu: { save: false },
})
