import { test } from "ichor"
export default test({
  place: "home",
  play({ world, bot, expect }) {
    const g = world.state
    bot.press("return", 6.7)
    expect(g.hot > 0 && g.tti < 0.8, "wait for the break cue")
    bot.press(g.x < 3 ? "d" : "a", 0.4)
    bot.wait(1.45)
    expect(g.slings === 1 && g.score > 800 && g.top > 14, "a last-second break earns a perfect slingshot")

    // Follow the dashed line, switch to the center line ahead of the vans,
    // and choose the clear side when someone runs a light.
    let usedBell = false
    for (let i = 0; g.mode === "ride" && g.dist < 610 && i < 2100; i++) {
      const X = g.crossing
      let goal = g.dist < 320 ? 3.27 : 0
      if (X && X.J - g.S < 40 && X.J > g.S - 3) {
        const front = X.x + (X.dir * X.v * (X.J - g.S)) / g.speed
        if (Math.abs(front) < 4) goal = front > 0 ? -3.27 : 3.27
      }
      const dx = g.x - goal + 0.26 * g.vx + 0.125 * g.steer + g.force * 0.028
      bot.hold("a", dx > 0.06)
      bot.hold("d", dx < -0.06)
      bot.hold("space", g.nerve >= 100)
      if (g.wave < 1 && g.free > 0 && g.nerve === 0) usedBell = true
      bot.wait(1 / 30)
    }
    expect(usedBell, "holding a full bell clears the pull")
    expect(g.maxChain > 1 && g.pats > 0, "score a chain and clear traffic patterns")
    expect(g.mode === "ride" && g.dist >= 600 && g.act === 1, "ride through Golden hour into Blue hour")
  },
})
