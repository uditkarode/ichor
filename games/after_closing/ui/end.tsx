import { screen } from "ichor"
import { GOLD, INK, PAPER, SOFT } from "../shared/colors.js"

export default screen({
  layer: 10,
  pauses: true,
  show: ({ world }) => world.stage !== "play",
  view: ({ world, player }) => {
    const { diamond, mask, portrait, seen, took } = world.state
    const won = world.stage === "won"
    const works = [diamond, mask, portrait].filter(x => x).length
    return (
      <box style={{ width: "100%", height: "100%", backgroundColor: "#0a0b0ed0", justifyContent: "center", alignItems: "center", gap: 26 }}>
        <text style={{ fontSize: 84, fontFamily: "serif", color: PAPER }}>{won ? "You got away" : "Caught"}</text>
        <text style={{ fontSize: 30, color: SOFT }}>{won ? `Items stolen: ${works} of 3     Time: ${Math.floor(took / 60)}:${String(Math.floor(took % 60)).padStart(2, "0")}` : world.ending}</text>
        <text style={{ fontSize: 30, color: GOLD }}>{won ? (seen ? "The guards saw you." : "Nobody saw you.") : " "}</text>
        <button
          press={() => {
            const { tries } = world.state
            Object.assign(world.state, { tries: tries + 1, help: "none", mask: false, portrait: false, diamond: false, seen: 0, leaving: false, took: 0 })
            for (const t of player.items) t.remove()
            world.goTo("museum")
          }}
          style={{ backgroundColor: GOLD, borderRadius: 10, padding: [16, 52], margin: [20, 0, 0, 0] }}
        >
          <text style={{ fontSize: 28, fontWeight: "bold", color: INK }}>{won ? "Play again" : "Try again"}</text>
        </button>
      </box>
    )
  },
})
