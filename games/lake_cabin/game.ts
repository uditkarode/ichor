import { game } from "ichor"

export default game({
  title: "The Lantern at the Lake",
  first: "lake",
  state: { read: false, cold: false },
  player: { walk: 2, run: 4.5 },
})
