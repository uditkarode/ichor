import { test } from "ichor"

/** Someone who aims well holds the yard. */
export default test({
  place: "yard",
  play({ bot, world, player, expect }) {
    bot.wait(0.5)
    bot.press("space")
    for (let i = 0; i < 1500 && world.stage === "play"; i++) {
      const painters = world.all("painter").filter(p => !p.out && p.posture === "stands")
      const others = [...painters, ...world.all("drone")]
      const near = others.filter(x => world.ray(player, x)?.what === x).sort((a, b) => a.distance(player) - b.distance(player))[0]
      const hidden = painters.find(p => p.distance(player) > 5 && p.distance(player) < 11)
      if (world.state.next_wave > 0 && world.state.balls < 40 && !player.reloads) bot.press("r")
      if (near) bot.press("click", 0.2, { at: near })
      else if (hidden && world.state.bombs > 0) { bot.press("right_click", 0.1, { at: hidden }); bot.wait(1) }
      else bot.wait(0.2)
    }
    expect(world.stage === "won", `the yard is held: wave ${world.state.wave}, ${world.state.hits} hits, ${world.state.points} points, ${world.ending}`)
  },
})
