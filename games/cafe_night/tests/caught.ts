import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, expect }) {
    bot.click("Begin")
    bot.goTo("terrace.south")
    bot.waitUntil(({ world }) => world.stage === "lost", "the guard catches someone who stands in the light", 90)
    expect(world.state.seen > 0, "the guard saw the player")
    bot.click("Play again")
    expect(world.stage === "play" && world.state.seen === 0, "the game begins anew")
  },
})
