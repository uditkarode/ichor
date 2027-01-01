import type { Rendering, RenderPass, RenderPlan } from "ichor"
import { Refusal } from "./refusal.js"

function refuse(reason: string): never { throw new Refusal("rendering: " + reason, { at: "game.ts" }) }

function identifier(name: string) {
  if (typeof name !== "string" || !/^[A-Za-z][A-Za-z0-9_]*$/.test(name)) refuse(String(name) + " must be an identifier beginning with a letter")
}

// Keep the file names and line numbers in diagnostics from the native compiler.
function source(files: Record<string, string>, name: string, stack: string[] = []): string {
  if (!Object.hasOwn(files, name)) refuse("missing shaders/" + name)
  if (stack.includes(name)) refuse("recursive include " + [...stack, name].join(" -> "))
  return '#line 1 "shaders/' + name + '"\n' + files[name]!.split("\n").map((line, i) => {
    if (!/^\s*#\s*include\b/.test(line)) return line
    const file = /^\s*#\s*include\s+"([A-Za-z0-9_]+\.h)"\s*(?:\/\/.*)?$/.exec(line)?.[1]
    if (!file) refuse(name + " line " + (i + 1) + ' must include a local header like #include "common.h"')
    return source(files, file, [...stack, name]) + '\n#line ' + (i + 2) + ' "shaders/' + name + '"'
  }).join("\n") + "\n"
}

export function cameraValues(p: import("ichor").CameraFrame): number[] {
  const v = [...p.eye, p.turn, p.down, p.roll ?? 0, p.fov]
  if (v.length !== 7 || !v.every(x => Number.isFinite(Math.fround(x))) || Math.abs(p.down) >= 90 || p.fov <= 0 || p.fov >= 180)
    refuse("capture needs a finite camera with down between -90 and 90 and fov between 0 and 180")
  return v
}

const shared = ["color", "depth", "world", "instance", "material"]
const traced = ["normal", "motion", "hdr", "albedo"]
const builtins = [...shared, ...traced]

function plan(def: RenderPlan, files: Record<string, string>, raster: boolean, assets: string[]) {
  const programs = new Map<string, { name: string; slang: string; metal: string }>()
  function shader(name: string) {
    identifier(name)
    if (!programs.has(name)) {
      function read(language: string) {
        const file = name + "." + language
        return Object.hasOwn(files, file) ? source(files, file) : Object.hasOwn(files, name + ".h") ? source(files, name + ".h") : ""
      }
      const slang = read("slang"), metal = read("metal")
      if (!slang && !metal) refuse("missing shaders/" + name + " (.h, .slang or .metal)")
      programs.set(name, { name, slang, metal })
    }
    return name
  }
  const passes = def.passes ?? []
  const names = new Map<string, RenderPass>()
  for (const pass of passes) {
    identifier(pass.name)
    if (names.has(pass.name) || builtins.includes(pass.name) || assets.includes(pass.name) || pass.name.startsWith("previous_")) refuse("duplicate or reserved pass name " + pass.name)
    if (pass.scale !== undefined && !(pass.scale > 0 && pass.scale <= 1)) refuse(pass.name + " needs scale in (0, 1]")
    if (pass.output === "display" && (pass.scale ?? 1) !== 1) refuse(pass.name + " must write the full display")
    if (pass.words !== undefined && (!pass.compute || !Number.isSafeInteger(pass.words) || pass.words < 1)) refuse(pass.name + " needs compute: true and a positive integer word count")
    names.set(pass.name, pass)
  }
  const outputs = passes.filter(p => p.output === "display")
  if (passes.length && outputs.length !== 1) refuse("mark exactly one pass with output: 'display'")
  const sorted: RenderPass[] = []
  const visiting = new Set<string>(), history = new Set<string>()
  function visit(p: RenderPass) {
    if (visiting.has(p.name)) refuse("cycle through " + p.name)
    if (sorted.includes(p)) return
    visiting.add(p.name)
    if (new Set(p.inputs).size !== p.inputs.length) refuse(p.name + " has a repeated input")
    for (const input of p.inputs) {
      if (raster && traced.includes(input)) refuse(p.name + " reads " + input + " which needs tracing. Supply a raster plan")
      if (builtins.includes(input) || assets.includes(input)) continue
      const previous = input.startsWith("previous_")
      const producer = names.get(previous ? input.slice(9) : input)
      if (!producer) refuse(p.name + " reads unknown input " + input)
      if (previous) history.add(producer.name)
      else visit(producer)
    }
    visiting.delete(p.name)
    sorted.push(p)
  }
  if (outputs.length) visit(outputs[0]!)
  for (const name of history) visit(names.get(name)!)
  for (const pass of passes) if (!sorted.includes(pass)) refuse(pass.name + " never contributes to the display")
  // Each slot stays live through its last reader. History always owns two slots.
  const slots: { scale: number; until: number; words: number }[] = []
  const steps = sorted.map((p, i) => {
    if (p.inputs.length > 128) refuse(p.name + " has more than 128 inputs")
    const words = p.words ?? 0
    const direct = !words && p.output === "display" && !history.has(p.name) && (raster || !p.inputs.includes("color")) && i === sorted.length - 1
    const step = { name: p.name, shader: shader(p.shader), inputs: p.inputs, compute: p.compute === true }
    if (direct) return { ...step, slot: 0, keep: false, display: true }
    const scale = p.scale ?? 1, keep = history.has(p.name)
    const slot = keep ? -1 : slots.findIndex(s => s.words === words && s.scale === scale && s.until < i)
    let until = i
    for (let j = i + 1; j < sorted.length; j++) if (sorted[j]!.inputs.includes(p.name)) until = j
    const display = p.output === "display"
    if (display || keep) until = sorted.length
    const index = slot < 0 ? slots.length : slot
    slots[index] = { scale, until, words }
    if (keep) slots.push({ scale, until, words })
    return { ...step, slot: index, keep, display: false }
  })
  if (steps.length && !steps.some(s => s.display)) {
    steps.push({ name: "display", inputs: [outputs[0]!.name], shader: "", slot: 0, keep: false, display: true, compute: false })
  }
  const vertex = raster && "vertex" in def && typeof def.vertex === "string" ? shader(def.vertex) : ""
  const surface = raster && "surface" in def && typeof def.surface === "string" ? shader(def.surface) : ""
  if (surface && (def.material || def.lighting)) refuse("raster.surface replaces material and lighting")
  const material = def.material ? shader(def.material) : ""
  const lighting = def.lighting ? shader(def.lighting) : ""
  const environment = def.environment ? shader(def.environment) : ""
  const sources = [...programs.values()]
  if (!sources.every(p => p.slang) && !sources.every(p => p.metal)) refuse("no backend has all the required shaders")
  // Record physical bindings once. A frame only selects a history side.
  const bound = steps.map(step => ({ ...step, inputs: step.inputs.map(name => {
    const previous = name.startsWith("previous_")
    const from = steps.find(s => s.name === (previous ? name.slice(9) : name) && s.shader)
    return { name, previous, produced: !!from, slot: from?.slot ?? 0, keep: from?.keep ?? false }
  }) }))
  return { programs: sources, vertex, surface, material, lighting, environment, steps: bound, slots: slots.map(({ scale, words }) => ({ scale, words })) }
}

export function renderingPlan(def: Rendering | undefined, text: string): string {
  if (!def) return ""
  const files = JSON.parse(text || "{}")
  if (typeof files.packed === "string") return files.packed
  const parameters = Object.keys(def.parameters ?? {})
  if (parameters.length > 64) refuse("at most 64 parameters")
  for (const key of parameters) {
    identifier(key)
    if (!Number.isFinite(Math.fround(def.parameters![key]!))) refuse(key + " needs a finite float")
  }
  const assets = Object.entries(def.textures ?? {}).map(([name, file]) => {
    identifier(name)
    if (builtins.includes(name) || name.startsWith("previous_")) refuse("reserved texture name " + name)
    const index: number = (files.pictures ?? []).indexOf(file)
    if (index < 0) refuse("missing assets/" + file)
    return { name, index }
  })
  const captures = Object.entries(def.captures ?? {}).map(([name, view]) => {
    identifier(name)
    const [width, height] = view.size, every = view.every ?? 1, mask = view.mask ?? 0xffffff, clip = view.clip ?? [0, 0, 0, 0]
    if (![width, height, every, mask].every(Number.isSafeInteger) || width < 1 || height < 1 || width > 4096 || height > 4096 ||
        every < 1 || every > 65535 || mask < 0 || mask > 0xffffff || clip.length !== 4 || !clip.every(x => Number.isFinite(Math.fround(x))))
      refuse("invalid capture size, interval, mask or clip plane for " + name)
    return { name, width, height, every, mask, clip, view: cameraValues(view) }
  })
  if (captures.length > 4) refuse("at most four capture cameras")
  const names = assets.map(a => a.name)
  return JSON.stringify({ parameters, assets, captures, raster: plan(def.raster ?? def, files, true, names), traced: plan(def.traced ?? def, files, false, names) })
}
