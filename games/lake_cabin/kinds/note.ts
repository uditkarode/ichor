import { kind } from "ichor"

export default kind({
  model: "note",
  body: "thin",
  hint: () => "Read the note",
  on: {
    use({ self, by, world }) {
      world.state.read = true
      self.sound("paper")
      by.hint("I left my lantern on the west side of the lake. Please bring it back to the cabin before it gets dark. Love, Grandma")
    },
  },
})
