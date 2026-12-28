import { screen } from "ichor"

export default screen({
  show: ({ world }) => world.place === "basement" && world.stage === "play",
  view: ({ world }) => {
    const { carried, placed, power } = world.state
    return (
      <box style={{ position: "absolute", left: 40, top: 36, gap: 6 }}>
        <text style={{ fontSize: 34, color: "#e8dfcc" }}>{power ? "Go to the stair door" : `Fuses ${carried + placed} / 3`}</text>
        {placed > 0 && !power ? <text style={{ fontSize: 22, color: "#a39b8a" }}>{`In the fuse box: ${placed}`}</text> : null}
      </box>
    )
  },
})
