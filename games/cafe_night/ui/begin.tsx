import { screen } from "ichor"

const Button = ({ press, children }: { press: () => void; children?: string }) => (
  <button press={press} style={{ backgroundColor: "#f2e6cf", borderRadius: 8, padding: [14, 44] }}>
    <text style={{ fontSize: 24, fontWeight: "bold", color: "#1a1610" }}>{children}</text>
  </button>
)

export default screen({
  layer: 5,
  pauses: true,
  show: ({ world }) => world.state.reading,
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", backgroundColor: "#05070ac8", justifyContent: "center", alignItems: "center", gap: 36, transition: 0.4, leave: { opacity: 0 } }}>
      <text style={{ fontSize: 72, fontFamily: "serif" }}>Night at the café</text>
      <text style={{ fontSize: 24, color: "#dfe3e8", width: 760, textAlign: "center" }}>
        Steal the account book from the safe in the café's office. Then bring it back across the street. Don't let the guard catch you.
      </text>
      <box style={{ flexDirection: "row", gap: 44 }}>
        {([["walk", "Walk"], ["look", "Look around"], ["run", "Run"], ["sneak", "Sneak"], ["use", "Use"], ["throw", "Throw"]] as const).map(([action, what]) => (
          <box key={action} style={{ alignItems: "center", gap: 6 }}>
            <text style={{ fontSize: 22, fontWeight: "bold" }}>{world.settings.keys[action].toUpperCase()}</text>
            <text style={{ fontSize: 20, color: "#b9c0c9" }}>{what}</text>
          </box>
        ))}
      </box>
      <box style={{ flexDirection: "row", gap: 16 }}>
        <Button press={() => { world.state.reading = false }}>Begin</Button>
        {world.saves.length > 0 && <Button press={() => world.openMenu("load")}>Load</Button>}
        <Button press={() => world.openMenu("settings")}>Settings</Button>
      </box>
    </box>
  ),
})
