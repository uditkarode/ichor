import { test } from "ichor"

export default test({
  place: "hall",
  play({ bot, world, player, expect }) {
    const ann = world.thing("ann"), names = (who: { wears: readonly { garment: string }[] }): string => who.wears.map(w => w.garment).join(" ")
    bot.press("k")
    expect(names(player) === "jeans tee", "the jacket is off")
    bot.press("t")
    expect(names(player) === "jeans", "the shirt is off")
    bot.press("k")
    expect(names(player) === "jeans jacket", "a jacket on the skin")
    bot.press("1")
    expect(names(player) === "jeans tee jacket", "all of it")
    bot.press("x")
    bot.press("1")
    expect(names(ann) === "jeans tee jacket", "and the other one too")
    bot.press("j")
    expect(names(ann) === "tee jacket" && names(player) === "jeans tee jacket", "only she is without jeans")
  },
})
