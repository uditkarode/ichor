import { game } from "ichor"
import { standardSettings } from "ichor/standard"
import { FULL } from "./shared/camera.js"

export default game({
  title: "Wardrobe · Gray coat",
  first: "hall",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: { aim: { ...FULL, turn: 0 }, height: FULL.height },
  player: {
    view: "angle", pointer: false, figure: "reader", wear: ["leggings", "tee", "overcoat"],
    wardrobe: [["leggings", "tee"]],
    camera_far: FULL.far, camera_turn: 0, camera_down: FULL.down, camera_fov: 34, camera_cut: false,
  },
  keys: { coat: "k", view: "v", reset: "r", lower: "q", raise: "e", pan: "right_click" },
})
