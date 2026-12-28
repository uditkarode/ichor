import { screen } from "ichor"

export default screen({
  layer: 10,
  show: ({ world }) => world.stage !== "play",
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", backgroundColor: "#05070ad0", justifyContent: "center", alignItems: "center", gap: 28 }}>
      <text style={{ fontSize: 64, fontFamily: "serif" }}>{world.stage === "won" ? "You got away" : "Caught"}</text>
      <text style={{ fontSize: 22, color: "#d0d4da" }}>{world.ending || `It took ${Math.round(world.time)} seconds.`}</text>
      <button press={() => world.restart()} style={{ backgroundColor: "#f2e6cf", borderRadius: 8, padding: [14, 36] }}>
        <text style={{ fontSize: 22, fontWeight: "bold", color: "#1a1610" }}>Again</text>
      </button>
    </box>
  ),
})
