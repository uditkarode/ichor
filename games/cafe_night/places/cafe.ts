import { place, put, room } from "ichor"

export default place({
  base: "honore",
  look: "night",
  areas: { office: room("3.6x3.2 m", { north_of: "bar", door_to: "bar", walls: "#8d8672", floor: "oak", light: 250 }) },
  things: {
    office_door: put("door", { fills: "office.door" }),
    key: put("office_key", { on: "bar.corner_table" }),
    note: put("note", { on: "bar.counter", shift: 0.9 }),
    bottle: put("bottle", { on: "bar.counter", shift: -1.2 }),
    second_bottle: put("bottle", { on: "bar.window_table" }),

    safe: put("safe", { in: "office", against: "north" }),
    safe_door: put("safe_door", { next_to: "safe", side: "front", gap: 0, facing: "safe" }),
    ledger: put("ledger", { on: "bar.tables" }),

    guard: put("guard", { at: "bar.middle", patrol: ["bar.north", "counter.west", "bar.west", "terrace.middle", "terrace.south", "bar.south"], wait: 3 }),
    mira: put("mira", { at: "far_sidewalk.middle" }),
  },
  start: { at: "far_sidewalk.south", facing: "terrace" },
  goal: ({ player, world }) => player.has("ledger") && world.isIn(player, "far_sidewalk"),
  on: {
    press({ key, world }) { if (key === "whistle") world.thing("mira").send("whistle") },
    tick({ player, world }) {
      if (player.has("ledger") && world.isIn(player, "far_sidewalk")) {
        const { seen } = world.state
        world.win(seen === 0 ? "Nobody saw you." : `The guard saw you ${seen === 1 ? "once" : `${seen} times`}.`)
      }
    },
  },
})
