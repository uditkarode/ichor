import { screen } from "ichor"
import { INK, PAPER } from "../shared/colors.js"

export default screen({
  layer: 5,
  show: ({ world }) => !world.state.begun,
  view: ({ world: { settings: { keys } } }) => (
    <box style={{ width: "100%", height: "100%", justifyContent: "center", alignItems: "center", backgroundColor: "#10141c90", gap: 30 }}>
      <text style={{ fontSize: 76, fontFamily: "serif", color: PAPER }}>Paint at dusk</text>
      <text style={{ fontSize: 24, color: PAPER, width: 860, textAlign: "center" }}>Hold the yard against five waves. Eight balls of paint and you are out.</text>
      <box style={{ flexDirection: "row", gap: 40, backgroundColor: INK, borderRadius: 10, padding: [18, 34] }}>
        {[[keys.walk, "Walk"], [keys.run, "Run"], [keys.sneak, "Duck"], [keys["fire"], "Shoot"], [keys["reload"], "Fill the marker"], [keys["bomb"], "Paint bomb"]].map(([key, what]) => (
          <box key={what} style={{ alignItems: "center", gap: 6 }}>
            <text style={{ fontSize: 22, fontWeight: "bold", color: PAPER }}>{key!.replace("_", " ").toUpperCase()}</text>
            <text style={{ fontSize: 20, color: "#b9c0c9" }}>{what}</text>
          </box>
        ))}
      </box>
      <text style={{ fontSize: 26, color: PAPER }}>{`Press ${keys["begin"]!.toUpperCase()} to begin`}</text>
    </box>
  ),
})
