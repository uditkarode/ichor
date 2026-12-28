import { dialogue } from "ichor"
import { NAMES } from "../shared/items.js"

export default dialogue({
  with: "ines",
  start: "ask",
  steps: {
    ask: {
      says: "Did you get the diamond?",
      choices: [
        { text: "Yes, and everything else too. Let's go.", if: ({ world }) => world.state.taken.length === NAMES.length, next: "go" },
        { text: "Yes. Let's go.", if: ({ world }) => world.state.taken.includes("diamond") && world.state.taken.length < NAMES.length, next: "go" },
        { text: "Not yet. Where is it?", if: ({ world }) => !world.state.taken.includes("diamond"), next: "where" },
        { text: "I need more time." },
      ],
    },
    where: { says: "It's in the vault behind the main hall. You need the keycard from the office to open the vault.", next: "ask" },
    go: { says: "Great. The car is outside.", do: ({ world }) => { world.state.leaving = true; world.camera.fade("#000000", { seconds: 1.5 }) } },
  },
  end({ world }) {
    if (world.state.leaving) world.state.took = world.time
  },
})
