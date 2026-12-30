import { screen } from "ichor"

const PANEL = "#0c0e12b8"

export default screen({
  shows: ["prompt", "message", "lines"],
  show: ({ world }) => world.stage === "play",
  view: ({ player, world }) => {
    const seen = world.thing("guard").notice
    const labels = player.items.map(i => i.label.charAt(0).toUpperCase() + i.label.slice(1))
    return (
      <>
        {labels.length > 0 && (
          <box style={{ position: "absolute", left: 0, right: 0, bottom: 40, flexDirection: "row", justifyContent: "center", gap: 10 }}>
            {[...new Set(labels)].map(label => {
              const count = labels.filter(l => l === label).length
              return (
                <box key={label} style={{ backgroundColor: PANEL, borderColor: "#f2e6cf80", borderWidth: 2, borderRadius: 8, padding: [12, 22] }}>
                  <text style={{ fontSize: 24, color: "#f2e6cf" }}>{count > 1 ? `${label} x ${count}` : label}</text>
                </box>
              )
            })}
          </box>
        )}
        {seen > 0 && (
          <box style={{ position: "absolute", top: 40, left: 0, right: 0, alignItems: "center", enter: { opacity: 0 }, leave: { opacity: 0 } }}>
            <box style={{ backgroundColor: PANEL, borderRadius: 8, padding: [10, 16], gap: 8, alignItems: "center" }}>
              <text style={{ fontSize: 16, color: seen === 1 ? "#ff8f80" : "#ffd98a" }}>{seen === 1 ? "The guard sees you" : "The guard sees something"}</text>
              <bar value={seen} style={{ width: 260, height: 6, borderRadius: 3, color: seen === 1 ? "#ff6a55" : "#ffc24a", backgroundColor: "#ffffff30" }} />
            </box>
          </box>
        )}
        <box style={{ position: "absolute", bottom: 150, left: 0, right: 0, alignItems: "center", gap: 10 }}>
          {world.lines.map(l => (
            <box key={l.who} style={{ backgroundColor: PANEL, borderRadius: 8, padding: [10, 18] }}>
              <text style={{ fontSize: 22 }}>{`${l.who}: ${l.text}`}</text>
            </box>
          ))}
          {!world.state.typing && (world.message ?? world.prompt) && (
            <box style={{ backgroundColor: PANEL, borderRadius: 8, padding: [10, 18] }}>
              <text style={{ fontSize: 20 }}>{world.message ?? `${world.settings.keys.use.toUpperCase()}   ${world.prompt}`}</text>
            </box>
          )}
        </box>
      </>
    )
  },
})
