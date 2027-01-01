import { pivot } from "./pivots.js"
import type { Copies, Copy, Thing } from "ichor"
import { copies } from "ichor"
import { rng, deg, point, heading, roadY } from "./road.js"
import type { Parked, Ride } from "./state.js"
import { signs as S } from "./signs.js"

export const scenery = [
  "block",
  "pole",
  "signal",
  "trunk",
  "leaf",
  "bench",
  "tank",
  "bin",
  "hydrant",
  "ped",
  "awn",
  "bridge",
  "wires",
  "sign",
] as const
const lin = (color: string) => [1, 3, 5].map((i) => Math.pow(parseInt(color.slice(i, i + 2), 16) / 255, 2.2))
type Style = { aI?: number[]; aCol?: number[]; aT?: number[]; aUV?: number[]; aW?: number[]; aGl?: number[] }

type Model = (typeof scenery)[number]
type Section = {
  origin: number
  block: number
  group: Partial<Record<Model, Readonly<Copy>[]>>
  packed: Readonly<Copies>[]
  parked: Parked[]
}
export type City = { origin: number; parked: Parked[]; next: Section | null }

function section(origin: number): Section {
  return { origin, block: origin / 60 - 1, group: {}, packed: [], parked: [] }
}

// Build one block or pack one model per tick. The active street stays
// untouched until the road and all of the new scenery can switch together.
function prepare(next: Section) {
  if (next.block <= next.origin / 60 + 5) {
    buildings(next, next.block++)
  } else {
    const name = scenery[next.packed.length]
    if (!name) return
    next.packed.push(copies(next.group[name] ?? []))
    delete next.group[name]
  }
}

export function city(self: Thing, g: Ride, origin: number) {
  const current = g.city
  if (current.origin === origin) {
    // A retry resets the doors but keeps the geometry under the rider.
    if (!g.parked.length) g.parked = current.parked.map((p) => ({ ...p }))
    if (current.next && current.next.packed.length < scenery.length) prepare(current.next)
    return
  }

  // On first load or a jump to another section, finish the missing work now.
  const next = current.next?.origin === origin ? current.next : section(origin)
  while (next.packed.length < scenery.length) prepare(next)
  for (let i = 0; i < scenery.length; i++) self.show(next.packed[i]!, { model: scenery[i]! })
  // Keep door and collision state that changed while the next section was being built.
  g.parked = next.parked.map((p) => g.parked.find((old) => old.s === p.s && old.sd === p.sd) ?? { ...p })
  current.parked = next.parked
  current.origin = origin
  current.next = section(origin + 60)
}

function buildings({ origin, group, parked }: Section, c: number) {
  function add(
    name: (typeof scenery)[number] | "bld" | "trim" | "walk",
    x: number,
    y: number,
    z: number,
    sx: number,
    sy: number,
    sz: number,
    ry = 0,
    a: Style = {},
    rx = 0,
  ) {
    const depth = -z - origin
    if (depth < -60 || depth > 360 || (depth > 205 && ["trim", "ped", "bin", "bench", "hydrant", "wires"].includes(name)))
      return
    const box = name === "bld" || name === "walk" || name === "trim"
    const model = box ? "block" : name
    const tag =
      name === "bld"
        ? 11
        : name === "walk"
          ? 12
          : name === "trim"
            ? 13
            : name === "sign"
              ? 14
              : name === "leaf"
                ? 15
                : name === "ped"
                  ? 16
                  : 17
    const data = a.aI ? [a.aI[0]!, a.aI[1]!, 12 + roadY(-z), a.aI[3]!] : (a.aUV ?? a.aCol ?? [1, 1, 1, 0])
    const turn = (heading(-z) - ry) * deg
    const batch = (group[model] ??= [])
    batch.push(pivot(model, {
      at: point(-z, x, y - (box && name !== "bld" ? sy / 2 : 0)),
      scale: [sx, sy, sz],
      rotation: [rx * deg, turn, 0],
      renderTag: tag,
      shaderData: [data[0]!, data[1]!, data[2]!, data[3]!],
    }))
  }
  {
    const r = rng(c * 7 + 1009),
      s0 = c * 60,
      k = ((c % 3) + 3) % 3,
      a0 = k === 0 ? s0 + 9 : s0,
      a1 = k === 2 ? s0 + 60 - 9 : s0 + 60
    const W = [1, 1, 1, 1]
    for (const sd of [-1, 1]) {
      add("walk", sd * 11.5, 0.08, -(a0 + a1) / 2, 5, 0.16, a1 - a0)
      // lots
      const row = (x0: number, dep: number, hmin: number, hmax: number, wmin: number, wmax: number, front: boolean) => {
        let s = a0
        while (s < a1 - 0.5) {
          let w = r.range(wmin, wmax)
          if (a1 - s - w < wmin * 0.7) w = a1 - s
          const e = s + w,
            zc = -(s + e) / 2
          let h = hmin + (hmax - hmin) * Math.pow(r(), 1.7)
          const sty = h > 42 ? (r() > 0.35 ? 2 : 3) : r.pick([0, 0, 0, 1, 1, 3])
          const tint =
            sty === 0
              ? lin(r.pick(["#7c3f2c", "#8c5136", "#5e3328", "#a0694a", "#6c4a3b", "#9a8468"]))
              : sty === 1
                ? lin(r.pick(["#a89a82", "#8f8776", "#b9a88c", "#7e7a74"]))
                : sty === 2
                  ? lin("#3c4650")
                  : lin(r.pick(["#77736b", "#8e8a82", "#5d6166"]))
          const seed = r(),
            shop = front && r() > 0.12 ? 1 : 0,
            cx = sd * (x0 + dep / 2)
          const att = (H: number) => ({ aI: [seed, sty, 1, H], aT: tint })
          add("bld", cx, 0, zc, dep, h, w - 0.02, 0, att(shop)) // origin at base
          if (front) {
            const tr = tint.map((v) => v * 1.25 + 0.01),
              tc = { aCol: [...tr, 0] }
            add("trim", sd * (x0 + dep / 2 - 0.28), h - 0.2, zc, dep + 0.3, 0.5, w + 0.1, 0, tc)
            if (sty < 2) {
              add("trim", sd * (x0 - 0.12), h - 1.25, zc, 0.5, 0.22, w, 0, tc)
            }
            if (shop) add("trim", sd * (x0 - 0.1), 4.72, zc, 0.5, 0.28, w, 0, tc)
            if (sty === 1 && h > 20)
              add("trim", sd * (x0 - 0.06), 4.7 + Math.round(((h - 6) / 3.4) * 0.6) * 3.4, zc, 0.36, 0.3, w, 0, tc)
            if (h > 27 && r() > 0.35) add("bld", cx + sd * 2, h - 0.5, zc, dep - 5, r.range(5, 14), w * 0.68, 0, att(0))
            else if (r() > 0.5) add("tank", sd * (x0 + 4), h, zc + r.range(-3, 3), 1, 1, 1, 0, { aCol: W })
            // window AC units
            if (sty < 2)
              for (let i = r.int(1, 5); i--;) {
                const nc = Math.max(1, Math.floor(w / (sty ? 2.9 : 2.3) + 0.5)),
                  cw = w / nc,
                  nf = Math.max(1, Math.floor((h - 1.3 - (shop ? 4.7 : 0)) / 3.4 + 0.5)),
                  fh = (h - 1.3 - (shop ? 4.7 : 0)) / nf,
                  ci = r.int(0, nc - 1),
                  fi = r.int(0, Math.max(0, nf - 1))
                add(
                  "trim",
                  sd * (x0 - 0.18),
                  (shop ? 4.7 : 0) + fi * fh + fh * (sty ? 0.13 : 0.19) + 0.25,
                  -(s + (ci + 0.5) * cw),
                  0.55,
                  0.44,
                  0.72,
                  0,
                  { aCol: [0.3, 0.3, 0.29, 0] },
                )
              }
            // fire escape
            if (sty === 0 && h > 15 && r() > 0.45) {
              const fz = zc + r.range(-w * 0.2, w * 0.2),
                fc = { aCol: [0.012, 0.012, 0.014, 0] }
              for (let y = 7.9; y < h - 4; y += 3.4) {
                add("trim", sd * (x0 - 0.55), y, fz, 1.1, 0.07, 3.4, 0, fc)
                add("trim", sd * (x0 - 1.08), y + 1, fz, 0.05, 0.05, 3.4, 0, fc)
                add("trim", sd * (x0 - 1.08), y + 0.55, fz, 0.03, 0.03, 3.4, 0, fc)
                for (const o of [-1.68, 0, 1.68]) add("trim", sd * (x0 - 1.08), y + 0.5, fz + o, 0.04, 1, 0.04, 0, fc)
                add("trim", sd * (x0 - 0.6), y + 1.7, fz, 0.5, 0.06, 4.1, 0, fc, 0.97)
              }
            }
            if (shop) {
              const sg = r.int(0, S.fascia.length - 1),
                sw = Math.min(w * 0.72, 6.4)
              add("sign", sd * (x0 - 0.17), 4.08, zc, sw, sw / 7.6, 1, (-sd * Math.PI) / 2, {
                aUV: S.fascia[sg]!,
                aGl: [1.7, 0],
              })
              if (r() > 0.4) {
                const col = lin(r.pick(["#7a1a16", "#14432f", "#1c3557", "#8a5a12", "#3a1f3d"]))
                add("awn", sd * (x0 + 0.05), 0, zc + r.range(-1, 1), 1, 1, Math.min(w * 0.55, 5.5), sd > 0 ? 0 : Math.PI, {
                  aCol: [...col, 0],
                })
              }
            }
            if (r() > 0.48) {
              const vi = r.int(0, S.vert.length - 1),
                y = r.range(7.6, 9.5),
                fl = r() > 0.82 ? 1 + r() : 0
              add("sign", sd * (x0 - 0.95), y, zc, 1.25, 4.5, 1, 0, { aUV: S.vert[vi]!, aGl: [3.2, fl] })
              add("trim", sd * (x0 - 0.95), y, zc - 0.09, 1.32, 4.6, 0.14, 0, { aCol: [0.01, 0.01, 0.012, 0] })
              add("trim", sd * (x0 - 0.2), y + 1.6, zc - 0.08, 0.5, 0.06, 0.06, 0, { aCol: [0.01, 0.01, 0.012, 0] })
              add("trim", sd * (x0 - 0.2), y - 1.6, zc - 0.08, 0.5, 0.06, 0.06, 0, { aCol: [0.01, 0.01, 0.012, 0] })
            }
            if (h < 21 && r() > 0.6) {
              add("sign", sd * (x0 + 3.5), h + 2.9, zc, 7.6, 4, 1, -sd * 0.55, { aUV: r.pick(S.boards), aGl: [0.85, 0] })
              add("trim", sd * (x0 + 3.6), h + 0.6, zc - 0.3, 0.2, 1.4, 0.2, 0, { aCol: [0.02, 0.02, 0.02, 0] })
            }
          }
          s = e
        }
      }
      row(13.5, 19, 13, 46, 10, 18, true)
      row(38, 22, 26, 85, 20, 32, false)
      row(72, 34, 40, 170, 30, 60, false)
    }
    // street furniture
    for (const o of [15, 45])
      for (const sd of [-1, 1]) {
        const z = -(s0 + o)
        add("pole", sd * 9.0, 0.1, z, 1, 1, 1, sd > 0 ? 0 : Math.PI, { aCol: W })
      }
    for (const sd of [-1, 1])
      for (const o of [5, 25, 35, 55]) {
        const s = s0 + o + r.range(-1.5, 1.5)
        if (s < a0 + 3 || s > a1 - 3 || r() < 0.25) continue
        const k2 = r.range(0.85, 1.25),
          ry = r() * 6.28,
          col = lin(r.pick(["#b5591b", "#c98a1e", "#8a9a2c", "#a83d16", "#6f8a2e"]))
        add("trunk", sd * 10.1, 0.16, -s, k2, k2, k2, ry, { aCol: W })
        add("leaf", sd * 10.1, 0.16, -s, k2, k2, k2, ry, { aT: col })
      }
    for (const sd of [-1, 1]) {
      if (r() > 0.5) add("bench", sd * 12.4, 0.16, -(s0 + r.range(14, 46)), 1, 1, 1, sd > 0 ? 0 : Math.PI, { aCol: W })
      if (r() > 0.4) add("bin", sd * 9.6, 0.16, -(s0 + r.range(18, 42)), 1, 1, 1, 0, { aCol: W })
      if (r() > 0.5) add("hydrant", sd * 9.5, 0.16, -(s0 + r.range(12, 48)), 1, 1, 1, 0, { aCol: W })
    }
    for (let i = 0; i < 9; i++) {
      const sd = r() > 0.5 ? 1 : -1,
        c2 = lin(r.pick(["#1a1d24", "#5a2a20", "#2c3a2e", "#7a6a50", "#8a1f24", "#22304a", "#b08a3a", "#3a3a3c"])),
        h = r.range(0.93, 1.08)
      add("ped", sd * r.range(10.9, 12.7), 0.16, -(s0 + 30), h, h, h, r() > 0.5 ? 0 : Math.PI, {
        aCol: [...c2, r() > 0.5 ? 1 : 0],
        aW: [r.range(1.1, 1.7), r()],
      })
    }
    if (k === 0) {
      // junction
      add("signal", 9.4, 0.1, -(s0 + 13.9), 1, 1, 1, 0, { aCol: W })

      const ji = Math.round(c / 3)
      if (((ji % 3) + 3) % 3 === 2) add("bridge", 0, 0, -s0, 1, 1, 1, 0, { aCol: W })
    } else if (r() > 0.35) for (const o of [20, 27]) add("wires", 0, r.range(0, 0.8), -(s0 + o), 1, 1, 1, 0, { aCol: W })
    // parked cars (kept in a list: some of them will open a door on you)

    for (const sd of [-1, 1]) {
      let s = a0 + r.range(8, 12)
      while (s < a1 - 9) {
        if (r() > 0.26) {
          const t = r.pick<Parked["k"]>(["sedan", "sedan", "suv", "van", "sport", "suv", "sedan"]),
            x = sd * (7.72 + r.range(-0.06, 0.06))
          r()
          r()
          parked.push({ s, sd, x, k: t, r: r(), cue: 0, open: 0, hit: false })
        }
        s += r.range(5.9, 8)
      }
    }
  }
}
