import { test } from "ichor"

export default test({
  place: "yard",
  within: 60,
  play({ bot, world, expect }) {
    const [dog, stranger] = [world.thing("dog"), world.thing("stranger")]
    bot.goTo([0, 0, -2])
    stranger.send("come")
    bot.waitUntil(() => dog.doing === "guard", "it sees the stranger", 15)
    bot.waitUntil(() => stranger.scared, "he hears it bark", 5)
    bot.waitUntil(() => stranger.area === "street", "he goes back to the street", 12)
    bot.waitUntil(() => dog.doing === "heel", "it calms down", 5)
    expect(bot.happened().some(x => x.includes("bark")), "the bark is in what happened")
  },
})
