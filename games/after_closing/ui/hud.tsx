import { screen } from "ichor"
import { GOLD, PAPER, SOFT } from "../shared/colors.js"

const Loot = ({ name, got, must }: { name: string; got: boolean; must?: boolean }): JSX.Element => (
  <box style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
    <box style={{ width: 16, height: 16, borderRadius: 8, borderWidth: 2, borderColor: got ? GOLD : SOFT, backgroundColor: got ? GOLD : "#00000000" }} />
    <text style={{ fontSize: 24, color: got ? GOLD : PAPER }}>{must ? name : `${name} (optional)`}</text>
  </box>
)

export default screen({
  shows: ["prompt", "message", "lines"],
  show: ({ world }) => world.stage === "play" && !world.dialogue,
  view: ({ world, player }) => {
    const { diamond, mask, portrait } = world.state, { keys } = world.settings
    return (
      <>
        <box style={{ position: "absolute", left: 44, top: 40, gap: 10, padding: [18, 24], borderRadius: 10, backgroundColor: "#12141ac0" }}>
          <Loot name="Blue diamond" got={diamond} must />
          <Loot name="Golden mask" got={mask} />
          <Loot name="Small portrait" got={portrait} />
          <text style={{ fontSize: 20, color: SOFT, margin: [6, 0, 0, 0] }}>{diamond ? "Take the diamond to Ines in the lobby." : player.has("keycard") ? "Open the vault. It is north of the main hall." : "Get the vault keycard from the office behind the east wing."}</text>
        </box>
        <box style={{ position: "absolute", left: 0, right: 0, bottom: 44, alignItems: "center", gap: 12 }}>
          {world.lines.map(l => <text key={l.who} style={{ fontSize: 28, padding: [8, 18], borderRadius: 8, color: PAPER, backgroundColor: "#12141ac0" }}>{`${l.who}: ${l.text}`}</text>)}
          {world.message ? <text style={{ fontSize: 28, padding: [8, 18], borderRadius: 8, color: GOLD, backgroundColor: "#12141ac0" }}>{world.message}</text> : null}
          {world.prompt && !world.message ? <text style={{ fontSize: 24, padding: [8, 18], borderRadius: 8, color: PAPER, backgroundColor: "#12141ac0" }}>{`${keys["use"]?.toUpperCase()}  ${world.prompt}`}</text> : null}
        </box>
        <text style={{ position: "absolute", right: 44, bottom: 44, fontSize: 20, color: SOFT, padding: [8, 14], borderRadius: 8, backgroundColor: "#12141a90" }}>{`${keys["walk"]}: walk   ${keys["run"]}: run   ${keys["sneak"]}: sneak${player.has("tin") ? `   ${keys["throw"]}: throw where you point` : ""}`}</text>
      </>
    )
  },
})
