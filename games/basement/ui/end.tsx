import { screen } from "ichor"

export default screen({
  show: ({ world }) => world.stage === "won",
  pauses: true,
  layer: 10,
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", backgroundColor: "#000000b0", justifyContent: "center", alignItems: "center", gap: 36 }}>
      <text style={{ fontSize: 88, fontFamily: "serif", letterSpacing: 4, color: "#e8dfcc" }}>You got out</text>
      <text style={{ fontSize: 28, color: "#b8b0a0" }}>{`Time: ${Math.floor(world.time / 60)}:${String(Math.floor(world.time % 60)).padStart(2, "0")}`}</text>
      <button press={() => { world.restart() }} style={{ padding: [16, 48], borderWidth: 2, borderColor: "#e8dfcc", margin: [24, 0] }}>
        <text style={{ fontSize: 32, color: "#e8dfcc" }}>Play again</text>
      </button>
    </box>
  ),
})
