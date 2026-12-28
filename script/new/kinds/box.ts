import { kind } from "ichor"

export default kind({
  model: { box: [0.8, 0.5, 0.5], color: "#8a6a44" },
  state: { open: false },
  hint: ({ self }) => (self.open ? null : "Open the box"),
  on: {
    use({ self }) { self.open = true },
  },
})
