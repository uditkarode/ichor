import { test } from "ichor"
import { OVER_THE_LAMP } from "../shared/cloth.js"

export default test({
  place: "room",
  play({ bot, world, expect }) {
    const cloth = world.thing("cloth")
    bot.wait(0.2)
    bot.clickOn("cloth")
    expect(world.grips.length === 0, "a click lets go of the cloth again")
    bot.hold("click")
    expect(world.grips.includes("fingers"), "the fingers hold the cloth where the mouse points at it")
    bot.turnWheel(-100)
    expect(world.grips.includes("fingers"), "the wheel moves the hand and does not let go")
    bot.hold("click", false)
    expect(world.grips.length === 0, "the cloth falls when the button goes up")
    bot.press("r")
    expect(Math.abs(cloth.at[1] - OVER_THE_LAMP[1]) < 0.05, "it hangs over the lamp again")
  },
})
