import { test } from "ichor"
export default test({
  place: "cafe_night",
  play({ bot, world, player, expect }) {
    bot.goTo([-1, 0, 12])
    expect(player.at[2] > 11, "the player walks down the street")
    bot.goTo([-10, 0, 25], { run: true })
    world.log("time", world.time, "at", player.at, "lit", player.lit)
    bot.wait(5)
  },
})
