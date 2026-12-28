import { screen } from "ichor"
import { cover, INK, PALE, PAPER, RED, YELLOW } from "../shared/colors.js"
import { ITEMS, money, NAMES, worth } from "../shared/items.js"

export default screen({
  layer: 10,
  pauses: true,
  show: ({ world }) => world.stage !== "play",
  view: ({ world, player }) => {
    const { taken, seen, alarms, took, tries } = world.state
    const won = world.stage === "won"
    const again = () => {
      Object.assign(world.state, { tries: tries + 1, help: "none", taken: [], seen: 0, alarms: 0, alarm_until: -1, leaving: false, took: 0 })
      for (const t of player.items) t.remove()
      world.goTo("museum")
    }
    const facts = won ? [["Time", `${Math.floor(took / 60)}:${String(Math.floor(took % 60)).padStart(2, "0")}`], ["Seen by guards", seen ? "Yes" : "No"], ["Alarm went off", alarms ? "Yes" : "No"]] as const : []
    return (
      <box style={{ ...cover, backgroundColor: "#0b0c0ee6" }}>
        <box style={{ position: "absolute", left: 150, top: 90, width: 900 }}>
          <text style={{ fontFamily: "title", fontSize: 190, lineHeight: 0.9, color: won ? YELLOW : RED }}>{won ? "YOU GOT AWAY" : "CAUGHT"}</text>
          {won ? null : <text style={{ fontSize: 34, color: PAPER, margin: [18, 0, 0, 0] }}>{world.ending}</text>}
          {won ? (
            <box style={{ width: 620, margin: [28, 0, 0, 0], gap: 8 }}>
              {NAMES.map(n => (
                <box key={n} style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <text style={{ fontSize: 27, color: taken.includes(n) ? PAPER : "#8a8376" }}>{ITEMS[n].name}</text>
                  <text style={{ fontSize: 27, color: taken.includes(n) ? PAPER : "#8a8376" }}>{taken.includes(n) ? money(ITEMS[n].worth) : "Left behind"}</text>
                </box>
              ))}
              <box style={{ height: 2, margin: [8, 0], backgroundColor: PALE }} />
              <box style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                <text style={{ fontSize: 27, color: PALE }}>Total</text>
                <text style={{ fontFamily: "title", fontSize: 62, color: YELLOW }}>{money(worth(taken))}</text>
              </box>
              {facts.map(([what, is]) => (
                <box key={what} style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <text style={{ fontSize: 23, color: PALE }}>{what}</text>
                  <text style={{ fontSize: 23, color: PALE }}>{is}</text>
                </box>
              ))}
            </box>
          ) : null}
          <button press={again} first focused={{ backgroundColor: PAPER }} style={{ alignSelf: "flex-start", backgroundColor: YELLOW, padding: [14, 44], margin: [32, 0, 0, 0] }}>
            <text style={{ fontSize: 32, color: INK }}>{won ? "Play again" : "Try again"}</text>
          </button>
        </box>
      </box>
    )
  },
})
