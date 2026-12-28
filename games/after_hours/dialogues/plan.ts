import { dialogue } from "ichor"

export default dialogue({
  with: "ines",
  steps: {
    ask: {
      says: "The guards will catch you if they see you. How can I help?",
      choices: [
        { text: "Turn off the lights in the east wing.", do: ({ world }) => { world.state.help = "lights" }, next: "lights" },
        { text: "Keep Hana busy with a phone call.", do: ({ world }) => { world.state.help = "phone" }, next: "phone" },
        { text: "Give me something to distract the guards with.", do: ({ world }) => { world.state.help = "tins" }, next: "tins" },
        { text: "Where do I need to go?", next: "where" },
      ],
    },
    where: {
      says: [
        ["ines", "The diamond is in the vault behind the main hall. You need a keycard to open the vault."],
        ["ines", "The keycard is in the office at the end of the east wing."],
        ["ines", "Stay in the dark. It's harder for the guards to see you there."],
        ["ines", "There is also a camera in the main hall. Stay out of its light or it will set off the alarm."],
      ],
      next: "ask",
    },
    lights: { says: "Done. It will be harder for Hana to see you in there.", do: ({ world }) => { Object.assign(world.thing("switch_east"), { on: false, dead: true }) } },
    phone: { says: "I'm calling the museum now. Hana will answer the phone in the office and stay there for a while.", do: ({ world }) => { world.thing("hana").send("phone_call") } },
    tins: { says: "Take the tins on the ticket desk. If you throw one, the guards will go and check the noise.", do: ({ player }) => { player.lookAt("counter") } },
  },
  end({ world }) {
    world.thing("bruno").send("begin")
    if (world.state.help !== "phone") world.thing("hana").send("begin")
  },
})
