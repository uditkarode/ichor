import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, player, expect }) {
    bot.click("Begin")
    player.put({ at: "bar.entrance" })
    bot.take("key")
    bot.take("bottle")
    expect(player.has("key") && player.has("bottle"), "the player carries both")
  },
})
