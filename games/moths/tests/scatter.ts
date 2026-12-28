import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, expect }) {
    const lamp = world.thing("lamp")
    bot.wait(2)
    expect(lamp.stirred === 0, "nobody frightens them from twelve meters away")
    bot.goTo("lamp", { near: 0.6 })
    bot.waitUntil(() => lamp.stirred > 0.2, "they scatter from someone below the lamp", 3)
  },
})
