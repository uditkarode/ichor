import { test } from "ichor"
import { standardSaves } from "ichor/standard"

/** Whoever is caught after taking the key goes on from there. */
export default test({
  place: "cafe",
  play({ bot, world, player, expect }) {
    bot.click("Begin")
    bot.take("key")
    bot.wait(0.1)
    const [save] = standardSaves.list()
    expect(save?.place === "cafe", "taking the key saves the game")
    const { time } = world
    bot.goTo("bar.west")
    world.lose("Caught.")
    bot.waitUntil(() => world.stage === "lost", "the game is lost")
    bot.click("Menu")
    bot.click("Load")
    bot.click("auto")
    expect(world.stage === "play" && player.has("key") && world.time < time, "the player has the key again")
  },
})
