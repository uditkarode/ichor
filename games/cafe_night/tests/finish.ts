import { test } from "ichor"
export default test({
  place: "cafe_night",
  play({ bot, world, expect }) {
    bot.take("key")
    bot.use("office_door")
    expect(world.thing("office_door").open, "the key opens the office")
    bot.goTo("office", { sneak: true })
    bot.waitUntil(({ world }) => world.thing("guard").mood === "calm", "the guard calms down")
  },
})
