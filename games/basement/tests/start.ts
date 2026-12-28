import { test } from "ichor"

export default test({
  place: "wake",
  play({ bot, world, expect }) {
    expect(world.time === 0, "nothing moves behind the start screen")
    bot.click("Wake up")
  },
})
