import { test } from "ichor"

export default test({
  place: "museum",
  play({ bot, world, expect }) {
    const [bruno, hana] = [world.thing("bruno"), world.thing("hana")]
    bot.choose("Turn off the lights in the east wing.")
    expect(!world.thing("switch_east").on, "the east wing is dark")
    bot.waitUntil(() => world.dialogue === null, "Ines is done")

    // Bruno goes to the west wing, and Hana from the office to the south end of hers.
    bot.waitUntil(() => world.isIn(bruno, "west"), "Bruno leaves the main hall")
    bot.goTo("main.north")
    bot.waitUntil(() => hana.distance("office.middle") > 8, "Hana is far from the office")
    bot.goTo("office.middle")
    bot.take("keycard")

    bot.use("vault_door")
    bot.waitUntil(() => world.thing("vault_door").open, "the vault is open", 5)
    bot.use("diamond")
    bot.waitUntil(() => world.state.diamond, "the diamond is the player's", 5)
    expect(world.state.seen === 0, "nobody saw the player")

    // Beside the door until both are gone again.
    bot.goTo("vault.east")
    bot.wait(10)
    bot.waitUntil(() => world.isIn(bruno, "west") && !world.isIn(hana, "main"), "the main hall is empty")
    bot.use("ines")
    bot.choose("I have the diamond. Let's go.")
    bot.waitUntil(() => world.stage === "won", "they are out", 10)
  },
})
