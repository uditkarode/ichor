import { game } from "ichor"
import { standardSettings } from "ichor/standard"
import { FRONT, OUTFIT } from "./shared/visitor.js"

export default game({
  title: "Wardrobe · Alley",
  first: "alley",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: { hour: 0, aim: { ...FRONT, turn: 0 }, height: FRONT.height },
  player: {
    view: "angle", pointer: false, figure: "visitor", wear: OUTFIT,
    camera_far: FRONT.far, camera_turn: 0, camera_down: FRONT.down, camera_fov: 29, camera_cut: false,
  },
  keys: { hour: "t", view: "v", reset: "r", lower: "q", raise: "e", pan: "right_click" },
})
