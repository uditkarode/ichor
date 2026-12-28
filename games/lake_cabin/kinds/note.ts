import { kind } from "ichor"

export default kind({
  model: "note",
  body: "thin",
  hint: () => "Read the note",
  on: {
    use({ self, by, world }) {
      world.state.read = true
      self.sound("paper")
      by.hint("I left the lantern on the west shore of the lake. Bring it home before it is dark. Grandma")
    },
  },
})
