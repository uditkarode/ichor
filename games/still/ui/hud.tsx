import { screen } from "ichor"
import { HOURS } from "../shared/hours.js"

export default screen({
  shows: ["prompt"],
  show: ({ world }) => world.stage === "play",
  view: ({ world }) => {
    const { opened, hour } = world.state
    const white = opened < 0 ? 0 : Math.min(1, (world.time - opened) / 2.6)
    return (
      <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%" }}>
        {/* The camera focuses on what is here. */}
        <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", justifyContent: "center", alignItems: "center" }}>
          <box style={{ width: 6, height: 6, borderRadius: 3, borderWidth: 1, borderColor: "#00000080", backgroundColor: "#ffffffc0" }} />
        </box>
        {world.time < 9 ? (
          <box style={{ position: "absolute", left: 0, bottom: 90, width: "100%", alignItems: "center" }}>
            <box style={{ alignItems: "center", gap: 8, padding: [14, 34], backgroundColor: "#00000080" }}>
              <text style={{ fontSize: 32, color: "#ffffff" }}>Time has stopped. Only you can move.</text>
              <text style={{ fontSize: 23, color: "#ffffffe0" }}>Go to the painted door.</text>
            </box>
          </box>
        ) : null}
        <box style={{ position: "absolute", right: 30, bottom: 26, padding: [6, 14], backgroundColor: "#00000080" }}>
          <text style={{ fontSize: 20, color: "#ffffffe0" }}>{`${world.settings.keys["hour"]!.toUpperCase()}   ${HOURS[hour]!.name}`}</text>
        </box>
        {world.prompt && opened < 0 ? (
          <box style={{ position: "absolute", left: 0, top: 610, width: "100%", alignItems: "center" }}>
            <text style={{ fontSize: 26, color: "#ffffff" }}>{`${world.settings.keys.use.toUpperCase()}   ${world.prompt}`}</text>
          </box>
        ) : null}
        {white > 0 ? <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", backgroundColor: "#fff6e6", opacity: white * white }} /> : null}
      </box>
    )
  },
})
