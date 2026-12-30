import { screen } from "ichor"
import { DIM, INK, PALE, PAPER, RED, YELLOW } from "../shared/colors.js"
import { ITEMS, money, NAMES } from "../shared/items.js"

const Key = ({ name }: { name: string }) => (
  <box style={{ minWidth: 34, height: 34, padding: [0, 9], alignItems: "center", justifyContent: "center", backgroundColor: PAPER }}>
    <text style={{ fontSize: 22, color: INK }}>{name.length === 1 ? name.toUpperCase() : name}</text>
  </box>
)

export default screen({
  shows: ["prompt", "message", "lines"],
  show: ({ world }) => world.stage === "play" && world.state.begun && !world.dialogue,
  view: ({ world, player }) => {
    const { taken, alarm_until } = world.state, { keys } = world.settings
    const goal = taken.includes("diamond") ? "Go back to Ines in the lobby" : player.has("keycard") ? "Steal the diamond from the vault" : "Find the keycard in the office"
    const alarm = world.time < alarm_until
    return (
      <>
        <box style={{ position: "absolute", left: 48, top: 44, padding: [12, 22, 18, 22], backgroundColor: "#0d0e10b0" }}>
          <text style={{ fontFamily: "title", fontSize: 50, color: alarm ? RED : YELLOW }}>{(alarm ? "Hide until the alarm stops" : goal).toUpperCase()}</text>
          <box style={{ margin: [16, 0, 0, 0], gap: 7 }}>
            {NAMES.map(n => {
              const got = taken.includes(n)
              return (
                <box key={n} style={{ width: 330, flexDirection: "row", justifyContent: "space-between" }}>
                  <text style={{ fontSize: 23, color: got ? PAPER : n === "diamond" ? PALE : DIM }}>{ITEMS[n].name}</text>
                  <text style={{ fontSize: 23, color: PAPER }}>{got ? money(ITEMS[n].worth) : ""}</text>
                </box>
              )
            })}
          </box>
        </box>
        <box style={{ position: "absolute", left: 0, right: 0, bottom: 60, alignItems: "center", gap: 14 }}>
          {world.lines.map(l => <text key={l.who} subtitles style={{ fontSize: 30, padding: [6, 16], color: PAPER, backgroundColor: "#0d0e10b0" }}>{`${l.who}: ${l.text}`}</text>)}
          {world.message ? <text subtitles style={{ fontSize: 30, padding: [6, 16], color: YELLOW, backgroundColor: "#0d0e10b0" }}>{world.message}</text> : null}
          {world.prompt && !world.message ? (
            <box style={{ flexDirection: "row", alignItems: "center", gap: 14, padding: [8, 16, 8, 8], backgroundColor: "#0d0e10b0" }}>
              <Key name={keys.use} />
              <text style={{ fontSize: 26, color: PAPER }}>{world.prompt}</text>
            </box>
          ) : null}
        </box>
        {world.time < 40 || player.has("tin") ? (
          <box style={{ position: "absolute", right: 48, bottom: 56, gap: 10, padding: [16, 18], backgroundColor: "#0d0e10b0", transition: 0.4, leave: { opacity: 0 } }}>
            {([["Walk", keys.walk], ["Run", keys.run], ["Sneak", keys.sneak], ...(player.has("tin") ? [["Throw", keys.throw] as const] : [])] as const).map(([does, key]) => (
              <box key={does} style={{ flexDirection: "row", justifyContent: "flex-end", alignItems: "center", gap: 14 }}>
                <text style={{ fontSize: 23, color: PALE }}>{does}</text>
                <Key name={key} />
              </box>
            ))}
          </box>
        ) : null}
      </>
    )
  },
})
