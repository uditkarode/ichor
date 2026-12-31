import { test } from "ichor"

export default test({
  place: "hall",
  play({ bot, player, world, expect }) {
    const reference = world.thing("varsity_jacket")
    const [x, , z] = reference.at
    expect(reference.shown && player.at[0] < x && Math.abs(player.at[2] - z) < 0.01, "the wearer stands beside the reference")
    const names = () => player.wears.map(w => w.garment).join(" ")
    const shirt = () => player.wears.find(w => w.garment === "tee")?.dye
    const first = shirt()
    bot.press("j")
    expect(names() === "tee jacket", "the jeans come off independently")
    bot.press("j")
    expect(names() === "jeans tee jacket", "the jeans go back under the jacket")
    bot.press("k")
    expect(names() === "jeans tee", "the jacket is off")
    bot.press("t")
    expect(names() === "jeans", "the shirt is off")
    bot.press("k")
    expect(names() === "jeans jacket", "a jacket on the skin")
    bot.press("1")
    expect(names() === "jeans tee jacket" && first === shirt(), "all the original layers")
    bot.press("c")
    const changed = shirt()
    expect(changed !== first, "the shirt changes color")
    bot.press("3")
    expect(names() === "jeans", "jeans alone")
    bot.press("2")
    expect(names() === "jeans tee" && shirt() === changed, "the shirt keeps its color")
    expect(reference.shown && reference.at[0] === x && reference.at[2] === z, "changing layers leaves the reference in place")
  },
})
