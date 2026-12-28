import { test } from "ichor"
import type { Body } from "ichor"

export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    player.give(world.spawn("blaster", { at: player.at }))
    bot.wait(0.3)
    const ball = world.spawn("ball", { at: [0, 0, 2] })
    bot.wait(0.3)
    const before = world.time
    bot.press("click", 0.2, { at: ball })
    expect(world.state.shots === 1, `one press: ${world.state.shots}`)
    expect(world.state.held >= 10, `held for a while: ${world.state.held}`)
    bot.wait(0.05)
    expect(Math.abs(world.state.let_go - 0.2) < 0.05, `and let go: ${world.state.let_go}`)
    expect(!player.isDown("fire") && world.time > before, "it is up again")
    bot.hold("click")
    bot.wait(0.5)
    expect(player.isDown("fire"), "held while the test goes on")
    bot.hold("click", false)
    bot.wait(0.1)
    expect(!player.isDown("fire") && world.state.shots === 2, "until it is let go")
    const post = world.thing("post")
    bot.lookAt(post)
    bot.wait(0.2)
    const hit = player.shoot()
    const flash = world.all("muzzle_flash" as never)[0] as unknown as Body
    expect(flash.distance(player.at) < 1.9 && flash.distance([player.at[0], player.at[1] + 1.5, player.at[2]]) < 0.95, `the light is at the muzzle: ${flash.at}`)
    bot.wait(0.1)
    expect(flash.removed, "and is gone at once")
    expect(hit?.what === post && hit.meters > 10, `a shot goes where the player looks: ${hit?.what?.name}`)

    const guard = world.spawn("guard", { at: [4, 0, 4], name: "gunner", facing: "north" })
    let said = ""
    try { guard.aimAt(player); guard.shoot() } catch (e) { said = String(e) }
    expect(said.includes("nothing in their hand"), said)
    guard.give(world.spawn("blaster", { at: guard.at }))
    guard.aimAt(player)
    expect(!guard.on_target, "it takes a moment to aim")
    bot.waitUntil(() => guard.on_target, "a character aims at the player", 4)
    const back = guard.shoot()
    expect(back?.what?.is_player === true, `and hits them: ${back?.what?.name}`)
    world.spawn("wall", { at: [2, 0, 6], facing: 27 })
    bot.wait(0.1)
    expect(guard.shoot()?.what?.kind === "wall", "but for a wall between them")
  },
})
