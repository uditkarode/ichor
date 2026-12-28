import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, player, expect }) {
    const guard = world.thing("guard")
    bot.click("Begin")
    player.give("key")
    player.put({ at: "office.middle" })
    bot.use("office_door")
    guard.put({ at: "terrace.south" })
    bot.use("safe")
    for (const digit of "123412341234") bot.click(digit)
    bot.use("light_switch")
    bot.goTo([8.2, 0, -12.6], { near: 0.1 })
    bot.waitUntil(() => world.isIn(guard, "office"), "the guard comes to the office", 20)
    bot.waitUntil(() => guard.mood === "calm", "he looks around in the dark and gives up", 20)
    expect(world.state.seen === 0, "he did not make out the player in the corner")
    bot.waitUntil(() => !world.isIn(guard, "office"), "he goes back to his round", 20)
  },
})
