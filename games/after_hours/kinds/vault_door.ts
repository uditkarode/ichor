import { kind } from "ichor"

export default kind({
  model: "vault_door",
  label: "vault door",
  state: { open: false },
  hint: ({ self, player }) => (self.open ? "Close the vault" : player.has("keycard") ? "Open the vault" : "The vault is locked"),
  pose: ({ self }) => ({ turn: self.open ? 105 : 0, seconds: 1.6 }),
  on: {
    use({ self, by, world }) {
      if (!by.has("keycard")) { self.sound("buzz", { loud: 0.1 }); return by.hint("You need the keycard from the office to open this.") }
      self.sound("beep", { loud: 0.2 })
      self.sound("lock", { loud: 0.5 })
      self.open = !self.open
      world.camera.shake(0.25)
    },
  },
})
