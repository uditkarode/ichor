import { test } from "ichor"

/** The whole way as someone careful goes it: dark east wing, keycard, past the camera, through the lasers, and back to Ines. */
export default test({
  place: "museum",
  timeout: 90,
  within: 600,
  play({ bot, world, expect }) {
    const [bruno, hana, eye] = [world.thing("bruno"), world.thing("hana"), world.thing("camera_light")]
    /** When a row of lasers has just gone off. */
    const goesOff = (laser: "laser_1" | "laser_2") => bot.waitUntil(() => {
      const t = (world.time + world.thing(laser).late) % 4.2
      return t > 2.42 && t < 2.6
    }, `${laser} goes off`, 10)

    bot.click("New game")
    bot.choose("Turn off the lights in the east wing.")
    expect(!world.thing("switch_east").on, "the east wing is dark")
    bot.waitUntil(() => world.dialogue === null, "Ines is done")

    // To the office as soon as Hana leaves the east wing.
    bot.goTo("east.door_to_lobby")
    bot.waitUntil(() => world.isIn(hana, "main"), "Hana leaves the east wing", 90)
    bot.goTo("office.middle")
    bot.take("keycard")
    // Behind the wall in the middle until Hana is in the office again. Close to the north wall the camera does not see the player.
    bot.goTo([9, 0, 3.6])
    for (let rounds = 0; rounds < 6; rounds++) {
      bot.waitUntil(() => world.isIn(hana, "office"), "Hana is in the office", 90)
      if (!world.isIn(bruno, "main")) break
      // Bruno is in the way, so back to Ines until Hana has come around once more.
      bot.goTo("ines")
      bot.waitUntil(() => world.isIn(hana, "main"), "Hana leaves the east wing", 90)
      bot.waitUntil(() => world.isIn(hana, "east"), "Hana goes back", 90)
      bot.goTo([9, 0, 3.6])
    }
    bot.goTo([5.2, 0, -2.6])
    bot.use("vault_door")
    bot.waitUntil(() => world.thing("vault_door").open, "the vault is open", 5)
    bot.goTo([0.3, 0, -5.15])
    goesOff("laser_1")
    bot.goTo([0.3, 0, -6.5])
    goesOff("laser_2")
    bot.use("diamond")
    expect(world.state.taken.includes("diamond"), "the diamond is the player's")
    goesOff("laser_2")
    bot.goTo([0.3, 0, -6.5])
    goesOff("laser_1")
    bot.goTo([0.3, 0, -5.15])
    expect(world.state.seen === 0 && world.state.alarms === 0, "nobody saw the player")

    bot.waitUntil(() => world.isIn(hana, "office") && !world.isIn(bruno, "main"), "the main hall is empty", 300)
    bot.waitUntil(() => eye.turned < -15 && Math.cos(eye.clock * 0.55) < 0, "the camera turns to the east", 20)
    bot.goTo([-3.4, 0, -2])
    bot.use("ines")
    bot.choose("Yes. Let's go.")
    bot.waitUntil(() => world.stage === "won", "they are out", 10)
  },
})
