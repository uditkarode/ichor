import { place, put, room } from "ichor"

export default place({
  base: "honore",
  look: "night",
  areas: { office: room("3.6x3.2 m", { north_of: "bar", door_to: "bar", walls: "#8d8672", floor: "oak", height: 2.7, light: 0 }) },
  things: {
    office_door: put("door", { fills: "office.door" }),
    key: put("office_key", { on: "bar.corner_table" }),
    note: put("note", { on: "bar.counter", shift: 0.9 }),
    bottle: put("bottle", { on: "bar.counter", shift: -1.2 }),
    second_bottle: put("bottle", { on: "bar.window_table" }),

    safe: put("safe", { in: "office", against: "north" }),
    safe_door: put("safe_door", { next_to: "safe", side: "front", gap: 0, facing: "office.middle" }),
    ledger: put("ledger", { on: "safe" }),

    light_switch: put("light_switch", { in: "office", against: "south", shift: -0.65, height: 1.1 }),
    ceiling_lamp: put("ceiling_lamp", { at: "office.middle", height: 2.2 }),
    desk: put("desk", { in: "office", against: "west" }),
    desk_lamp: put("desk_lamp", { on: "desk", shift: 0.5 }),
    chair: put("chair", { next_to: "desk", side: "front", gap: 0.05, facing: "desk" }),
    shelf: put("shelf", { in: "office", against: "north", shift: -1.05 }),
    shelf_boxes: put("shelf_boxes", { in: "office", against: "north", shift: 1.05 }),

    guard: put("guard", { at: "bar.middle", patrol: ["bar.north", "counter.west", "bar.west", "terrace.middle", "terrace.south", "bar.south"], wait: 3 }),
    mira: put("mira", { at: "far_sidewalk.middle" }),
  },
  start: { at: "far_sidewalk.south", facing: "terrace" },
  goal: ({ player, world }) => player.has("ledger") && world.isIn(player, "far_sidewalk"),
  on: {
    start({ world }) { world.thing("light_switch").send("dim") },
    enter({ who, area, world }) { if (who.is_player && area === "office") world.thing("light_switch").send("dim") },
    leave({ who, area, world }) { if (who.is_player && area === "office") world.thing("light_switch").send("dim") },
    press({ key, world }) { if (key === "whistle") world.thing("mira").send("whistle") },
    tick({ player, world }) {
      if (player.has("ledger") && world.isIn(player, "far_sidewalk")) {
        const { seen } = world.state
        world.state.took = world.time
        world.win(seen === 0 ? "Nobody saw you." : `The guard saw you ${seen === 1 ? "once" : `${seen} times`}.`)
      }
    },
  },
})
