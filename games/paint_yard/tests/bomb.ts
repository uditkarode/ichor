import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    const s = world.state
    bot.wait(0.3)
    s.begun = true
    s.next_wave = 999
    player.put({ at: [0, 0, 4], facing: "north" })
    const near = world.spawn("painter", { at: [0.6, 0, -3.4], name: "near" }), hidden = world.spawn("painter", { at: [0.5, 0, -7.2], name: "hidden" })
    for (const p of [near, hidden]) { p.next = 99; p.wait(30) }
    bot.press("right_click", 0.1, { at: [0, 0.8, -3] })
    expect(s.bombs === 2 && world.all("bomb").length === 1, "one bomb less")
    bot.waitUntil(() => world.all("bomb").length === 0, "it bursts", 3)
    expect(near.out, "who is near it is out")
    expect(!hidden.out, "who is behind the low wall is not")
    expect(world.all("blue_splat").length > 3, "paint is all around")
  },
})
