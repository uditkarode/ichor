import { screen } from "ichor"

export default screen({
  shows: ["prompt", "message"],
  show: ({ world }) => world.place === "basement" && world.stage === "play",
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", alignItems: "center" }}>
      <box style={{ position: "absolute", left: 957, top: 537, width: 6, height: 6, borderRadius: 3, backgroundColor: "#ffffff90" }} />
      <box style={{ position: "absolute", left: 0, width: "100%", top: 600, alignItems: "center" }}>
        {world.prompt ? <text style={{ fontSize: 26, color: "#ffffff", backgroundColor: "#000000a0", borderRadius: 6, padding: [6, 16] }}>{`${world.settings.keys.use.toUpperCase()}   ${world.prompt}`}</text> : null}
      </box>
      <box style={{ position: "absolute", left: 0, width: "100%", bottom: 110, alignItems: "center" }}>
        {world.message ? <text style={{ fontSize: 32, color: "#e8dfcc", backgroundColor: "#000000a0", borderRadius: 6, padding: [8, 20] }}>{world.message}</text> : null}
      </box>
    </box>
  ),
})
