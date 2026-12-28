import { screen } from "ichor"
import { cover, INK, PALE, PAPER, YELLOW } from "../shared/colors.js"

export default screen({
  layer: 10,
  pauses: true,
  show: ({ world }) => !world.state.begun,
  view: ({ world }) => {
    const choices: readonly (readonly [string, () => void])[] = [
      ["New game", () => { world.state.begun = true; world.play("opening") }],
      ["Settings", () => { world.openMenu("settings") }],
      ["Quit", () => { world.quit() }],
    ]
    return (
      <box style={cover}>
        <box style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: 700, backgroundColor: YELLOW }}>
          <text style={{ position: "absolute", left: 84, top: 150, fontFamily: "title", fontSize: 300, lineHeight: 0.84, color: INK }}>{"AFTER\nHOURS"}</text>
          <box style={{ position: "absolute", left: 84, right: 84, top: 690 }}>
            {choices.map(([text, press], i) => (
              <button key={text} name={text} press={press} first={i === 0} focused={{ backgroundColor: INK, color: PAPER }} style={{ height: 70, alignItems: "flex-start", padding: [0, 20], margin: [0, 0, 0, -20], color: INK }}>
                <text style={{ fontSize: 36 }}>{text}</text>
              </button>
            ))}
          </box>
        </box>
        <text style={{ position: "absolute", right: 60, bottom: 48, fontSize: 22, color: PALE }}>Paintings: The Metropolitan Museum of Art, open collection</text>
      </box>
    )
  },
})
