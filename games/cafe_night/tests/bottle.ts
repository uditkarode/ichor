import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world }) {
    bot.click("Begin")
    bot.goTo("street.middle")
    world.thing("bottle").put({ at: "street.middle" })
    bot.take("bottle")
    bot.throwAt("terrace.north")
    bot.waitUntil(({ world }) => world.thing("guard").mood === "curious", "the guard hears the bottle", 4)
    bot.waitUntil(({ world }) => world.thing("guard").distance("terrace.north") < 3, "the guard goes to where it broke", 25)
  },
})
