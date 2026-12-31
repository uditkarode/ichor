import { place, put } from "ichor"
import { FULL, moveCamera, reframe, SIDE } from "../shared/camera.js"
import { hall } from "../shared/room.js"

export default place({
  look: { from: "overcast", wind: 0, outside: "none" },
  areas: { hall },
  things: { gray_coat: put("gray_coat", { at: [SIDE, 0, 0], facing: "south" }) },
  start: { at: [-SIDE, 0, 0], facing: 180 },
  on: {
    start({ world, player }) {
      world.camera.orbit(0, 0, { ...world.state.aim, right: SIDE })
      player.act("phone", { seconds: 86400 })
    },
    tick: moveCamera,
    press(e) {
      if (e.key === "view" || e.key === "reset") return reframe(e, e.key === "reset", FULL)
      if (e.key === "coat") {
        const on = e.player.wears.some(w => w.garment === "overcoat")
        e.player.wear(on ? ["leggings", "tee"] : ["leggings", "tee", "overcoat"])
      }
    },
  },
})
