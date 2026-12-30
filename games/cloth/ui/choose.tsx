import { screen } from "ichor"
import { COLORS, FABRICS, OVER_THE_LAMP } from "../shared/cloth.js"

/** A quiet row at the lower edge: what the cloth is of, its color, and the way back over the lamp. */
export default screen({
  show: () => true,
  view: ({ world, world: { state } }) => (
    <box style={{ width: "100%", height: "100%", justifyContent: "flex-end", alignItems: "center", padding: [0, 0, 30, 0] }}>
      <box style={{ flexDirection: "row", alignItems: "center", gap: 22, backgroundColor: "#0c0b0ab0", borderRadius: 26, padding: [8, 20] }}>
        <box style={{ flexDirection: "row", gap: 4 }}>
          {FABRICS.map(f => (
            <button key={f} press={() => { state.fabric = f }} style={{ height: 36, padding: [0, 14], borderRadius: 18, justifyContent: "center", backgroundColor: state.fabric === f ? "#4a443c" : "#0c0b0a00" }}>
              <text style={{ fontSize: 20, color: "#efe7da" }}>{f}</text>
            </button>
          ))}
        </box>
        <box style={{ flexDirection: "row", gap: 10 }}>
          {COLORS.map((c, i) => (
            <button key={c} press={() => { state.color = i }} style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: c, borderWidth: 3, borderColor: state.color === i ? "#efe7da" : "#3a362f" }} />
          ))}
        </box>
        <button press={() => world.thing("cloth").put({ at: OVER_THE_LAMP })} style={{ height: 36, padding: [0, 14], borderRadius: 18, justifyContent: "center", backgroundColor: "#0c0b0a00" }}>
          <text style={{ fontSize: 20, color: "#efe7da" }}>drop</text>
        </button>
      </box>
    </box>
  ),
})
