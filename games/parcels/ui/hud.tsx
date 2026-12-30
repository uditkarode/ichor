import { screen } from "ichor"
import { INK, PAPER, RED, SOFT } from "../shared/colors.js"
import { clock, delivered, ROUND, secondsLeft } from "../shared/round.js"

export default screen({
  shows: ["prompt", "lines"],
  show: ({ world }) => world.state.started && world.stage === "play",
  view: ({ player, world }) => {
    const left = secondsLeft(world)
    const inHand = ROUND.find(r => player.has(r.parcel))
    return (
      <>
        <box style={{ position: "absolute", top: 36, left: 0, right: 0, alignItems: "center" }}>
          <box style={{ backgroundColor: PAPER, borderRadius: 10, padding: [10, 26], alignItems: "center" }}>
            <text style={{ fontSize: 46, fontFamily: "mono", fontWeight: "bold", color: left <= 30 ? RED : INK }}>{clock(left)}</text>
            <text style={{ fontSize: 20, color: SOFT }}>{`${delivered(world)} of ${ROUND.length} delivered`}</text>
          </box>
        </box>

        <box style={{ position: "absolute", left: 40, bottom: 40, backgroundColor: PAPER, borderRadius: 10, padding: [16, 24], flexDirection: "row", alignItems: "center", gap: 18 }}>
          {inHand && <box style={{ width: 60, height: 60, borderRadius: 5, backgroundColor: inHand.color }} />}
          <box style={{ gap: 2 }}>
            <text style={{ fontSize: 18, color: SOFT }}>{inHand ? "You are carrying the parcel for" : "You are carrying"}</text>
            <text style={{ fontSize: 32, fontWeight: "bold", color: INK }}>{inHand ? inHand.name : "No parcel"}</text>
            {inHand && <text style={{ fontSize: 20, color: SOFT }}>{inHand.where}</text>}
          </box>
        </box>

        <box style={{ position: "absolute", bottom: 40, left: 0, right: 0, alignItems: "center", gap: 12 }}>
          {world.lines.map(l => (
            <box key={l.who} style={{ backgroundColor: PAPER, borderRadius: 14, padding: [14, 26], maxWidth: 900 }}>
              <text style={{ fontSize: 18, fontWeight: "bold", color: RED }}>{l.who}</text>
              <text style={{ fontSize: 28, color: INK }}>{l.text}</text>
            </box>
          ))}
          {world.prompt && (
            <box style={{ backgroundColor: "#23262be0", borderRadius: 10, padding: [10, 20], flexDirection: "row", alignItems: "center", gap: 14 }}>
              <text style={{ fontSize: 20, fontWeight: "bold", color: INK, backgroundColor: PAPER, borderRadius: 6, padding: [3, 11] }}>{world.settings.keys.use.toUpperCase()}</text>
              <text style={{ fontSize: 24 }}>{world.prompt}</text>
            </box>
          )}
        </box>
      </>
    )
  },
})
