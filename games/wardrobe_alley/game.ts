import { game } from "ichor"
import { BASE, COATED, FRONT } from "./shared/visitor.js"

export default game({
  title: "Wardrobe · Alley",
  first: "alley",
  state: { hour: 0, aim: { ...FRONT, turn: 0 }, height: FRONT.height },
  player: {
    view: "angle", pointer: false, figure: "visitor", wear: COATED, wardrobe: [BASE],
    camera_far: FRONT.far, camera_turn: 0, camera_down: FRONT.down, camera_fov: 34, camera_cut: false,
  },
  keys: { coat: "k", hour: "t", view: "v", reset: "r", lower: "q", raise: "e", pan: "right_click" },
  menu: { save: false },
})
