import { screen } from "ichor"

const PANEL = "#0c0e12b8"

export default screen({
  show: ({ world }) => world.stage === "play",
  view: ({ player, world }) => {
    const seen = world.thing("guard").notice
    return (
      <>
        {player.items.length > 0 && (
          <box style={{ position: "absolute", left: 40, bottom: 40, flexDirection: "row", gap: 10 }}>
            {player.items.map(i => (
              <box key={i.name} style={{ backgroundColor: PANEL, borderRadius: 8, padding: [10, 16] }}>
                <text style={{ fontSize: 20 }}>{i.name.replaceAll("_", " ")}</text>
              </box>
            ))}
          </box>
        )}
        {seen > 0 && (
          <box style={{ position: "absolute", top: 40, left: 0, right: 0, alignItems: "center" }}>
            <box style={{ backgroundColor: PANEL, borderRadius: 8, padding: [10, 16], gap: 8, alignItems: "center" }}>
              <text style={{ fontSize: 16, color: seen === 1 ? "#ff8f80" : "#ffd98a" }}>{seen === 1 ? "The guard sees you" : "The guard notices something"}</text>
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
          {(world.message ?? world.prompt) && (
            <box style={{ backgroundColor: PANEL, borderRadius: 8, padding: [10, 18] }}>
              <text style={{ fontSize: 20 }}>{world.message ?? `E   ${world.prompt}`}</text>
            </box>
          )}
        </box>
      </>
    )
  },
})
