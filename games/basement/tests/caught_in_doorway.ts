import { test } from "ichor"

export default test({
  place: "basement",
  within: 60,
  play({ bot, world, expect }) {
    bot.goTo("hall.middle", { run: true })
    bot.goTo("cell.door", { run: true })
    bot.waitUntil(() => world.stage === "lost", "it catches a player in a doorway", 40)
    bot.click("Try again")
    expect(world.stage === "play" && world.state.carried === 0, "the basement begins anew")
  },
})
