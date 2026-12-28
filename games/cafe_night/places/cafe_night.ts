import { place, put, room } from "ichor"
export default place({
  base: "honore",
  look: "night",
  areas: { office: room("4x3 m", { north_of: "bar", door_to: "bar" }) },
  things: {
    office_door: put("door", { fills: "office.door", state: { locked: true } }),
    key: put("office_key", { on: "bar.counter" }),
    guard: put("guard", { at: "bar", patrol: ["bar", "terrace", "office.door"], state: { mood: "calm" } }),
  },
  start: "street.south",
  goal: ({ player, world }) => player.has("key") && world.isIn(player, "street"),
})
