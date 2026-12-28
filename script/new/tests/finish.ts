import { test } from "ichor"

export default test({
  place: "home",
  play({ bot, world, expect }) {
    bot.use("box")
    expect(world.stage === "won", "the open box ends the game")
  },
})
