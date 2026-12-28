import { screen } from "ichor"

const Button = ({ press, children }: { press: () => void; children?: string }) => (
  <button press={press} style={{ backgroundColor: "#f2e6cf", borderRadius: 8, padding: [14, 36] }}>
    <text style={{ fontSize: 22, fontWeight: "bold", color: "#1a1610" }}>{children}</text>
  </button>
)

const clock = (seconds: number): string => {
  const all = Math.round(seconds)
  return `${Math.floor(all / 60)}:${String(all % 60).padStart(2, "0")}`
}

export default screen({
  layer: 10,
  show: ({ world }) => world.stage !== "play",
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", backgroundColor: "#05070ad0", justifyContent: "center", alignItems: "center", gap: 28, transition: 0.6, enter: { opacity: 0 } }}>
      <text style={{ fontSize: 64, fontFamily: "serif" }}>{world.stage === "won" ? "You got away" : "Caught"}</text>
      <text style={{ fontSize: 22, color: "#d0d4da" }}>{world.ending}</text>
      {world.stage === "won" && (
        <box style={{ flexDirection: "row", alignItems: "center", gap: 18 }}>
          <text style={{ fontSize: 24, color: "#b9c0c9" }}>Your time</text>
          <text style={{ fontSize: 52, fontFamily: "mono", color: "#f2e6cf" }}>{clock(world.state.took)}</text>
        </box>
      )}
      <box style={{ flexDirection: "row", gap: 16 }}>
        {world.stage === "lost" && world.saves.length > 0 && <Button press={() => world.load()}>Go back to the last save</Button>}
        <Button press={() => world.restart()}>Again</Button>
      </box>
    </box>
  ),
})
