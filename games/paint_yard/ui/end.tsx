import { screen } from "ichor"
import { PAPER } from "../shared/colors.js"

export default screen({
  layer: 10,
  pauses: true,
  show: ({ world }) => world.stage !== "play",
  view: ({ world }) => {
    const s = world.state
    const lines = [["Points", `${s.points}`], ["Marked", `${s.good}`], ["Shots", `${s.shots}`]]
    return (
      <box style={{ width: "100%", height: "100%", justifyContent: "center", alignItems: "center", backgroundColor: "#10141cb8", gap: 30 }}>
        <text style={{ fontSize: 72, fontFamily: "serif", color: PAPER }}>{world.stage === "won" ? "The yard is yours" : "You are out"}</text>
        {world.ending !== "" && <text style={{ fontSize: 24, color: PAPER }}>{world.ending}</text>}
        <box style={{ flexDirection: "row", gap: 56 }}>
          {lines.map(([what, count]) => (
            <box key={what} style={{ alignItems: "center", gap: 4 }}>
              <text style={{ fontSize: 50, fontFamily: "mono", color: PAPER }}>{count}</text>
              <text style={{ fontSize: 20, color: "#b9c0c9" }}>{what}</text>
            </box>
          ))}
        </box>
        <button press={() => world.restart()} style={{ backgroundColor: "#1f5fb0", borderRadius: 10, padding: [16, 46] }}>
          <text style={{ fontSize: 26, fontWeight: "bold", color: "#ffffff" }}>Play again</text>
        </button>
      </box>
    )
  },
})
