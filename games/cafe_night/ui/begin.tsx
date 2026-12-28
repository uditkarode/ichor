import { screen } from "ichor"

export default screen({
  layer: 5,
  pauses: true,
  show: ({ world }) => world.state.reading,
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", backgroundColor: "#05070ac8", justifyContent: "center", alignItems: "center", gap: 36 }}>
      <text style={{ fontSize: 72, fontFamily: "serif" }}>Night at the café</text>
      <text style={{ fontSize: 24, color: "#dfe3e8", width: 760, textAlign: "center" }}>
        Take the ledger out of the safe in the back office, and bring it back across the street. Don't let the guard catch you.
      </text>
      <box style={{ flexDirection: "row", gap: 44 }}>
        {[["W A S D", "Walk"], ["Shift", "Run"], ["C", "Sneak"], ["E", "Use"], ["Q", "Throw"]].map(([key, what]) => (
          <box key={key} style={{ alignItems: "center", gap: 6 }}>
            <text style={{ fontSize: 22, fontWeight: "bold" }}>{key}</text>
            <text style={{ fontSize: 20, color: "#b9c0c9" }}>{what}</text>
          </box>
        ))}
      </box>
      <button press={() => { world.state.reading = false }} style={{ backgroundColor: "#f2e6cf", borderRadius: 8, padding: [14, 44] }}>
        <text style={{ fontSize: 24, fontWeight: "bold", color: "#1a1610" }}>Begin</text>
      </button>
    </box>
  ),
})
