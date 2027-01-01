import type { World } from "ichor"
import { choose, menuOptions } from "./ride.js"
import { clamp } from "./road.js"

const ink = "#0b0d10",
  paper = "#fff6de",
  red = "#ff3650",
  yellow = "#ffc21a"
const abs = { position: "absolute" } as const
const fill = { ...abs, left: 0, top: 0, width: "100%", height: "100%" } as const
const row = { flexDirection: "row", alignItems: "center" } as const
const headline = { fontFamily: "anton", color: paper, lineHeight: 1 } as const
const copy = { fontFamily: "overpass", color: ink, lineHeight: 1.25 } as const
const spring = [0.2, 1.5, 0.4, 1] as const
const jagged = [
  [0, 0.09],
  [0.31, 0],
  [0.68, 0.06],
  [1, 0],
  [0.97, 0.88],
  [0.62, 1],
  [0.24, 0.93],
  [0.02, 1],
] as const
const torn = [
  [0.03, 0],
  [0.97, 0.07],
  [1, 0.93],
  [0.55, 1],
  [0, 0.91],
] as const
const tag = [
  [0, 0],
  [0.94, 0.05],
  [1, 0.52],
  [0.95, 1],
  [0.06, 0.95],
] as const
const scraps = [
  ["anton", paper, ink, jagged, 0.1],
  ["anton", ink, paper, torn, 0.1],
  ["abril", yellow, ink, tag, 0.02],
  ["alfa", ink, yellow, jagged, 0.1],
  ["italic", paper, ink, torn, 0.16],
] as const

// The original title picks a repeatable paper, letter case and tilt from the text.
function title(text: string, size: number, x: number, bottom: number, angle = -5) {
  let seed = 7,
    last = -1,
    index = 0
  for (const ch of text.replace("\n", " ")) seed = (seed * 31 + ch.charCodeAt(0)) >>> 0
  const random = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296
  return (
    <box
      style={{
        ...abs,
        left: x,
        top: bottom - size * (text.includes("\n") ? 2.36 : 1.14),
        rotate: angle,
        originX: 0,
        originY: 1,
        alignItems: "flex-start",
        gap: size * 0.08,
      }}
    >
      {text.split("\n").map((line, l) => (
        <box key={l} style={row}>
          {[...line].map((ch, j) => {
            if (ch === " ") return <box key={j} style={{ width: size * 0.37 }} />
            let k
            do k = Math.floor(random() * 5)
            while (k === last)
            last = k
            const letter = ch === ch.toLowerCase() && random() > 0.45 ? ch : ch.toUpperCase()
            const rotate = (random() - 0.5) * 15,
              scale = 0.92 + random() * 0.22,
              em = k === 3 ? size * 0.88 : size,
              y = (random() - 0.5) * 0.13 * em
            const [fontFamily, backgroundColor, color, clipPath, top] = scraps[k]!
            return (
              <box
                key={j}
                style={{
                  backgroundColor,
                  clipPath,
                  padding: [em * top, em * 0.09, em * 0.05, em * 0.09],
                  margin: [0, -em * 0.012],
                }}
                initial={{ opacity: 0, y: -0.5 * em, rotate: 38, scale: 2 }}
                animate={{ opacity: 1, y, rotate, scale }}
                transition={{ duration: 0.34, delay: 0.06 + 0.032 * index++, ease: spring }}
              >
                <text style={{ fontFamily, fontSize: em, lineHeight: 0.9, color }}>{letter}</text>
              </box>
            )
          })}
        </box>
      ))}
    </box>
  )
}

function wheel(size: number) {
  return (
    <box
      style={{ width: size, height: size, alignItems: "center", justifyContent: "center" }}
      initial={{ rotate: 0 }}
      animate={{ rotate: 360 }}
      transition={{ ease: "linear", duration: 26, repeat: Infinity }}
    >
      {[0.965, 0.755].map((d, i) => (
        <box
          key={i}
          style={{
            ...abs,
            left: (size * (1 - d)) / 2,
            top: (size * (1 - d)) / 2,
            width: d * size,
            height: d * size,
            borderRadius: size / 2,
            borderColor: yellow,
            borderWidth: (i ? 0.015 : 0.065) * size,
          }}
        />
      ))}
      {Array.from({ length: 8 }, (_, i) => (
        <box
          key={i}
          style={{
            ...abs,
            left: 0.13 * size,
            top: 0.494 * size,
            width: size * 0.74,
            height: size * 0.0125,
            backgroundColor: yellow,
            rotate: i * 22.5,
          }}
        />
      ))}
      <box style={{ width: size * 0.12, height: size * 0.12, borderRadius: size * 0.06, backgroundColor: yellow }} />
    </box>
  )
}

// Paper edges and printed dots stay in layout coordinates at every resolution.
function sheet(mode: string, w: number) {
  const how = mode === "how",
    over = mode === "over"
  const face: JSX.Polygon = how
    ? [
        [0, 0],
        [1, 0],
        [1, 0.78],
        [0.58, 0.88],
        [0.44, 1],
        [0, 1],
      ]
    : over
      ? [
          [0, 0],
          [0.58, 0],
          [0.46, 0.34],
          [0.6, 0.44],
          [0.5, 1],
          [0, 1],
        ]
      : [
          [0, 0],
          [0.39, 0],
          [0.31, 0.31],
          [0.45, 0.42],
          [0.36, 1],
          [0, 1],
        ]
  const rim: JSX.Polygon = how
    ? [
        [1, 0.78],
        [1, 0.81],
        [0.585, 0.91],
        [0.47, 1],
        [0.44, 1],
        [0.58, 0.88],
      ]
    : over
      ? [
          [0.58, 0],
          [0.62, 0],
          [0.49, 0.33],
          [0.635, 0.435],
          [0.53, 1],
          [0.5, 1],
          [0.6, 0.44],
          [0.46, 0.34],
        ]
      : [
          [0.39, 0],
          [0.425, 0],
          [0.335, 0.3],
          [0.48, 0.415],
          [0.385, 1],
          [0.36, 1],
          [0.45, 0.42],
          [0.31, 0.31],
        ]
  return (
    <box
      pointerEvents="none"
      style={fill}
      initial={{ x: -w * 0.6, skewX: -18 }}
      animate={{ x: 0, skewX: 0 }}
      transition={{ duration: 0.34, ease: [0.1, 0.9, 0.2, 1] }}
    >
      {!how && !over && (
        <box
          style={{
            ...fill,
            backgroundColor: paper,
            clipPath: [
              [0.44, 0],
              [0.446, 0],
              [0.354, 0.295],
              [0.498, 0.41],
              [0.404, 1],
              [0.399, 1],
              [0.488, 0.414],
              [0.344, 0.3],
            ],
          }}
        />
      )}
      <box style={{ ...fill, clipPath: rim, backgroundColor: over ? red : yellow }} />
      <box
        style={{
          ...fill,
          clipPath: face,
          backgroundColor: ink,
          shader: [
            ["mul", "u", "u", w / 15],
            ["mul", "v", "v", 54],
            ["fract", "u", "u", 0],
            ["fract", "v", "v", 0],
            ["sub", "u", "u", 0.5],
            ["sub", "v", "v", 0.5],
            ["mul", "u", "u", "u"],
            ["mul", "v", "v", "v"],
            ["add", "temp", "u", "v"],
            ["step", "temp", 0.052, "temp"],
            ["mul", "temp", "temp", 0.18],
            ["add", "r", "r", "temp"],
            ["mul", "temp", "temp", 0.72],
            ["add", "g", "g", "temp"],
          ],
        }}
      />
      <box
        style={{
          ...abs,
          left: 0,
          top: 0,
          width: w * 0.32,
          height: 810,
          backgroundColor: ink,
          gradient: [ink, "#0b0d1000", 0],
        }}
      />
      {!how && !over && <box style={{ ...abs, left: 0, top: 0, x: -130, y: -162, opacity: 0.9 }}>{wheel(502)}</box>}
    </box>
  )
}

function mascot(w: number, over = false) {
  const width = Math.min(w * (over ? 0.28 : 0.37), over ? 405 : 567),
    height = (width * 300) / 380
  return (
    <box
      pointerEvents="none"
      style={{ ...abs, right: w * (over ? 0.05 : 0.02), bottom: 0, width, height }}
      initial={{ y: height * 0.7 + 40, rotate: -14 }}
      animate={{ y: 40, rotate: 8 }}
      transition={{ duration: 0.42, delay: 0.16, ease: [0.2, 1.4, 0.4, 1] }}
    >
      <image src="handlebars.png" style={fill} />
      <image
        src={over ? "dazed.png" : "hearts.png"}
        style={{
          ...abs,
          width: (width * 166) / 380,
          height: (height * 78) / 300,
          left: (width * 107) / 380,
          top: (height * 87) / 300,
        }}
        animate={{ scale: over ? 1 : [1, 1.16, 1, 1] }}
        transition={{ duration: 0.86, times: [0, 0.18, 0.55, 1], repeat: Infinity }}
      />
      <box
        style={{
          ...abs,
          width: over ? 181 : 206,
          right: "66%",
          top: "-9%",
          backgroundColor: paper,
          padding: [18, 27, 20, 27],
          rotate: -15,
          clipPath: [
            [0, 0.08],
            [0.96, 0],
            [1, 0.72],
            [0.8, 0.78],
            [0.86, 1],
            [0.62, 0.8],
            [0.04, 0.92],
          ],
        }}
      >
        <text style={{ ...headline, fontSize: clamp(w * 0.025, 20, 36), color: ink, textAlign: "center" }}>
          {over ? "Worth it." : "Ooh, cars."}
        </text>
      </box>
    </box>
  )
}

const labels = [
  "Ride",
  "How to ride",
  "Graphics: best",
  "Graphics: balanced",
  "Graphics: fast",
  "Fullscreen: on",
  "Fullscreen: off",
  "Keep riding",
  "Start over",
  "Main menu",
  "Ride again",
  "Got it",
]
function nav(world: World, w: number) {
  const g = world.state
  const size = Math.min(g.mode === "over" ? 48 : 50, w / 26)
  return (
    <box style={{ ...abs, left: w * 0.05, bottom: 36, rotate: -7, originX: 0, originY: 1, alignItems: "flex-start" }}>
      {menuOptions(g).map((id, index) => {
        const name = labels[id]!
        return (
          <button
            name={name}
            key={index}
            focusRing={false}
            style={{ margin: [0, 0, 0, [0, 0.5, 0.22, 0.72][index]! * size] }}
            press={() => choose(world, id)}
            skin={({ hovered, pressed, focused }) => {
              const selected = hovered || pressed || focused || index === g.selection
              return (
                <box
                  style={{
                    position: "relative",
                    originX: 0,
                    originY: 0.5,
                    padding: [size * 0.13, size * 0.75, size * 0.09, size * 0.3],
                  }}
                  animate={{
                    x: (pressed ? 0.5 : selected ? 0.35 : 0) * size,
                    scale: pressed ? 1 : selected ? 1.16 : 1,
                    rotate: selected ? -1.5 : 0,
                  }}
                  transition={{ duration: 0.16, ease: spring }}
                >
                  <box
                    style={{ ...fill, x: -size * 0.12, originX: 0, opacity: selected ? 1 : 0 }}
                    animate={{ scaleX: selected ? 1 : 0 }}
                    transition={{ duration: 0.16 }}
                  >
                    <box
                      style={{
                        ...fill,
                        backgroundColor: red,
                        x: size * 0.09,
                        y: size * 0.1,
                        clipPath: [
                          [0, 0.16],
                          [0.97, 0],
                          [1, 0.74],
                          [0.91, 1],
                          [0.03, 0.92],
                        ],
                      }}
                    />
                    <box
                      style={{
                        ...fill,
                        backgroundColor: yellow,
                        clipPath: [
                          [0, 0.1],
                          [0.96, 0],
                          [1, 0.8],
                          [0.88, 1],
                          [0.02, 0.9],
                        ],
                      }}
                    />
                  </box>
                  <text style={{ ...headline, fontSize: size, color: selected ? ink : paper, letterSpacing: 0.25 }}>
                    {name.toUpperCase()}
                  </text>
                </box>
              )
            }}
          />
        )
      })}
    </box>
  )
}
function home(world: World, w: number) {
  return (
    <box style={fill}>
      {mascot(w)}
      {title("HeadLong", Math.min(170, w * 0.126), w * 0.05, 384, -7)}
      <box
        style={{
          ...abs,
          left: w * 0.06,
          top: 411,
          backgroundColor: paper,
          padding: [15, 29, 11, 21],
          clipPath: torn,
          rotate: -4,
          originX: 0,
          originY: 0,
        }}
      >
        <text style={{ ...copy, fontSize: 19.5 }}>{"Your bike is in love with cars.\nLet it pull. Break away late."}</text>
      </box>
      {world.state.best > 0 && (
        <box
          style={{ ...abs, right: w * 0.04, top: 32, backgroundColor: ink, padding: [14, 23], rotate: 4, clipPath: jagged }}
        >
          <text style={{ ...headline, color: yellow, fontSize: 29 }}>{"Best " + score(world.state.best)}</text>
        </box>
      )}
    </box>
  )
}
export function score(n: number) {
  return Math.round(n)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, ",")
}
export function panel(world: World) {
  const w = world.uiSize.width,
    mode = world.state.mode
  return (
    <box key={mode} style={{ width: "100%", height: "100%" }}>
      {sheet(mode, w)}
      {mode === "menu"
        ? home(world, w)
        : mode === "pause"
          ? title("Paused", Math.min(113, w * 0.084), w * 0.05, 477)
          : mode === "how"
            ? guide(w)
            : results(world, w)}
      {nav(world, w)}
    </box>
  )
}
const steps = [
  ["Wait", "The bike picks a car and reels you in. Let it."],
  ["Break", "swerve off at the last second. Later means a bigger boost."],
  ["Switch", "throw the pull onto the marked car. Hold it with a full bell to break free."],
] as const
const pulls = [
  "Every car pulls differently",
  "Sedan: steady",
  "Taxi: jerky",
  "Bus: heavy, big boost",
  "Sports car: fast",
  "SUV: sways",
  "Van: grabs late",
]
function guide(w: number) {
  const fontSize = clamp(w * 0.0125, 15, 19)
  return (
    <box style={fill}>
      {title("How to ride", Math.min(113, w * 0.084), w * 0.05, 233)}
      <box style={{ ...abs, left: w * 0.05, top: 268, width: w * 0.9, ...row, gap: w * 0.02 }}>
        {steps.map(([heading, description], i) => {
          const color = i === 1 ? paper : ink
          return (
            <box
              key={heading}
              style={{
                width: (w * 0.86) / 3,
                height: 337,
                backgroundColor: ([paper, ink, yellow] as const)[i],
                clipPath: jagged,
                rotate: [-2, 1.6, -1][i],
                y: i === 1 ? -12 : 0,
                padding: [20, w * 0.015],
                borderColor: yellow,
                borderWidth: i === 1 ? 5 : 0,
              }}
            >
              <box style={{ height: 150, backgroundColor: ink, clipPath: torn, alignItems: "center" }}>
                <image src={"lesson" + i + ".png"} style={{ height: 150, width: 220 }} />
              </box>
              <text style={{ ...headline, fontSize: Math.min(58, w * 0.04), color, margin: [12, 0, 4, 0] }}>
                {heading.toUpperCase()}
              </text>
              {i !== 0 && (
                <box style={{ ...row, gap: 5 }}>
                  <text style={{ ...copy, fontSize, color }}>{i === 1 ? "Use" : "Tap"}</text>
                  {(i === 1 ? ["A", "D"] : ["Space"]).map((key, j) => (
                    <box
                      key={key}
                      style={{ padding: [3, 7], backgroundColor: i === 1 ? paper : ink, clipPath: tag, rotate: j ? 4 : -3 }}
                    >
                      <text style={{ ...copy, fontSize: 14, color: i === 1 ? ink : paper }}>{key}</text>
                    </box>
                  ))}
                  <text style={{ ...copy, fontSize, color }}>to</text>
                </box>
              )}
              <text style={{ ...copy, fontSize, color }}>{description}</text>
            </box>
          )
        })}
      </box>
      <box style={{ ...abs, ...row, left: w * 0.05, top: 632, gap: 7, rotate: -1.5 }}>
        {pulls.map((s, i) => (
          <box
            key={s}
            style={{
              backgroundColor: i ? red : ink,
              padding: [9, i ? 14 : 3],
              clipPath: torn,
              rotate: i % 2 === 0 ? 1.6 : 0,
            }}
          >
            <text style={{ ...headline, fontSize: clamp(w * 0.0148, 19, 22), fontWeight: "bold", color: i ? paper : yellow }}>
              {s}
            </text>
          </box>
        ))}
      </box>
    </box>
  )
}

const collisions = {
  sedan: "You hugged a\nsedan",
  taxi: "You hugged a\ntaxi",
  suv: "You hugged\nan SUV",
  van: "You hugged a\ndelivery van",
  sport: "You hugged a\nsports car",
  bus: "You hugged a\nbus",
  door: "You met a\ncar door",
}
function results(world: World, w: number) {
  const g = world.state
  const grade = g.score > 60000 ? "S" : g.score > 30000 ? "A" : g.score > 12000 ? "B" : g.score > 3000 ? "C" : "D"
  const elapsed = world.time - g.resultsAt
  const count = 1 - (1 - clamp((elapsed - 0.25) / 0.8)) ** 3
  const stats = [
    ["Slingshots", g.slings],
    ["Best chain", "x" + g.maxChain],
    ["Distance", (g.dist / 1000).toFixed(2) + " km"],
    ["Close shaves", g.near],
    ["Top speed", Math.round(g.top * 3.6) + " km/h"],
  ] as const
  const diameter = Math.min(324, w * 0.26)
  return (
    <box style={fill}>
      {mascot(w, true)}
      <box
        style={{
          ...abs,
          top: 40,
          right: w * 0.05,
          width: diameter,
          height: diameter,
          alignItems: "center",
          justifyContent: "center",
        }}
        initial={{ opacity: 0, rotate: -50, scale: 3 }}
        animate={{ opacity: 1, rotate: 9, scale: 1 }}
        transition={{ delay: 0.5, duration: 0.32, ease: [0.2, 1.3, 0.4, 1] }}
      >
        <box
          style={{
            ...abs,
            left: diameter * 0.03,
            top: diameter * 0.03,
            width: diameter * 0.94,
            height: diameter * 0.94,
            borderRadius: diameter / 2,
            backgroundColor: ink,
          }}
        />
        {wheel(diameter)}
        <box
          style={{
            ...abs,
            left: diameter * 0.15,
            top: diameter * 0.15,
            width: diameter * 0.7,
            height: diameter * 0.7,
            borderRadius: diameter * 0.35,
            backgroundColor: ink,
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <text style={{ ...headline, fontSize: diameter * 0.67, textShadow: { x: 10, y: 10, color: red } }}>
            {grade}
          </text>
        </box>
      </box>
      {title(collisions[g.by], Math.min(84, w * 0.058), w * 0.05, 367)}
      <box style={{ ...abs, ...row, left: w * 0.05, top: 388, gap: 18, originX: 0, originY: 1, rotate: -5 }}>
        <box
          style={{
            backgroundColor: yellow,
            padding: [12, 31, 6, 22],
            clipPath: [
              [0, 0.07],
              [0.98, 0],
              [1, 0.9],
              [0.03, 1],
            ],
          }}
        >
          <text style={{ ...headline, fontSize: Math.min(135, w * 0.095), color: ink }}>{score(g.score * count)}</text>
        </box>
        <box style={{ backgroundColor: g.newBest ? red : ink, clipPath: jagged, padding: [13, 17], rotate: 7 }}>
          <text style={{ ...headline, fontSize: 27 }}>{g.newBest ? "New personal best" : "Best " + score(g.best)}</text>
        </box>
      </box>
      <box style={{ ...abs, ...row, left: w * 0.05, top: 557, gap: 9, originX: 0, originY: 1, rotate: -4 }}>
        {stats.map(([label, value], i) => {
          const color = i % 2 ? paper : ink
          return (
            <box key={label} style={{ backgroundColor: i % 2 ? "#2a2d33" : paper, clipPath: torn, padding: [10, 15, 8, 13] }}>
              <text style={{ ...copy, fontSize: 15, color }}>{label}</text>
              <text style={{ ...headline, fontSize: 30, color }}>{value}</text>
            </box>
          )
        })}
      </box>
    </box>
  )
}
