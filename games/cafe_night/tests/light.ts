import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, player, expect }) {
    const guard = world.thing("guard")
    const light = world.thing("light_switch")
    bot.click("Begin")
    player.give("key")
    player.put({ at: "office.middle" })
    bot.use("office_door")
    bot.wait(1)
    expect(player.lit > 0.8, "the office is bright at first")
    bot.use("light_switch")
    bot.goTo([8, 0, -12.6], { near: 0.1 })
    expect(!light.on && player.lit < 0.1, "with the light off the player stands in the dark")

    guard.put({ at: "bar.north", facing: "office.door" })
    guard.wait(60)
    bot.wait(8)
    expect(guard.notice < 1 && guard.mood === "calm", "a guard at the open door does not make them out in 8 seconds")

    bot.use("light_switch")
    bot.wait(0.1)
    expect(light.on && player.lit > 0.8, "the switch turns the light on again")
    bot.waitUntil(() => guard.notice === 1, "with the light on he sees them within a second", 1)
  },
})
