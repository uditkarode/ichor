import { screen } from "ichor"

export default screen({
  show: ({ world }) => world.stage === "won",
  pauses: true,
  layer: 10,
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", backgroundColor: "#0a1018b0", justifyContent: "center", alignItems: "center", gap: 28 }}>
      <text style={{ fontSize: 64, fontFamily: "serif", color: "#f3dfb4" }}>You brought the lantern home</text>
      <button press={() => { world.restart() }} style={{ padding: [14, 40], borderWidth: 2, borderColor: "#f3dfb4" }}>
        <text style={{ fontSize: 26, color: "#f3dfb4" }}>Play again</text>
      </button>
    </box>
  ),
})
