import { game } from "ichor"

export default game({
  title: "The Basement",
  first: "wake",
  state: { power: false, carried: 0, placed: 0 },
  player: { walk: 1.7, run: 4, sneak: 0.9, view: "eyes", figure: "Male_Adult_05" },
})
