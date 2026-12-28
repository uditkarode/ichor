import { kind } from "ichor"

export default kind({
  model: "vault_door",
  label: "vault door",
  state: { open: false },
  hint: ({ self, player }) => (self.open ? "Close the vault" : player.has("keycard") ? "Open the vault" : "The vault. It needs a keycard"),
  pose: ({ self }) => ({ turn: self.open ? 100 : 0, seconds: 1.2 }),
  on: {
    use({ self, by, world }) {
      if (!by.has("keycard")) { self.sound("buzz", { loud: 0.1 }); return by.hint("It needs a keycard. The office is behind the east wing.") }
      self.sound("beep", { loud: 0.2 })
      self.sound("door", { loud: 0.4 })
      self.open = !self.open
      world.camera.shake(0.25)
    },
  },
})
