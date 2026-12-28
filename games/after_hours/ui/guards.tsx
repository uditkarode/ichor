import { screen } from "ichor"
import { PAPER, RED, YELLOW } from "../shared/colors.js"

/** Over each guard: their name, how far they made the player out, and what they are up to. The camera has the same. */
export default screen({
  layer: -1,
  show: ({ world }) => world.stage === "play" && world.state.begun && !world.dialogue,
  view: ({ world }) => {
    const eye = world.thing("camera_light")
    return (
      <>
        {[world.thing("bruno"), world.thing("hana")].map(g => {
          const sure = g.mood === "chasing"
          return (
            <mark key={g.name} over={g} style={{ alignItems: "center", gap: 2 }}>
              <text style={{ fontFamily: "title", fontSize: 58, color: sure ? RED : YELLOW }}>{sure ? "!" : g.mood === "curious" ? "?" : " "}</text>
              {g.notice > 0.02 && !sure ? <bar value={g.notice} style={{ width: 74, height: 6, color: g.notice > 0.6 ? RED : PAPER, backgroundColor: "#0d0e10a0" }} /> : null}
              <text style={{ fontSize: 21, color: PAPER, padding: [1, 8], backgroundColor: "#0d0e1090" }}>{g.label}</text>
            </mark>
          )
        })}
        <mark over="ines"><text style={{ fontSize: 21, color: PAPER, padding: [1, 8], backgroundColor: "#0d0e1090" }}>Ines</text></mark>
        {eye.noticed > 0.02 ? <mark over="player" up={0.2}><bar value={eye.noticed} style={{ width: 74, height: 6, color: RED, backgroundColor: "#0d0e10a0" }} /></mark> : null}
      </>
    )
  },
})
