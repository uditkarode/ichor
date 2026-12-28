import { screen } from "ichor"

const ROWS = [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["Leave", "0", "Clear"]]

export default screen({
  layer: 5,
  pauses: true,
  show: ({ world }) => world.state.typing,
  view: ({ world }) => {
    const { tries } = world.thing("safe")
    const press = (key: string): void => {
      const { state } = world
      if (key === "Leave") state.typing = false
      else if (key === "Clear") state.typed = ""
      else state.typed += key
      if (state.typed.length === 4) world.thing("safe").send("check")
    }
    return (
      <box style={{ width: "100%", height: "100%", justifyContent: "center", alignItems: "center" }}>
        <box style={{ backgroundColor: "#1b1e22", borderColor: "#4a5058", borderWidth: 2, borderRadius: 18, padding: 28, gap: 16 }}>
          <box style={{ backgroundColor: "#0a140c", borderRadius: 8, height: 76, justifyContent: "center", alignItems: "center" }}>
            <text style={{ fontSize: 44, fontFamily: "mono", color: "#79e08c", letterSpacing: 14 }}>{world.state.typed.padEnd(4, "-")}</text>
          </box>
          <text style={{ fontSize: 20, textAlign: "center", color: tries < 3 ? "#ff8f80" : "#b9c0c9" }}>
            {tries === 3 ? "4 digits" : `Wrong code. ${tries === 1 ? "1 try" : `${tries} tries`} left`}
          </text>
          {ROWS.map(row => (
            <box key={row.join()} style={{ flexDirection: "row", gap: 12 }}>
              {row.map(key => (
                <button key={key} press={() => press(key)} style={{ width: 104, height: 72, backgroundColor: "#343a42", borderRadius: 10 }}>
                  <text style={{ fontSize: key.length > 1 ? 22 : 32 }}>{key}</text>
                </button>
              ))}
            </box>
          ))}
        </box>
      </box>
    )
  },
})
