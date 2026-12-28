import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    const dog = world.thing("dog")
    bot.goTo("lawn.south")
    bot.goTo("lawn.east", { run: true })
    bot.waitUntil(() => dog.distance(player) < 2, "it stays beside a player who runs", 4)
    bot.use("dog")
    bot.wait(1.5)
    expect(dog.posture === "sits", "it sits down")
    bot.goTo("lawn.west")
    expect(dog.distance(player) > 5, "it stays there")
    dog.send("heel")
    bot.waitUntil(() => dog.posture === "stands" && dog.distance(player) < 2, "it gets up and comes", 8)
  },
})
