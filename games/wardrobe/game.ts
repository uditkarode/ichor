import { game } from "ichor"
import { standardSettings } from "ichor/standard"
import { OPENING } from "./shared/camera.js"
import { outfit, PIECES } from "./shared/clothes.js"

export default game({
  title: "Wardrobe",
  first: "hall",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: { color: 0, aim: { ...OPENING }, height: OPENING.height },
  player: {
    view: "angle", pointer: false, figure: "bare_man", wear: outfit(PIECES, 0), wardrobe: [{ any: PIECES }],
    camera_far: OPENING.far, camera_turn: OPENING.turn, camera_down: OPENING.down, camera_fov: 34, camera_cut: false,
  },
  keys: {
    all: "1", light: "2", half: "3", jeans: "j", tee: "t", jacket: "k", color: "c",
    view: "v", reset: "r", lower: "q", raise: "e", pan: "right_click",
  },
})
