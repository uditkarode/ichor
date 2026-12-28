import { test } from "ichor"

export default test({
  place: "lake",
  within: 200,
  play({ bot, world, player, expect }) {
    expect(!world.isIn(player, "lake"), "the player begins on dry ground")
    bot.goTo("note")
    bot.use("note")
    expect(world.state.read, "the note tells where the lantern is")
    bot.goTo("lantern", { run: true })
    bot.take("lantern")
    expect(player.has("lantern"), "the player has the lantern")
    bot.goTo("cabin", { run: true })
  },
})
