import { test } from "ichor"

export default test({
  place: "alley",
  within: 90,
  play({ bot }) {
    bot.use("crack")
    bot.waitUntil(({ world }) => world.stage === "won", "time moves again", 6)
  },
})
