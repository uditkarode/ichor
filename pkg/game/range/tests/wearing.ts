import { test } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    // The use key puts it on, though nothing in its kind says that it can be carried.
    const hat = world.spawn("hat", { at: [0, 0, 6] }), lamp = world.spawn("lamp", { at: player.at }), ball = world.spawn("ball", { at: player.at })
    bot.wait(0.2)
    bot.take(hat.name as never)
    player.give(ball)
    player.give(lamp)
    bot.wait(0.2)
    expect(player.items.length === 3 && player.has("hat") && player.has("lamp"), `all are among the items: ${player.items.map(i => i.name)}`)
    // The lamp came last, and what flies is the ball, since the lamp is in the other hand.
    bot.throwAt([0, 1, 0])
    bot.wait(0.3)
    expect(!player.has("ball") && player.has("lamp") && player.has("hat"), `what is worn stays on: ${player.items.map(i => i.name)}`)
    const post = world.thing("post")
    expect(post.has("hat") && post.has("blaster"), `a character of a place comes with its items: ${post.items.map(i => i.name)}`)
    world.restart()
    bot.wait(0.1)
    expect(world.thing("post").items.length === 2, "also when the place begins anew")
    player.give(world.spawn("hat", { at: player.at, name: "mine" }))
    player.give(world.spawn("lamp", { at: player.at }))
    // Something to aim with is in the right hand, whatever comes after it.
    const wears = world.spawn("guard", { at: [4, 0, 4], name: "keeper", items: ["blaster", "hat", "lamp"] })
    wears.aimAt(player)
    bot.waitUntil(() => wears.on_target, "someone who wears things aims", 4)
    expect(wears.shoot()?.what?.is_player === true, "and hits")
    player.drop(world.all("hat").find(h => h.name === "mine")!)
    bot.wait(0.2)
    expect(!player.has("hat") && player.has("lamp"), "drop takes it off")
  },
})
