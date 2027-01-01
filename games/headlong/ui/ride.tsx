import { graphics, screen } from "ichor"
import type { World, Color } from "ichor"
import { STAGE, point, clamp } from "../shared/road.js"
import { PATTERNS, PULLS } from "../shared/patterns.js"
import { panel, score } from "../shared/menu.js"

const ink = "#0b0d10",
  paper = "#fff6de",
  red = "#ff3650",
  yellow = "#ffc21a"
const heavy = { fontWeight: "bold", letterSpacing: -0.6, color: paper } as const
const row = { flexDirection: "row", alignItems: "center" } as const
const abs = { position: "absolute" } as const
const cuts = [
  "Slingshot",
  "Great!",
  "Perfect!",
  "Clipped",
  "Hairline",
  "Close call",
  "Stage clear",
  "Threaded",
  "Doored",
  "Go!",
  ...PATTERNS.map((p) => p.n),
]
function numbers(text: string, h: number, color: Color = paper) {
  return (
    <box style={row}>
      {[...text].map((c, i) => {
        const index = "0123456789,.x".indexOf(c)
        if (index < 0) return null
        const w = (h * 68) / 132
        return (
          <box
            key={i}
            style={{
              width: w * (index === 1 ? 0.66 : index === 10 || index === 11 ? 0.48 : 0.9),
              height: h,
              alignItems: "center",
            }}
          >
            <image src="numbers.png" cut={[index * 68, 0, 68, 132]} tint={color} style={{ width: w, height: h }} />
          </box>
        )
      })}
    </box>
  )
}
function label(s: string, size: number, bg: Color = ink, color: Color = paper) {
  return (
    <box style={{ backgroundColor: bg, padding: [5, 12], rotate: -4, skewX: -4, alignSelf: "center" }}>
      <text style={{ ...heavy, color, fontSize: size }}>{s}</text>
    </box>
  )
}
function target(world: World) {
  const g = world.state,
    c = g.cars.find((c) => c.id === g.lock),
    next = g.cars.find((c) => c.id === g.other)
  const v = next && !g.hot && g.nerve >= 15 ? world.camera.project(point(next.s, next.x, next.T.h + 0.55)) : null
  const a = c ? world.camera.project(point(c.s - c.T.hl, c.x - c.T.hw - 0.15, c.T.h + 0.15)) : null
  const b = c ? world.camera.project(point(c.s - c.T.hl, c.x + c.T.hw + 0.15, 0)) : null
  const now = g.hot > 0 && g.tti < 0.8
  const color = g.hot ? yellow : red
  return (
    <box style={{ ...abs, width: "100%", height: "100%" }}>
      {v && (
        <box
          style={{
            ...abs,
            left: v[0] - 21,
            top: v[1] - 34,
            width: 42,
            height: 36,
            backgroundColor: ink,
            clipPath: [
              [0, 0],
              [1, 0],
              [0.5, 1],
            ],
          }}
        >
          <box
            style={{
              ...abs,
              left: 6,
              top: 4,
              width: 30,
              height: 25,
              backgroundColor: yellow,
              clipPath: [
                [0, 0],
                [1, 0],
                [0.5, 1],
              ],
            }}
          />
        </box>
      )}
      {c && g.pull > 0.2 && a && b && b[0] - a[0] < world.uiSize.width * 0.6 && (
        <box
          style={{
            ...abs,
            left: a[0],
            top: a[1],
            width: b[0] - a[0],
            height: b[1] - a[1],
            opacity: clamp((g.pull - 0.2) * 2.2),
          }}
        >
          {[0, 1, 2, 3].map((i) => (
            <box
              key={i}
              style={{
                ...abs,
                left: i === 1 || i === 2 ? b[0] - a[0] - 18 : -3,
                top: i > 1 ? b[1] - a[1] - 18 : -3,
                width: 21,
                height: 21,
                rotate: 90 * i,
                backgroundColor: color,
                clipPath: [
                  [0, 0],
                  [1, 0],
                  [0.72, 0.28],
                  [0.28, 0.28],
                  [0.28, 0.72],
                  [0, 1],
                ],
              }}
            />
          ))}
          <box style={{ ...abs, top: -48, left: (b[0] - a[0]) / 2 - 160, width: 320, alignItems: "center" }}>
            {label(
              now ? (g.x < c.x ? "<< Break" : "Break >>") : g.hot ? "Wait…" : PULLS[c.k].say,
              22,
              now ? yellow : g.hot ? ink : red,
              now ? ink : g.hot ? yellow : paper,
            )}
          </box>
        </box>
      )}
    </box>
  )
}
function hud(world: World) {
  const g = world.state,
    w = world.uiSize.width,
    notice = cuts.indexOf(g.notice),
    prog = (g.dist % STAGE) / STAGE,
    X = g.crossing
  return (
    <box pointerEvents="none" style={{ width: "100%", height: "100%" }}>
      {target(world)}
      <box style={{ ...abs, left: 32, top: 24, rotate: -5, originX: 0, originY: 0, alignItems: "flex-start" }}>
        <box style={{ backgroundColor: ink, padding: [0, 12], skewX: -2 }}>
          <box style={{ ...abs, left: 10, bottom: -7, width: "100%", height: 12, backgroundColor: yellow, rotate: -3 }} />
          {numbers(score(g.shown), 89)}
        </box>
        {g.chain > 0 && (
          <box style={{ ...row, gap: 6 }}>
            <box style={{ backgroundColor: yellow, rotate: -5, padding: [0, 6] }}>
              {numbers("x" + (1 + g.chain * 0.25).toFixed(2).replace(/0$/, ""), 42, ink)}
            </box>
            <box style={{ width: 125, height: 11, padding: 2, backgroundColor: ink }}>
              <box style={{ width: (121 * g.chainT) / 5.5, height: 7, backgroundColor: yellow }} />
            </box>
          </box>
        )}
      </box>
      <box style={{ ...abs, right: 36, top: 22, rotate: 4, alignItems: "flex-end", gap: 12 }}>
        <box style={{ ...row, padding: [0, 10], gap: 4, backgroundColor: ink }}>
          {numbers((g.dist / 1000).toFixed(2), 57)}
          <text style={{ ...heavy, fontSize: 24, color: yellow }}>km</text>
        </box>
        <box style={{ width: 189, height: 13, backgroundColor: ink, padding: 3 }}>
          <box style={{ width: 183 * prog, height: 7, backgroundColor: paper }} />
          <image
            src="spokes.png"
            style={{ ...abs, width: 48, height: 48, top: -17, left: 183 * prog - 21, rotate: g.dist * 6 }}
          />
        </box>
        {g.dist % STAGE > STAGE - 170 && label("Rush", 28, red)}
      </box>
      <box style={{ ...abs, left: 10 + Math.sin(g.denied * 70) * g.denied * 18, bottom: 0, width: 374, height: 164 }}>
        <image src={"bell" + (g.nerve >= 100 ? 2 : g.nerve >= 15 ? 1 : 0) + ".png"} style={{ width: 374, height: 164 }} />
        <box
          style={{
            ...abs,
            left: 98,
            bottom: 51,
            width: (202 * g.nerve) / 100,
            height: 13,
            skewX: -26,
            rotate: -3,
            originX: 0,
            backgroundColor: g.nerve >= 100 ? yellow : paper,
          }}
        />
        {g.free > 0 && g.t > 3.6 && <box style={{ ...abs, top: -7, left: 31 }}>{label("Bike sulking", 22, yellow, ink)}</box>}
      </box>
      {g.t < 6.5 && !g.slings && (
        <image
          src="hints.png"
          style={{ ...abs, top: 0, left: (w - 764) / 2, width: 764, height: 102, opacity: clamp((6.5 - g.t) * 3) }}
        />
      )}
      {g.actT > 0 && (
        <box style={{ ...abs, right: 0, bottom: 0, width: 676, height: 170, opacity: clamp(g.actT * 2) }}>
          <image src={"stage" + (g.act % 4) + ".png"} style={{ width: 676, height: 170 }} />
          <box style={{ ...abs, top: -8, right: 44 }}>{label((g.act * 0.6).toFixed(1) + " km", 26, yellow, ink)}</box>
        </box>
      )}
      {X && X.J > g.S && X.J - g.S < 95 && X.x * X.dir < 3 && (
        <box style={{ ...abs, left: w / 2 - 140, top: 144, width: 280 }}>
          {label(X.dir > 0 ? ">> Crossing" : "Crossing <<", 34, red)}
        </box>
      )}
      {g.noticeT > 0 && notice >= 0 && (
        <box
          style={{
            ...abs,
            left: w / 2 - 320,
            width: 640,
            top: 226 + g.noticeT * 37,
            alignItems: "center",
            rotate: -5,
            opacity: clamp(g.noticeT * 5),
          }}
        >
          <image src={"cut" + (notice + 7) + ".png"} style={{ height: 102 }} />
          {g.points > 0 && label("+" + score(g.points), 33, red)}
        </box>
      )}
      {g.t < 0.43 && (
        <image
          src="cut16.png"
          style={{ ...abs, left: w / 2 - 79, top: 320, width: 157, height: 124, opacity: clamp((0.43 - g.t) * 5) }}
        />
      )}
    </box>
  )
}
export default screen({
  shows: ["prompt"],
  viewKey({ world }) {
    const g = world.state
    if (g.mode === "ride" || (g.mode === "over" && world.time - g.resultsAt < 1.05)) return null
    const key = [g.mode, g.selection, g.tier, g.best, graphics.full_screen, world.uiSize.width]
    return g.mode === "over"
      ? [...key, g.by, g.score, g.newBest, g.slings, g.maxChain, g.dist, g.near, g.top]
      : key
  },
  view({ world }) {
    const mode = world.state.mode
    return mode === "crash" ? <box /> : mode === "ride" ? hud(world) : panel(world)
  },
})
