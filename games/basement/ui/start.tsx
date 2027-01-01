import { input, screen } from "ichor"

export default screen({
  show: ({ world }) => world.place === "wake",
  pauses: true,
  layer: 10,
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", backgroundColor: "#00000060", justifyContent: "center", alignItems: "center", gap: 28 }}>
      <text style={{ fontSize: 96, fontFamily: "serif", letterSpacing: 6, color: "#e8dfcc" }}>The Basement</text>
      <text style={{ fontSize: 28, color: "#b8b0a0", textAlign: "center", lineHeight: 1.5 }}>
        {"The power is out, and the stair door won't open. Find the fuses and put them in the fuse box.\nSomething is walking around down here. It can't see you, but it can hear you run."}
      </text>
      <button press={() => { world.goTo("basement") }} style={{ padding: [16, 48], borderWidth: 2, borderColor: "#e8dfcc", margin: [24, 0] }}>
        <text style={{ fontSize: 32, color: "#e8dfcc" }}>Wake up</text>
      </button>
      <text style={{ fontSize: 22, color: "#8a8478" }}>{[[input.keys.walk, "walk"], [input.keys.run, "run"], [input.keys.sneak, "sneak"], [input.keys.use, "use"]].map(([key, what]) => `${key!.toUpperCase()} to ${what}`).join(" \u00b7 ")}</text>
    </box>
  ),
})
