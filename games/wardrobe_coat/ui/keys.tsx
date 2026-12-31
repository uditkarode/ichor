import { screen } from "ichor"
import { closeUp } from "../shared/camera.js"

export default screen({
  show: () => true,
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", justifyContent: "flex-end", alignItems: "center", padding: [0, 0, 18, 0] }}>
      <box style={{ flexDirection: "row", gap: 20, backgroundColor: "#101312c9", borderRadius: 6, padding: [7, 16] }}>
        {["Mouse  Orbit", "Wheel  Zoom", "Q/E  Height", closeUp(world.state.aim.far) ? "V  Full length" : "V  Close up", "K  Coat", "R  Reset"].map(label =>
          <text key={label} style={{ fontSize: 17, color: "#f4f3ee" }}>{label}</text>)}
      </box>
    </box>
  ),
})
