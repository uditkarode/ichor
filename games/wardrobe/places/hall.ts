import { place, put } from "ichor"
import { hall } from "../shared/room.js"
import { moveCamera, reframe, SIDE } from "../shared/camera.js"
import { COLORS, outfit, OUTFITS, PIECES } from "../shared/clothes.js"

export default place({
  look: { from: "overcast", wind: 0, outside: "none" },
  areas: { hall },
  things: { varsity_jacket: put("varsity_jacket", { at: [SIDE, 0, 0], facing: "south" }) },
  start: { at: [-SIDE, 0, 0], facing: 180 },
  on: {
    start({ world }) { world.camera.orbit(0, 0, { ...world.state.aim, right: SIDE }) },
    tick: moveCamera,
    press(e) {
      const { world, player, key } = e
      const s = world.state
      if (key === "view" || key === "reset") return reframe(e, key === "reset")
      const preset = OUTFITS[key], piece = PIECES.find(p => p === key)
      if (!preset && !piece && key !== "color") return
      if (key === "color") s.color = (s.color + 1) % COLORS.length
      const names = player.wears.map(w => w.garment)
      if (piece) {
        const i = names.indexOf(piece)
        if (i >= 0) names.splice(i, 1)
        else names.push(piece)
      }
      player.wear(outfit(preset ?? names, s.color))
    },
  },
})
