import { dialogue } from "ichor"

export default dialogue({
  with: "ines",
  steps: {
    ask: {
      says: "How can I help you before you go in?",
      choices: [
        { text: "Turn off the lights in the east wing.", do: ({ world }) => { world.state.help = "lights" }, next: "lights" },
        { text: "Call Hana, the guard in the east wing, and keep her busy.", do: ({ world }) => { world.state.help = "phone" }, next: "phone" },
        { text: "Give me something to distract the guards.", do: ({ world }) => { world.state.help = "tins" }, next: "tins" },
        { text: "Where do I have to go?", next: "where" },
      ],
    },
    where: {
      says: [
        ["ines", "The diamond is in the vault, north of the main hall. To open the vault, you need the keycard from the office behind the east wing."],
        ["ines", "There is also a golden mask in the west wing and a small portrait in the east wing. You can take them too, but you don't have to."],
      ],
      next: "ask",
    },
    lights: { says: "Done. The guards can't turn them back on.", do: ({ world }) => { Object.assign(world.thing("switch_east"), { on: false, dead: true }) } },
    phone: { says: "She will take the call in the office. Don't go in there until she leaves.", do: ({ world }) => { world.thing("hana").send("phone_call") } },
    tins: { says: "Take the tins from the counter. If you throw one, the guards will go and look at the noise.", do: ({ player }) => { player.lookAt("counter") } },
  },
  end({ world }) {
    world.thing("bruno").send("begin")
    if (world.state.help !== "phone") world.thing("hana").send("begin")
  },
})
