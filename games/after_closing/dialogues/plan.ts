import { dialogue } from "ichor"

export default dialogue({
  with: "ines",
  steps: {
    ask: {
      says: "I can do one thing for you. What will it be?",
      choices: [
        { text: "Cut the light in the east wing.", do: ({ world }) => { world.state.help = "lights" }, next: "lights" },
        { text: "Keep Hana on the phone.", do: ({ world }) => { world.state.help = "phone" }, next: "phone" },
        { text: "Give me something to throw.", do: ({ world }) => { world.state.help = "tins" }, next: "tins" },
        { text: "Where is everything?", next: "where" },
      ],
    },
    where: {
      says: [
        ["ines", "The vault is north of the main hall. Its keycard lies in the office, behind the east wing."],
        ["ines", "There's a golden mask in the west wing, and a small portrait in the east. Only if you dare."],
      ],
      next: "ask",
    },
    lights: { says: "Done. The switch there is dead too. Use the dark.", do: ({ world }) => { Object.assign(world.thing("switch_east"), { on: false, dead: true }) } },
    phone: { says: "She'll be in the office for a good minute. Stay out of there until she's gone.", do: ({ world }) => { world.thing("hana").send("phone_call") } },
    tins: { says: "Three tins, on the counter. They make a fine noise where you aren't.", do: ({ player }) => { player.lookAt("counter") } },
  },
  end({ world }) {
    world.thing("bruno").send("begin")
    if (world.state.help !== "phone") world.thing("hana").send("begin")
  },
})
