import { place, put, room } from "ichor"
import { COLORS, FABRICS } from "../shared/cloth.js"

/** Degrees that the view turns by over the whole picture, and how far it looks down. */
const [AROUND, OVER] = [220, 90]
const [LOWEST, HIGHEST] = [2, 62]

export default place({
  look: { from: "night", outside: "country", outside_loud: 0.4, adapts: 0.7, warmth: 0.5 },
  areas: { room: room("5.6x5 m", { height: 2.7, light: 0, walls: "#cfc6b6", ceiling: "#d8d2c6", floor: "oak", trim: "#d9d2c4", windows: [{ side: "west", wide: 1.3, high: 1.5, low: 0.85, shift: -0.5 }] }) },
  things: {
    table: put("round_table", { at: [0, 0, 0] }),
    lamp: put("globe_lamp", { on: "table" }),
    chair: put("chair", { at: [1.15, 0, -0.75], facing: 235 }),
    hooks: put("hook_rail", { in: "room", against: "north", height: 1.62, shift: 0.55 }),
    armchair: put("armchair", { in: "room", corner: "north_west", facing: 130 }),
    picture: put("painting", { in: "room", against: "north", height: 1.35, shift: -0.95 }),
    plant: put("potted_plant", { in: "room", corner: "north_east" }),
    books: put("bookcase", { in: "room", against: "east", shift: 0.3 }),
    cloth: put("cloth", { at: [0, 1.5, 0] }),
  },
  start: { at: [0, 0, 1.6], facing: "lamp" },
  on: {
    start({ world }) { world.camera.show("angle", { at: "lamp", far: 2.7, turn: -18, down: 14, fov: 40, seconds: 0 }) },
    press({ world, key }) {
      const s = world.state
      if (key === "pinch") world.grip("fingers", { by: "pointer" })
      if (key === "fabric") s.fabric = FABRICS[(FABRICS.indexOf(s.fabric) + 1) % FABRICS.length]!
      if (key === "color") s.color = (s.color + 1) % COLORS.length
      if (key === "drop") world.thing("cloth").put({ at: [0, 1.5, 0] })
    },
    release({ world, key }) { if (key === "pinch") world.release("fingers") },
    tick({ world, player }) {
      const p = world.pointer, c = world.camera
      if (!p || !player.isDown("turn")) return
      world.camera.show("angle", { turn: c.turn - p.moved[0] * AROUND, down: Math.min(Math.max(c.down + p.moved[1] * OVER, LOWEST), HIGHEST), seconds: 0 })
    },
  },
})
