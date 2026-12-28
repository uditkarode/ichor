import { test } from "ichor"

export default test({
  place: "yard",
  within: 90,
  play({ bot, world, player, expect }) {
    const dog = world.thing("dog")
    for (const to of [[1, 0, -3], [-2, 0, -4], [3, 0, -2]] as const) {
      const before = world.state.brought
      if (!player.has("stick")) bot.take("stick")
      bot.throwAt(to)
      bot.waitUntil(() => dog.has("stick"), "the dog has the stick in its mouth", 15)
      bot.waitUntil(() => player.has("stick"), "it brings the stick back", 15)
      bot.waitUntil(() => world.state.brought === before + 1, "that counts", 2)
      if (world.stage === "play") bot.waitUntil(() => dog.doing === "heel", "it stays with the player again", 6)
    }
    expect(world.stage === "won", "three times are enough")
  },
})
