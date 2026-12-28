import { kind } from "ichor"
import type { Room } from "../shared/rooms.js"

export default kind({
  model: "gallery_lamp",
  body: "thin",
  state: { room: "main" as Room },
  pose: ({ self, world }) => ({ lit: world.thing(`switch_${self.room}`).on }),
})
