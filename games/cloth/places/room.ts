import { place, put, room } from "ichor"
import { COLORS, FABRICS, OVER_THE_LAMP } from "../shared/cloth.js"

/** Degrees that the view turns by over the whole picture, and how far it looks down. */
const [AROUND, OVER] = [220, 90]
const [LOWEST, HIGHEST] = [2, 62]

export default place({
  // The last light of the day comes in from the side. It shows the folds where the lamp does not, and all colors as they are.
  look: { from: "dusk", sun: { height: -2 }, outside: "country", outside_loud: 0.4, warmth: 0.5 },
  areas: { room: room("5.6x5 m", { height: 2.7, light: 0, walls: "#ddd6c8", ceiling: "#d8d2c6", floor: "oak", trim: "#d9d2c4", windows: [{ side: "west", wide: 1.7, high: 1.6, low: 0.75, shift: -1 }] }) },
  things: {
    // Near the wall, which shows the colored light and the shadows of the folds.
    table: put("round_table", { at: [0, 0, -1.85] }),
    lamp: put("globe_lamp", { on: "table" }),
    rug: put("pale_rug", { at: [0.1, 0, -1.35] }),
    chair: put("chair", { at: [1.2, 0, -1.6], facing: 215 }),
    hooks: put("hook_rail", { in: "room", against: "north", height: 1.2, shift: 0.85 }),
    picture: put("painting", { in: "room", against: "north", height: 1.35, shift: -1.05 }),
    plant: put("potted_plant", { in: "room", corner: "north_west" }),
    books: put("bookcase", { in: "room", against: "east", shift: 0.3 }),
    armchair: put("armchair", { in: "room", corner: "south_west", facing: 40 }),
    cloth: put("cloth", { at: OVER_THE_LAMP }),
  },
  start: { at: [0, 0, 1], facing: "lamp" },
  on: {
    start({ world }) { world.camera.show("angle", { at: "lamp", far: 2, turn: -24, down: 35, fov: 40, seconds: 0 }) },
    press({ world, key }) {
      const s = world.state
      if (key === "pinch") world.grip("fingers", { by: "pointer", strength: 10 })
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
