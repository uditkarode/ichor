import { dialogue } from "ichor"

export default dialogue({
  with: "ines",
  start: "ask",
  steps: {
    ask: {
      says: "Do you have the diamond?",
      choices: [
        { text: "I have everything. Let's go.", if: ({ world }) => world.state.diamond && world.state.mask && world.state.portrait, next: "go" },
        { text: "I have the diamond. Let's go.", if: ({ world }) => world.state.diamond && !(world.state.mask && world.state.portrait), next: "go" },
        { text: "Where is it?", if: ({ world }) => !world.state.diamond, next: "where" },
        { text: "I'm not done yet." },
      ],
    },
    where: { says: "It is in the vault, north of the main hall. To open the vault, you need the keycard from the office behind the east wing.", next: "ask" },
    go: { says: "Good. Let's get out of here.", do: ({ world }) => { world.state.leaving = true; world.camera.fade("#000000", { seconds: 1.5 }) } },
  },
  end({ world }) {
    if (world.state.leaving) world.state.took = world.time
  },
})
