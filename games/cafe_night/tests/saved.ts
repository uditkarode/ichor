import { test } from "ichor"

/** Whoever is caught after taking the key goes on from there. */
export default test({
  place: "cafe",
  play({ bot, world, player, expect }) {
    bot.click("Begin")
    bot.take("key")
    bot.wait(0.1)
    const [save] = world.saves
    expect(save?.place === "cafe", "taking the key saves the game")
    const { time } = world
    bot.goTo("bar.west")
    world.lose("Caught.")
    bot.waitUntil(() => world.stage === "lost", "the game is lost")
    bot.click("Go back to the last save")
    expect(world.stage === "play" && player.has("key") && world.time < time, "the player has the key again")
  },
})
