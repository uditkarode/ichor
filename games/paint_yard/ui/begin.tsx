import { input, screen } from "ichor"
import { INK, PAPER } from "../shared/colors.js"

export default screen({
  layer: 5,
  show: ({ world }) => !world.state.begun,
  view: () => (
    <box style={{ width: "100%", height: "100%", justifyContent: "center", alignItems: "center", backgroundColor: "#10141c90", gap: 30 }}>
      <text style={{ fontSize: 76, fontFamily: "serif", color: PAPER }}>Paint at dusk</text>
      <text style={{ fontSize: 24, color: PAPER, width: 860, textAlign: "center" }}>Another paintball team is attacking your yard. Shoot their players and drones, and hide behind the crates when they shoot back.</text>
      <box style={{ flexDirection: "row", gap: 40, backgroundColor: INK, borderRadius: 10, padding: [18, 34] }}>
        {[[input.keys.walk, "Walk"], [input.keys.run, "Run"], [input.keys.sneak, "Duck"], [input.keys["fire"], "Shoot"], [input.keys["reload"], "Reload"], [input.keys["bomb"], "Throw a paint bomb"]].map(([key, what]) => (
          <box key={what} style={{ alignItems: "center", gap: 6 }}>
            <text style={{ fontSize: 22, fontWeight: "bold", color: PAPER }}>{key!.replace("_", " ").toUpperCase()}</text>
            <text style={{ fontSize: 20, color: "#b9c0c9" }}>{what}</text>
          </box>
        ))}
      </box>
      <text style={{ fontSize: 26, color: PAPER }}>{`Press ${input.keys["begin"]!.toUpperCase()} to start`}</text>
    </box>
  ),
})
