import { game } from "ichor"
import { standardSettings } from "ichor/standard"

export default game({
  title: "Night at the café",
  first: "cafe",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("pause"),
  state: { reading: true, typing: false, typed: "", seen: 0, took: 0 },
  player: { view: "eyes" },
  keys: { whistle: "f" },
})
