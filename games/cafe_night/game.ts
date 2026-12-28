import { game } from "ichor"

export default game({
  title: "Night at the café",
  first: "cafe",
  state: { reading: true, typing: false, typed: "", seen: 0, took: 0 },
  player: { view: "eyes" },
  keys: { whistle: "f" },
})
