import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, expect }) {
    bot.click("Begin")
    bot.goTo("street.middle")
    world.thing("bottle").put({ at: "street.middle" })
    bot.take("bottle")
    bot.throwAt("terrace.north")
    bot.waitUntil(({ world }) => world.thing("guard").mood === "curious", "the guard hears the bottle", 4)
    const from = world.thing("guard").distance("terrace.north")
    bot.wait(4)
    expect(world.thing("guard").distance("terrace.north") < from, "the guard goes to where it broke")
  },
})
