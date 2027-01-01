import { game } from "ichor"
import { display } from "./shared/quality.js"
import { fresh } from "./shared/state.js"
import { press } from "./shared/ride.js"

const pointer = {}
const hidden = { cursor: false } as const

export default game({
  title: "Headlong",
  light: "raster",
  display,
  first: "home",
  state: fresh(),
  theme: ({ world }): import("ichor").Theme =>
    world.state.mode === "ride" || world.state.mode === "crash" ? hidden : pointer,
  uiScale: (_, h) => h / 810,
  rendering: {
    parameters: {
      pos: 0,
      x: 0,
      light: 0,
      rain: 0,
      clock: 0,
      speed: 0,
      hot: 0,
      pull: 0,
      alert: 0,
      sulk: 0,
      look: 0,
      message: 0,
      flash: 0,
      bleed: 0,
      rush: 0,
      letter: -500,
      act: 0,
      tip: -1,
      lane: 0,
      style: 0,
      snap: 0,
      bar: 0,
      wave: 2,
      tier: 2,
    },
    textures: { signs: "signs.png", voice: "voice.png", paint: "paint.png" },
    captures: { wet: { size: [768, 432], mask: 1, eye: [0, 10, 0], turn: 0, down: 0, fov: 72 } },
    raster: {
      surface: "street",
      passes: [{ name: "press", shader: "press", inputs: ["color", "depth", "instance", "world", "paint"], output: "display" }],
    },
  },
  player: { figure: "none", view: "angle", pointer: true, camera_cut: false },
  keys: {
    west: ["a", "left", "pad_left"],
    east: ["d", "right", "pad_right"],
    slow: ["down", "s", "left_trigger", "pad_b", "pad_down"],
    north: ["up", "w", "pad_up"],
    ring: ["space", "pad_a"],
    start: "return",
    retry: ["r", "pad_x"],
    menu: "p",
    help: "h",
    home: "q",
  },
  back: ({ world }) => press(world, "menu"),
})
