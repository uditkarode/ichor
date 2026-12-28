import { screen } from "ichor"

export default screen({
  show: ({ world }) => world.thing("note").open && world.stage === "play" && !world.state.typing,
  view: () => (
    <box style={{ position: "absolute", right: 90, top: 220, width: 400, padding: [44, 40], gap: 26, backgroundColor: "#ece3cb", borderRadius: 3, color: "#2a2620", enter: { opacity: 0, top: 260 }, leave: { opacity: 0 }, transition: 0.35 }}>
      <text style={{ fontSize: 30, fontFamily: "serif", lineHeight: 1.5 }}>The code for the safe is 4172. Lock the office when you leave!</text>
      <text style={{ fontSize: 30, fontFamily: "serif", textAlign: "right" }}>Henri</text>
    </box>
  ),
})
