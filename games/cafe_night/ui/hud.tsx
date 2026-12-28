import { screen } from "ichor"
export default screen({
  show: ({ world }) => world.stage === "play",
  view: ({ player, world }) => (
    <box style={{ position: "absolute", left: 32, bottom: 32, gap: 8 }}>
      {player.items.map(i => <text key={i.name}>{i.name}</text>)}
      {world.state.alarm && <text style={{ color: "#ff4030" }}>Alarm</text>}
      <bar value={world.thing("guard").notice} style={{ width: 200, height: 6 }} />
      <button press={() => world.restart()}>Again</button>
    </box>
  ),
})
