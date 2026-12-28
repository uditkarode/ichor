import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, expect }) {
    bot.click("Begin")
    bot.use("mira")
    bot.goTo("terrace.south")
    bot.goTo("bar.corner", { sneak: true })
    bot.take("key")
    bot.use("office_door")
    expect(world.thing("office_door").open, "the key opens the office")
    bot.use("safe")
    for (const digit of "4172") bot.click(digit)
    expect(world.thing("safe").open, "the code opens the safe")
    bot.wait(1.5)
    bot.take("ledger")
    bot.goTo("terrace.south")
    bot.goTo("far_sidewalk.middle", { run: true })
    bot.waitUntil(({ world }) => world.stage === "won", "the game is won", 5)
  },
})
