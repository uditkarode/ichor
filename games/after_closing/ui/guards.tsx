import { screen } from "ichor"
import { GOLD, PAPER, RED } from "../shared/colors.js"

/** Over each guard: how far they made the player out, and what they are up to. */
export default screen({
  layer: -1,
  show: ({ world }) => world.stage === "play" && !world.dialogue,
  view: ({ world }) => (
    <>
      {[world.thing("bruno"), world.thing("hana")].map(g => {
        const color = g.mood === "chasing" ? RED : g.mood === "curious" || g.notice > 0.05 ? GOLD : PAPER
        return (
          <mark key={g.name} over={g} style={{ alignItems: "center", gap: 4 }}>
            <text style={{ fontSize: 34, fontWeight: "bold", color }}>{g.mood === "chasing" ? "!" : g.mood === "curious" ? "?" : " "}</text>
            {g.notice > 0.02 && g.mood !== "chasing" ? <bar value={g.notice} style={{ width: 70, height: 8, color }} /> : null}
          </mark>
        )
      })}
    </>
  ),
})
