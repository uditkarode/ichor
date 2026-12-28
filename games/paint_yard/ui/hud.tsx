import { screen } from "ichor"
import { BLUE, INK, ORANGE, PAPER } from "../shared/colors.js"
import { BALLS, MOST_HITS, WAVES } from "../shared/rules.js"

export default screen({
  show: ({ world }) => world.state.begun && world.stage === "play",
  view: ({ world }) => {
    const s = world.state
    const stain = Math.max(0, 1 - (world.time - s.stained) / 0.7)
    const mark = world.time - s.marked < 0.18
    const coming = s.next_wave > 0
    const cross = { position: "absolute", backgroundColor: mark ? BLUE : PAPER } as const
    return (
      <>
        {stain > 0 && <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", borderWidth: 46, borderColor: ORANGE, opacity: stain * 0.55 }} />}
        <box style={{ position: "absolute", left: "50%", top: "50%", width: 0, height: 0 }}>
          <box style={{ ...cross, left: -14, top: -1, width: 9, height: 2 }} />
          <box style={{ ...cross, left: 5, top: -1, width: 9, height: 2 }} />
          <box style={{ ...cross, left: -1, top: -14, width: 2, height: 9 }} />
          <box style={{ ...cross, left: -1, top: 5, width: 2, height: 9 }} />
        </box>
        <box style={{ position: "absolute", left: 36, bottom: 34, backgroundColor: INK, borderRadius: 10, padding: [14, 20], gap: 10 }}>
          <text style={{ fontSize: 18, color: PAPER }}>Hits on you</text>
          <box style={{ flexDirection: "row", gap: 7 }}>
            {Array.from({ length: MOST_HITS }, (_, i) => <box key={`${i}`} style={{ width: 24, height: 24, borderRadius: 12, backgroundColor: i < s.hits ? ORANGE : "#ffffff26" }} />)}
          </box>
        </box>
        <box style={{ position: "absolute", left: 360, bottom: 34, backgroundColor: INK, borderRadius: 10, padding: [14, 20], gap: 10 }}>
          <text style={{ fontSize: 18, color: PAPER }}>Bombs</text>
          <box style={{ flexDirection: "row", gap: 7 }}>
            {Array.from({ length: 3 }, (_, i) => <box key={`${i}`} style={{ width: 24, height: 24, borderRadius: 4, backgroundColor: i < s.bombs ? BLUE : "#ffffff26" }} />)}
          </box>
        </box>
        <box style={{ position: "absolute", right: 36, bottom: 34, backgroundColor: INK, borderRadius: 10, padding: [14, 20], gap: 10 }}>
          <text style={{ fontSize: 18, color: PAPER }}>Paintballs</text>
          <text style={{ fontSize: 24, fontFamily: "mono", fontWeight: "bold", color: s.balls > 5 ? PAPER : ORANGE }}>{`${s.balls} / ${BALLS}`}</text>
        </box>
        <box style={{ position: "absolute", top: 30, left: 0, right: 0, alignItems: "center", gap: 6 }}>
          <text style={{ fontSize: 40, fontFamily: "mono", fontWeight: "bold", color: PAPER }}>{`${s.points}`}</text>
          {s.wave > 0 && !coming && <text style={{ fontSize: 20, color: PAPER }}>{`Wave ${s.wave} of ${WAVES.length}`}</text>}
        </box>
        {coming && (
          <box style={{ position: "absolute", top: "28%", left: 0, right: 0, alignItems: "center" }}>
            <text style={{ fontSize: 58, fontFamily: "serif", color: PAPER }}>{s.wave >= WAVES.length ? "You defended the yard" : `Wave ${s.wave + 1}`}</text>
          </box>
        )}
      </>
    )
  },
})
