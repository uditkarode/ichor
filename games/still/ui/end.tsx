import { screen } from "ichor"

export default screen({
  show: ({ world }) => world.stage === "won",
  pauses: true,
  layer: 10,
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", backgroundColor: "#fff6e6", justifyContent: "center", alignItems: "center", gap: 40 }}>
      <text style={{ fontSize: 54, color: "#2a2620" }}>Time moves again.</text>
      <button press={() => { world.restart() }} style={{ padding: [14, 40], borderWidth: 2, borderColor: "#2a2620" }}>
        <text style={{ fontSize: 26, color: "#2a2620" }}>Again</text>
      </button>
    </box>
  ),
})
