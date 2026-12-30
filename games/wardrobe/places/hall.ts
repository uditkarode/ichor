import { place, put, room } from "ichor"
import { COLORS, OUTFITS, PIECES } from "../shared/clothes.js"

/** Degrees that the view turns by over the whole picture, and how far it looks down. */
const [AROUND, OVER] = [220, 60]
const [LOWEST, HIGHEST] = [2, 60]

export default place({
  areas: { hall: room("14x14 m", { walls: "#9a958a", floor: "oak", height: 3, light: 1800 }) },
  things: { ann: put("ann", { at: "hall.middle", patrol: ["hall.north", "hall.east", "hall.south", "hall.west"], wait: 2 }) },
  start: { at: [-1, 0, 2.5], facing: 180 },
  on: {
    tick({ world, player }) {
      const p = world.pointer, { down } = world.camera
      if (p && player.isDown("turn")) world.camera.orbit(-p.moved[0] * AROUND, Math.min(Math.max(down + p.moved[1] * OVER, LOWEST), HIGHEST) - down)
    },
    press({ world, player, key }) {
      const s = world.state, who = s.other ? world.thing("ann") : player
      if (key === "other") s.other = !s.other
      const outfit = OUTFITS[key], piece = PIECES.find(p => p === key)
      if (outfit) who.wear(outfit)
      if (piece) who.wear(who.wears.some(w => w.garment === piece) ? who.wears.filter(w => w.garment !== piece) : [...who.wears, piece])
      if (key === "color") s.color = (s.color + 1) % COLORS.length
      if (key === "color" || piece === "tee" || outfit) who.wear(who.wears.map(w => (w.garment === "tee" ? { ...w, dye: COLORS[s.color]! } : w)))
    },
  },
})
