import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    const s = world.state
    bot.wait(0.3)
    expect(player.has("marker"), "the player has a marker")
    bot.press("click")
    expect(s.shots === 0, "no paint flies before the game begins")
    s.begun = true
    s.next_wave = 999
    player.put({ at: [0, 0, 2], facing: "north" })
    bot.wait(0.3)

    const one = world.spawn("painter", { at: [0, 0, -3], items: ["marker"], name: "one" })
    one.next = 99
    one.wait(30)
    bot.press("click", 0.05, { at: [0, 1.1, -3] })
    bot.waitUntil(() => one.hits > 0, "a ball gets there", 1)
    expect(one.hits === 1 && !one.out, `one in the body is not enough: ${one.hits}`)
    bot.press("click", 0.05, { at: [one.at[0], 1.1, one.at[2]] })
    bot.waitUntil(() => one.out, "two are", 1)
    expect(s.points === 100, "points for that")
    bot.waitUntil(() => one.removed, "they leave through the gate", 25)

    const two = world.spawn("painter", { at: [0, 0, -3], items: ["marker"], name: "two" })
    two.next = 99
    two.wait(30)
    bot.press("click", 0.05, { at: [0, 1.7, -3] })
    bot.waitUntil(() => two.out, "one in the head is enough", 1)

    const drone = world.spawn("drone", { at: [3, 2.5, -4] })
    drone.way = 0
    bot.wait(2)
    for (let i = 0; i < 12 && !drone.removed; i++) bot.press("click", 0.3, { at: drone })
    bot.waitUntil(() => drone.removed, "a drone bursts", 1)
    expect(world.all("shard").length > 0, "and leaves pieces")
    bot.press("click", 0.05, { at: "low_middle" })
    bot.wait(0.3)
    expect(world.all("blue_splat").length > 0, "paint stays on a wall")

    world.spawn("orange", { at: [player.at[0], 1.3, player.at[2] - 4], speed: [0, 0, 28] })
    bot.wait(0.3)
    expect(s.hits === 1, `paint on the player counts: ${s.hits}`)
    s.hits = 7
    world.spawn("orange", { at: [player.at[0], 1.3, player.at[2] - 4], speed: [0, 0, 28] })
    bot.waitUntil(() => world.stage === "lost", "eight are too many", 1)
  },
})
