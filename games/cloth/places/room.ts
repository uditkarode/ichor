import { place, put, room } from "ichor"
import { COLORS, FABRICS, OVER_THE_LAMP } from "../shared/cloth.js"

/** Degrees that the view turns by over the whole picture, and how far it looks down. */
const [AROUND, OVER] = [220, 90]
const [LOWEST, HIGHEST] = [2, 62]

export default place({
  look: { from: "night", outside: "country", outside_loud: 0.4, exposed: 14, warmth: 0.5 },
  areas: { room: room("5.6x5 m", { height: 2.7, light: 0, walls: "#cfc6b6", ceiling: "#d8d2c6", floor: "oak", trim: "#d9d2c4", windows: [{ side: "west", wide: 1.3, high: 1.5, low: 0.85, shift: -0.5 }] }) },
  things: {
    // Near the wall, which shows the colored light and the shadows of the folds.
    table: put("round_table", { at: [0, 0, -1.55] }),
    lamp: put("globe_lamp", { on: "table" }),
    chair: put("chair", { at: [1.2, 0, -1.6], facing: 215 }),
    hooks: put("hook_rail", { in: "room", against: "north", height: 1.45, shift: 1.2 }),
    picture: put("painting", { in: "room", against: "north", height: 1.35, shift: -1.05 }),
    plant: put("potted_plant", { in: "room", corner: "north_west" }),
    books: put("bookcase", { in: "room", against: "east", shift: 0.3 }),
    armchair: put("armchair", { in: "room", corner: "south_west", facing: 40 }),
    reading_lamp: put("reading_lamp", { in: "room", corner: "south_east" }),
    cloth: put("cloth", { at: OVER_THE_LAMP }),
  },
  start: { at: [0, 0, 1], facing: "lamp" },
  on: {
    start({ world }) { world.camera.show("angle", { at: "lamp", far: 2.6, turn: -18, down: 35, fov: 40, seconds: 0 }) },
    press({ world, key }) {
      const s = world.state
      if (key === "pinch") world.grip("fingers", { by: "pointer" })
      if (key === "fabric") s.fabric = FABRICS[(FABRICS.indexOf(s.fabric) + 1) % FABRICS.length]!
      if (key === "color") s.color = (s.color + 1) % COLORS.length
      if (key === "drop") world.thing("cloth").put({ at: OVER_THE_LAMP })
    },
    release({ world, key }) { if (key === "pinch") world.release("fingers") },
    tick({ world, player }) {
      const p = world.pointer, { down } = world.camera
      if (!p || !player.isDown("turn")) return
      world.camera.orbit(-p.moved[0] * AROUND, Math.min(Math.max(down + p.moved[1] * OVER, LOWEST), HIGHEST) - down)
    },
  },
})
