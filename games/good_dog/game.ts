import { game } from "ichor"

export default game({
  title: "Good Dog",
  first: "yard",
  state: { brought: 0 },
  player: { walk: 1.5, run: 4, throws: 8 },
})
