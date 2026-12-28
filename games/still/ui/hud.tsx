import { screen } from "ichor"
import { HOURS } from "../shared/hours.js"

export default screen({
  show: ({ world }) => world.stage === "play",
  view: ({ world }) => {
    const { opened, hour } = world.state
    const white = opened < 0 ? 0 : Math.min(1, (world.time - opened) / 2.6)
    return (
      <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%" }}>
        {world.time < 9 ? (
          <box style={{ position: "absolute", left: 0, bottom: 96, width: "100%", alignItems: "center", gap: 10 }}>
            <text style={{ fontSize: 34, color: "#ffffff" }}>Time has stopped. Only you can move.</text>
            <text style={{ fontSize: 24, color: "#ffffffc0" }}>Go to the painted door.</text>
          </box>
        ) : null}
        <text style={{ position: "absolute", right: 36, bottom: 30, fontSize: 20, color: "#ffffffb0" }}>{`${world.settings.keys["hour"]!.toUpperCase()}   ${HOURS[hour]!.name}`}</text>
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
