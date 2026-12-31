import { screen } from "ichor"
import { closeUp } from "../shared/camera.js"

export default screen({
  show: () => true,
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", justifyContent: "flex-end", alignItems: "center", padding: [0, 0, 18, 0] }}>
      <box style={{ backgroundColor: "#101312c9", borderRadius: 6, padding: [7, 16], alignItems: "center", gap: 4 }}>
        <box style={{ flexDirection: "row", gap: 22 }}>
          {["Mouse  Orbit", "Wheel  Zoom", "Q/E  Lower/Raise", closeUp(world.state.aim.far) ? "V  Full length" : "V  Close up", "R  Reset"].map(label =>
            <text key={label} style={{ fontSize: 18, color: "#f4f3ee" }}>{label}</text>)}
        </box>
        <box style={{ flexDirection: "row", gap: 20 }}>
          {["1–3  Outfits", "J  Jeans", "T  Shirt", "K  Jacket", "C  Color"].map(label =>
            <text key={label} style={{ fontSize: 15, color: "#d5d5d0" }}>{label}</text>)}
        </box>
      </box>
    </box>
  ),
})
