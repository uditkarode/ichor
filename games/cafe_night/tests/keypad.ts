import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, player, expect }) {
    bot.click("Begin")
    player.put({ at: "office.middle" })
    bot.use("safe")
    for (const digit of "1234") bot.click(digit)
    expect(!world.thing("safe").open, "a wrong code leaves it shut")
    expect(world.state.typed === "", "a wrong code is cleared")
    bot.click("Leave")
    expect(!world.state.typing, "the keypad goes away")
  },
})
