import { screen } from "ichor"
import { INK, PAPER, RED, SOFT } from "../shared/colors.js"
import { clock, delivered, ROUND, secondsLeft } from "../shared/round.js"

export default screen({
  layer: 10,
  pauses: true,
  show: ({ world }) => world.stage !== "play",
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", backgroundColor: "#1a1d2466", justifyContent: "center", alignItems: "center" }}>
      <box style={{ width: 760, backgroundColor: PAPER, borderRadius: 14, padding: [52, 64], alignItems: "center", gap: 26, color: INK }}>
        <text style={{ fontSize: 68, fontFamily: "serif" }}>{world.stage === "won" ? "All delivered" : "Time's up"}</text>
        <box style={{ width: 90, height: 4, backgroundColor: RED, borderRadius: 2 }} />
        <text style={{ fontSize: 34 }}>{`You delivered ${delivered(world)} of ${ROUND.length} parcels`}</text>
        <box style={{ gap: 12, width: 420 }}>
          {ROUND.map(r => {
            const { got } = world.thing(r.who)
            return (
              <box key={r.name} style={{ flexDirection: "row", alignItems: "center", gap: 16 }}>
                <box style={{ width: 34, height: 24, borderRadius: 4, backgroundColor: r.color, opacity: got ? 1 : 0.35 }} />
                <text style={{ fontSize: 26, flexGrow: 1, color: got ? INK : SOFT }}>{r.name}</text>
                <text style={{ fontSize: 22, color: got ? "#3f6b46" : SOFT }}>{got ? "Delivered" : "Still waiting"}</text>
              </box>
            )
          })}
        </box>
        {world.stage === "won" && <text style={{ fontSize: 24, color: SOFT }}>{`${clock(secondsLeft(world))} left on the clock`}</text>}
        <button press={() => world.restart()} style={{ backgroundColor: RED, borderRadius: 10, padding: [16, 52] }}>
          <text style={{ fontSize: 28, fontWeight: "bold", color: "#ffffff" }}>Play again</text>
        </button>
      </box>
    </box>
  ),
})
