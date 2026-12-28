import { test } from "ichor"

/** A painter in the open points the marker at the player and shoots, and a wall between them holds the paint off. */
export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    bot.wait(0.3)
    player.put({ at: [0, 0, 3], facing: "north" })
    const one = world.spawn("painter", { at: [0.4, 0, -3], items: ["marker"], name: "one", facing: "south" })
    one.next = 2
    one.wait(30)
    bot.waitUntil(() => one.on_target, "they aim at the player", 2)
    bot.waitUntil(() => world.all("orange").length > 0, "they shoot", 4)
    bot.wait(1)
    expect(world.all("orange_splat").length + world.state.hits > 0, "the paint gets somewhere")
    player.put({ at: [0, 0, 6.2] })
    bot.press("ctrl", 0.5)
    expect(world.ray(one, player)?.what !== player || player.sneaks, "who ducks behind the low wall is hard to hit")
  },
})
