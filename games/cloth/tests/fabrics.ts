import { test } from "ichor"
import { COLORS, FABRICS } from "../shared/cloth.js"

export default test({
  place: "room",
  play({ bot, world, expect }) {
    for (const f of [...FABRICS.slice(1), FABRICS[0]!]) {
      bot.press("f")
      expect(world.state.fabric === f, `the cloth is of ${f}`)
    }
    for (const _ of COLORS) bot.press("c")
    expect(world.state.color === 0, "after all colors comes the first one again")
    bot.click("wool")
    expect(world.state.fabric === "wool" && world.grips.length === 0, "a button does the same, and the click at it pinches nothing")
  },
})
