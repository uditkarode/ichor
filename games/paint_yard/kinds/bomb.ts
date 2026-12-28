import { kind } from "ichor"
import { BLUE } from "../shared/colors.js"
import { drops, score } from "../shared/rules.js"

export default kind({
  model: { box: [0.12, 0.12, 0.12], color: "#2f8dff" },
  body: "loose",
  weight: 0.5,
  most: 4,
  state: { age: 0 },
  on: {
    tick({ self, world }) {
      self.age += world.dt
      if (self.age < 1.3) return
      const at = [self.at[0], self.at[1] + 0.2, self.at[2]] as const
      for (const x of world.blast(at, { meters: 4.5, speed: 7 })) {
        if (x.kind === "drone") x.send("burst")
        if (x.kind === "painter") x.send("painted")
      }
      // Paint on all that is around it.
      for (let i = 0; i < 14; i++) {
        const turn = i * 2.4, down = 1 - (i / 14) * 1.5
        const hit = world.ray(at, { along: [Math.sin(turn), -down, Math.cos(turn)], meters: 4 }, { people: false, past: self })
        if (hit) world.spawn("blue_splat", { at: hit.at, up: hit.normal, seconds: 40 })
      }
      drops(world, at, [0, 1, 0], "blue_drop", 16)
      world.effect("dust", at, { size: 2.4, color: BLUE })
      self.sound("bang", { loud: 0.6 })
      score(world, 0)
      self.remove()
    },
  },
})
