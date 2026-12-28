import { test } from "ichor"

export default test({
  place: "cafe",
  play({ bot, world, player }) {
    const guard = world.thing("guard")
    bot.click("Begin")
    bot.goTo("street.behind_cars", { sneak: true })
    bot.sneak(true)
    player.give("bottle")
    bot.throwAt("sidewalk.north")
    bot.waitUntil(() => guard.mood === "curious", "the guard hears the bottle", 4)
    bot.waitUntil(() => guard.distance("sidewalk.north") < 4, "the guard goes to where it broke", 25)
  },
})
