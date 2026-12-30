import { screen } from "ichor"

/** One line at the lower edge: what each key does, and whom it dresses. */
export default screen({
  show: () => true,
  view: ({ world }) => (
    <box style={{ width: "100%", height: "100%", justifyContent: "flex-end", alignItems: "center", padding: [0, 0, 30, 0] }}>
      <box style={{ backgroundColor: "#0c0b0ab0", borderRadius: 20, padding: [8, 20] }}>
        <text style={{ fontSize: 20, color: "#efe7da" }}>{`1 all   2 without the jacket   3 jeans only   |   J jeans   T shirt   K jacket   C color   |   X dresses ${world.state.other ? "the other one" : "you"}   |   right mouse button turns the view`}</text>
      </box>
    </box>
  ),
})
