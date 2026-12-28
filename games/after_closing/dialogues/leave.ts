import { dialogue } from "ichor"

export default dialogue({
  with: "ines",
  start: "ask",
  steps: {
    ask: {
      says: "Have you got it?",
      choices: [
        { text: "All three. Let's go.", if: ({ world }) => world.state.diamond && world.state.mask && world.state.portrait, next: "go" },
        { text: "The diamond. Let's go.", if: ({ world }) => world.state.diamond && !(world.state.mask && world.state.portrait), next: "go" },
        { text: "Remind me where it is.", if: ({ world }) => !world.state.diamond, next: "where" },
        { text: "Not yet." },
      ],
    },
    where: { says: "The vault, north of the main hall. The keycard is in the office behind the east wing.", next: "ask" },
    go: { says: "Then we were never here.", do: ({ world }) => { world.state.leaving = true; world.camera.fade("#000000", { seconds: 1.5 }) } },
  },
  end({ world }) {
    if (world.state.leaving) world.state.took = world.time
  },
})
