import { test } from "ichor"

export default test({
  place: "lake",
  within: 60,
  play({ bot, world, player, expect }) {
    bot.goTo("lake.south", { run: true })
    expect(!world.isIn(player, "lake"), "the shore is dry")
    const [x, y, z] = world.at("lake.south")
    bot.goTo([x, y, z - 1.7])
    expect(world.isIn(player, "lake"), "someone in the water is in the lake")
    expect(world.state.cold, "the water is cold")
  },
})
