import { screen } from "ichor"
import { INK, KEYS, PAPER, RED, SOFT } from "../shared/colors.js"

export default screen({
  layer: 10,
  pauses: true,
  show: ({ world }) => !world.state.started,
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", backgroundColor: "#1a1d2466", justifyContent: "center", alignItems: "center" }}>
      <box style={{ width: 860, backgroundColor: PAPER, borderRadius: 14, padding: [52, 64], alignItems: "center", gap: 26, color: INK }}>
        <text style={{ fontSize: 88, fontFamily: "serif" }}>Parcels</text>
        <box style={{ width: 90, height: 4, backgroundColor: RED, borderRadius: 2 }} />
        <text style={{ fontSize: 27, textAlign: "center", lineHeight: 1.45 }}>
          {"Colette, Marcel and Yuna are waiting for their parcels.\nTake each parcel from the bench to the person whose name is on it.\nDeliver them all before the time runs out."}
        </text>
        <box style={{ flexDirection: "row", gap: 40, padding: [8, 0] }}>
          {KEYS.map(([key, what]) => (
            <box key={key} style={{ alignItems: "center", gap: 8 }}>
              <text style={{ fontSize: 22, fontWeight: "bold", borderColor: INK, borderWidth: 2, borderRadius: 8, padding: [6, 14] }}>{key}</text>
              <text style={{ fontSize: 21, color: SOFT }}>{what}</text>
            </box>
          ))}
        </box>
        <button press={() => { world.state.started = true }} style={{ backgroundColor: RED, borderRadius: 10, padding: [18, 60] }}>
          <text style={{ fontSize: 30, fontWeight: "bold", color: "#ffffff" }}>Start</text>
        </button>
      </box>
    </box>
  ),
})
