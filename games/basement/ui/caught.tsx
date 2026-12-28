import { screen } from "ichor"

export default screen({
  show: ({ world }) => world.stage === "lost",
  pauses: true,
  layer: 10,
  view: ({ world }) => (
    <box style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", backgroundColor: "#140000d8", justifyContent: "center", alignItems: "center", gap: 28 }}>
      <text style={{ fontSize: 88, fontFamily: "serif", letterSpacing: 4, color: "#d0342a" }}>It found you</text>
      <button
        press={() => { world.goTo("basement") }}
        style={{ padding: [16, 48], borderWidth: 2, borderColor: "#e8dfcc", margin: [24, 0] }}
      >
        <text style={{ fontSize: 32, color: "#e8dfcc" }}>Try again</text>
      </button>
    </box>
  ),
})
