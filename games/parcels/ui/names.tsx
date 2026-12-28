import { screen } from "ichor"
import { INK, PAPER, RED } from "../shared/colors.js"
import { ROUND } from "../shared/round.js"

/** The names of those who still wait over their heads, and an arrow to the one whose parcel is in the player's hands. */
export default screen({
  layer: -1,
  show: ({ world }) => world.state.started && world.stage === "play",
  view: ({ player, world }) => (
    <>
      {ROUND.filter(r => !world.thing(r.who).got).map(r => {
        const mine = player.has(r.parcel)
        if (!mine && player.distance(r.who) > 12) return null
        return (
          <mark key={r.name} over={r.who} up={0} out_of_view={mine ? "edge" : "hide"} behind_walls={mine ? "show" : "hide"}>
            <box style={{ backgroundColor: mine ? RED : PAPER, borderRadius: 6, padding: [4, 12] }}>
              <text style={{ fontSize: 22, fontWeight: "bold", color: mine ? "#ffffff" : INK }}>{r.name}</text>
            </box>
            {mine && <arrow style={{ color: RED }} />}
          </mark>
        )
      })}
    </>
  ),
})
