import { test } from "ichor"

export default test({
  place: "square",
  play({ bot, world, expect }) {
    bot.use("door")
    bot.take("bread")
    bot.use("till")
    expect(world.stage === "won", "the bread is on the counter")
  },
})
