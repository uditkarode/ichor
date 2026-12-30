import { game } from "ichor"

export default game({
  title: "Wardrobe",
  first: "hall",
  state: {
    /** Whether the keys dress the other one. */
    other: false,
    /** The number of the color of the shirts in shared/clothes.ts. */
    color: 0,
  },
  // Not in git: this body has to lie in games/wardrobe/assets/figures/bare_man.
  player: {
    view: "angle", figure: "bare_man", wear: ["jeans", "tee", "jacket"], wardrobe: [{ any: ["jeans", "tee", "jacket"] }],
    camera_far: 3.6, camera_turn: 0, camera_down: 6, camera_fov: 34, camera_cut: false,
  },
  keys: { all: "1", light: "2", half: "3", jeans: "j", tee: "t", jacket: "k", color: "c", other: "x", turn: "right_click" },
  menu: { save: false },
})
