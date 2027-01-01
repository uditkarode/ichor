/** Tests of the controls of runtime/ui.ts and of what moves in runtime/moving.ts. pkg/script/controls_tests.blood runs them. */
import { buttons, geometry, lay, paint, press, UNTOUCHED, written, type Act, type Box, type Held, type Means, type View } from "../runtime/ui.js"
import type { Files } from "../runtime/defs.js"
import { settings, useSettings } from "../runtime/settings.js"
import { fonts } from "../runtime/metrics.js"
import { Moves } from "../runtime/moving.js"

const wrong: string[] = []
function equal(what: string, got: unknown, expected: unknown): void {
  const a = JSON.stringify(got), b = JSON.stringify(expected)
  if (a !== b) wrong.push(`${what}:\n  got      ${a}\n  expected ${b}`)
}
const means: Means = { fonts, pictures: [{ name: "icons.png", width: 128, height: 64 }] }
const one = (root: JSX.Element, name = "s"): View => ({ name, layer: 0, root })
const boxes = (b: Box): Box[] => [b, ...b.children.flatMap(boxes)]

/** A screen whose controls change `state`, and what someone does with it. */
interface State { loud: number; on: boolean; size: string; name: string; bag: string[]; pressed: number }
function desk(): { state: State; held: () => Held; does: (...acts: Act[]) => void } {
  const state: State = { loud: 0.5, on: false, size: "small", name: "", bag: ["key", "", ""], pressed: 0 }
  let held: Held = UNTOUCHED
  const view = (): JSX.Element => (
    <box style={{ position: "absolute", left: 100, top: 100, width: 400, gap: 10 }}>
      <slider name="loud" value={state.loud} step={0.25} set={v => { state.loud = v }} style={{ width: 400, height: 40, padding: 0 }} tip="How loud it is" />
      <switch name="on" on={state.on} set={v => { state.on = v }} />
      <choice name="size" value={state.size} of={["small", "middle", "large"]} set={v => { state.size = v }} />
      <input name="name" value={state.name} most={8} set={v => { state.name = v }} />
      <grid columns={3} style={{ gap: 10 }}>
        {state.bag.map((x, i) => (
          <slot key={i} id={String(i)} style={{ width: 60, height: 60 }} press={() => { state.pressed++ }} drop={from => { const k = Number(from), all = [...state.bag]; all[i] = state.bag[k]!; all[k] = x; state.bag = all }}>{x !== "" && <text>{x}</text>}</slot>
        ))}
      </grid>
    </box>
  )
  const does = (...acts: Act[]): void => {
    for (const a of acts) {
      const { held: h, run } = press(lay([one(view())], 1920, 1080, means, held), a)
      held = h
      run?.what()
    }
    held = lay([one(view())], 1920, 1080, means, held).held
  }
  return { state, held: () => held, does }
}
const at = (name: string): [number, number] => { const b = boxes(lay([one(all)], 1920, 1080, means).screens[0]!).find(b => b.name === name)!; return [b.x + b.width / 2, b.y + b.height / 2] }
const all = ((): JSX.Element => (
  <box style={{ position: "absolute", left: 100, top: 100, width: 400, gap: 10 }}>
    <slider name="loud" value={0.5} step={0.25} set={() => {}} style={{ width: 400, height: 40, padding: 0 }} /><switch name="on" on={false} set={() => {}} /><choice name="size" value="small" of={["small", "middle", "large"]} set={() => {}} /><input name="name" value="" most={8} set={() => {}} />
    <grid columns={3} style={{ gap: 10 }}>{["key", "", ""].map((x, i) => <slot key={i} id={String(i)} style={{ width: 60, height: 60 }} drop={() => {}}>{x !== "" && <text>{x}</text>}</slot>)}</grid>
  </box>
))()

{
  const d = desk(), y = at("loud")[1]
  d.does({ click: [100, y] })
  equal("a slider goes to where the mouse is pressed", d.state.loud, 0)
  d.does({ point: [410, y] })
  equal("and with it while it is down, in its steps", d.state.loud, 0.75)
  d.does({ let_go: [410, y] }, { point: [100, y] })
  equal("until it goes up", d.state.loud, 0.75)
  equal("a line shows for what the mouse is on", [d.held().hover !== undefined], [true])
  d.does({ go: "right" }, { go: "right" }, { go: "left" })
  equal("keys move it too, up to its end", d.state.loud, 0.75)
}
{
  const d = desk()
  d.does({ click: at("on") }, { click: at("size") })
  equal("a switch and a choice", [d.state.on, d.state.size], [true, "middle"])
  d.does({ go: "left" }, { go: "left" })
  equal("the arrows of a choice end at its first value", d.state.size, "small")
  d.does({ go: "right" }, { go: "right" }, { go: "right" })
  equal("and at its last one", d.state.size, "large")
  d.does({ go: "enter" })
  equal("the enter key goes round", d.state.size, "small")
}
{
  const d = desk()
  d.does({ click: at("name") }, { type: "Zoë Жα" }, { edit: "left" }, { edit: "back" }, { type: "!?" })
  equal("letters go in where the caret is", d.state.name, "Zoë !?α")
  d.does({ edit: "home" }, { edit: "delete" }, { edit: "end" }, { type: "1234567\n" })
  equal("and no more than fit", d.state.name, "oë !?α12")
}
{
  const d = desk()
  d.does({ point: at("0") }, { click: at("0") }, { point: at("1") })
  equal("something is lifted out of a slot", typeof d.held().lifted, "string")
  d.does({ point: at("2") }, { let_go: at("2") })
  equal("and put into another one", [d.state.bag, d.held().lifted ?? null, d.state.pressed], [["", "", "key"], null, 0])
  d.does({ click: at("2") }, { let_go: at("2") })
  equal("a press that moves nothing is one on the slot", [d.state.bag, d.state.pressed], [["", "", "key"], 1])
  d.does({ go: "enter" }, { go: "left" }, { go: "enter" })
  equal("keys lift and put as well", d.state.bag, ["", "key", ""])
  d.does({ click: at("1") }, { point: at("0") }, { let_go: [1800, 1000] })
  equal("what is let go beside the slots stays", [d.state.bag, d.held().lifted ?? null], [["", "key", ""], null])
}

equal("a part of a picture, and a color for it", paint(lay([one(<image src="icons.png" cut={[64, 0, 32, 32]} tint="#ff000080" style={{ width: 32, height: 32 }} />)], 1920, 1080, means)).includes(9), true)

{
  const row = (name: string): JSX.Element => <box style={{ flexDirection: "row", justifyContent: "space-between", height: 40 }}><text>{name}</text><slider name={name} value={0} set={() => {}} /></box>
  const page = [one(<box style={{ width: 800, height: 600, alignItems: "stretch" }}>
    <box style={{ flexDirection: "row", gap: 20 }}>{["Sound", "Picture"].map(x => <button key={x} name={x} press={() => {}}><text>{x}</text></button>)}</box>
    {row("Volume")}{row("Music")}
    <box style={{ flexDirection: "row", margin: [300, 0, 0, 0] }}><button name="Back" press={() => {}}><text>Back</text></button></box>
  </box>)]
  let held: Held = UNTOUCHED
  const names = (["down", "down", "down", "down", "up", "up", "up"] as const).map(go => {
    held = press(lay(page, 1920, 1080, means, held), { go }).held
    return buttons(lay(page, 1920, 1080, means, held)).find(b => b.path === held.focus)?.name
  })
  equal("down goes to a control at the far end of its row", names, ["Sound", "Volume", "Music", "Back", "Music", "Volume", "Sound"])
}

// --- Skins, custom controls and per-player choices. All inputs and assets here are in memory.

{
  let value = 0
  const custom: Means = { ...means, uiScale: () => 2, theme: {
    style: ({ tag }) => tag === "slider" ? { width: 80, height: 120, padding: 10 } : undefined,
    slider: ({ fraction, grabbed }) => <text>{`${fraction} ${grabbed ? "held" : "free"}`}</text>,
    sliderAt: ({ v }) => 1 - v,
  } }
  const view = (held = UNTOUCHED) => lay([one(<slider from={0} to={8} step={1} value={value} set={v => { value = v }} />)], 960, 540, custom, held)
  const first = view()
  equal("game-defined scale and contents", [first.scale, written(first), buttons(first)[0]!.pad], [2, "0 free", [10, 10, 10, 10]])
  const down = press(first, { click: [80, 70] })
  down.run?.what()
  equal("vertical mapping uses content coordinates", [value, written(view(down.held))], [6, "0.75 held"])
  press(view(down.held), { point: [200, 400] }).run?.what()
  equal("drag outside stays clamped", value, 0)
  const up = press(view(down.held), { let_go: [200, 400] })
  press(view(up.held), { go: "right" }).run?.what()
  equal("skinned control retains key adjustment", value, 1)
}
{
  const custom: Means = { ...means, theme: {
    switch: ({ on }) => <text>{on ? "on" : "off"}</text>,
    tab: ({ selected, label }) => <text>{selected ? label.toUpperCase() : label}</text>,
    input: ({ before, after }) => <text>{before + "|" + after}</text>,
    bar: ({ value }) => <text>{value * 100}</text>,
  } }
  const page = [one(<box>
    <switch on={true} set={() => {}} />
    <switch on={true} skin={() => <text>local</text>} set={() => {}} />
    <switch on={true} skin={false} set={() => {}} />
    <tabs value="a" of={["a", "bee"]} set={() => {}} />
    <input value="AB" set={() => {}} />
    <bar value={0.5} />
  </box>)]
  const input = buttons(lay(page, 1920, 1080, custom)).find(b => b.tag === "input")!
  equal("local skins, stock fallback, tab states, caret and bar", written(lay(page, 1920, 1080, custom, { ...UNTOUCHED, focus: input.path, caret: 1 })), "on local A Bee A|B 50")
}
{
  const events: string[] = []
  const page = [one(<box>
    <control style={{ width: 100, height: 100, x: 50 }} hitTest={({ u }) => u < 0.5}
      onPointer={({ phase, captured, inside }) => { events.push(`${phase} ${captured} ${inside}`) }}
      onWheel={({ delta }) => { events.push(String(delta)) }}
      directions={["up"]} onAction={key => { events.push(key) }} />
    <button disabled press={() => {}}>Disabled</button>
    <box pointerEvents="none" style={{ position: "absolute", width: 300, height: 100, top: 0, left: 0, backgroundColor: "#fff" }} />
  </box>)]
  let held = UNTOUCHED
  const view = () => lay(page, 1920, 1080, means, held)
  const send = (act: Act): void => { const next = press(view(), act); held = next.held; next.run?.what() }
  equal("disabled controls are skipped", buttons(view()).length, 1)
  send({ click: [125, 10] })
  send({ click: [75, 10] })
  send({ point: [200, 110] })
  send({ let_go: [200, 110] })
  send({ wheel: 4, at: [75, 10] })
  send({ go: "up" })
  send({ go: "enter" })
  equal("custom hit testing, pointer capture and actions", events, ["down true true", "move true false", "up true false", "4", "up", "enter"])
}
{
  const files: Pick<Files, "game" | "texts"> = { game: { title: "", first: "", preferences: { count: 3, hints: true } }, texts: new Map() }
  useSettings(files as Files, { preferences: { count: 7, hints: "old", removed: true } }, false)
  const s = settings(), p = s.preferences
  equal("only known preferences of the right type load", p, { count: 7, hints: true })
  s.follow(true)
  p["count"] = 8
  s.save()
  p["hints"] = false
  equal("edits after saving are pending", s.unsaved, true)
  s.follow(false)
  equal("an uncommitted edit rolls back on close", p, { count: 8, hints: true })
  s.reset()
  equal("reset restores game defaults", p, { count: 3, hints: true })
}

// --- What moves

function shown(moves: Moves, root: JSX.Element | null): Box[] { return boxes(lay([one(root ?? <></>)], 1920, 1080, { ...means, moves }).screens[0]!).slice(1) }
const Card = ({ left, there = true }: { left: number; there?: boolean }): JSX.Element => <box>{there && <box key="card" style={{ width: 10, height: 10, position: "absolute", top: 0, left, transition: 1, enter: { opacity: 0 }, leave: { left: left + 100 } }} />}</box>
function told(steps: readonly [seconds: number, view: JSX.Element][]): (readonly [left: number, opacity: number] | null)[] {
  const moves = new Moves()
  return steps.map(([seconds, view]) => { moves.pass(seconds); const b = shown(moves, view)[1]; return b ? [Math.round(b.x), Math.round((b.style.opacity ?? 1) * 100) / 100] as const : null })
}
const steps: [number, JSX.Element][] = [[0, <Card left={0} />], [0.5, <Card left={0} />], [0.5, <Card left={0} />], [0, <Card left={80} />], [0.5, <Card left={80} />], [0.5, <Card left={80} />], [0, <Card left={80} there={false} />], [0.5, <Card left={80} there={false} />], [0.6, <Card left={80} there={false} />]]
equal("what appears, moves and goes", told(steps), [[0, 0], [0, 0.88], [0, 1], [0, 1], [70, 1], [80, 1], [80, 1], [168, 1], null])
equal("and the same each time", told(steps), told(steps))

// --- Native tracks, variants and transformed hit testing

{
  const moves = new Moves()
  const view = <box style={{ left: 15, width: 200, height: 80 }} animate={{ x: 100 }} transition={{ duration: 1, ease: "linear" }}>
    <button press={() => {}} style={{ width: 40, height: 40 }} />
  </box>
  const laid = lay([one(view)], 1920, 1080, { ...means, moves })
  moves.pass(0.5)
  equal("only the transform changes", moves.paintOnly, true)
  geometry(laid.screens, moves)
  equal("a relative box moves its buttons without layout", [20, 80].map(x => !!press(laid, { click: [x, 20] }).run), [false, true])
}
{
  const moves = new Moves()
  const card = (focus: boolean, hover = false): JSX.Style => lay([one(
    <button press={() => {}} whileFocus={{ x: 80, backgroundColor: "#ffffff" }} whileHover={{ y: 24 }}
      transition={{ duration: 1, ease: "linear" }} style={{ width: 100, height: 50, backgroundColor: "#000000" }} />
  )], 1920, 1080, { ...means, moves }, { focus: focus ? "s/0" : null, scroll: {}, ...(hover ? { hover: "s/0" } : {}) }).screens[0]!.children[0]!.style
  card(false)
  card(true)
  moves.pass(0.5)
  const half = card(true, true)
  equal("focus animates transform and color", [half.x, half.backgroundColor], [40, "#808080ff"])
  moves.pass(0.25)
  const changed = card(false, true)
  equal("hover leaves focus in flight", [changed.x, changed.y], [60, 6])
  moves.pass(0.5)
  equal("interruption starts at current pose", card(false, true).x, 30)
}
{
  const moves = new Moves()
  const view = <box animate={{ x: [0, 10, 40] }} transition={{ times: [0, 0.25, 1], ease: "linear", delay: 0.5, duration: 1, repeat: 1, repeatDelay: 0.25, repeatType: "reverse" }} />
  const values = [0, 0.25, 0.5, 0.75, 0.125, 0.625, 0.5].map(dt => { moves.pass(dt); return shown(moves, view)[0]!.style.x })
  equal("keyframe times, delay and reversed repeat", values, [0, 0, 10, 40, 40, 20, 0])
  moves.pass(1)
  equal("a finite animation stops scheduling pictures", moves.busy, false)
}
{
  const moves = new Moves()
  const view = <box initial="hidden" animate="here" transition={{ delayChildren: { step: 0.25, from: "last", startDelay: 0 } }}>
    {["first", "second", "third"].map(k => <box key={k} variants={{ hidden: { y: 100 }, here: { y: 0 } }} transition={{ duration: 1, ease: "linear" }} />)}
  </box>
  shown(moves, view)
  moves.pass(0.5)
  equal("parent labels and reverse stagger", shown(moves, view).slice(1).map(b => b.style.y), [100, 75, 50])
}
{
  const moves = new Moves()
  const view = <box initial={{ x: 8, clipPath: [[0, 0], [0, 0], [0, 1]] }}
    animate={{ x: [null, 120], clipPath: [[0, 0], [1, 0], [0, 1]] }} exit={{ x: 0 }}
    transition={{ duration: 1, ease: "linear", x: { duration: 0.5 } }} />
  shown(moves, view)
  moves.pass(0.25)
  const pose = shown(moves, view)[0]!.style
  equal("property durations, wildcard and polygon interpolation", [pose.x, pose.clipPath?.[1]?.[0]], [64, 0.25])
  shown(moves, null)
  moves.pass(0.25)
  equal("exit starts where the animation was interrupted", shown(moves, null)[0]?.style.x, 32)
  moves.pass(1)
  equal("a finished exit is removed", shown(moves, null).length, 0)
}
{
  const moves = new Moves()
  const view = <box animate={{ rotate: [0, 360] }} transition={{ duration: 2, ease: [0, 0, 1, 1], repeat: Infinity }} />
  shown(moves, view)
  moves.pass(20.5)
  equal("a looping cubic curve can skip frames", Math.round(shown(moves, view)[0]!.style.rotate!), 90)
  const second = new Moves()
  shown(second, <box animate={{ y: [10, 20] }} transition={{ duration: 2 }} />)
  second.pass(0.1)
  moves.pass(0.5)
  equal("players sharing a script can alternate batches", Math.round(shown(moves, view)[0]!.style.rotate!), 180)
}
{
  const view = <box style={{ width: 200, height: 100, x: 300, y: 50, rotate: 90, originX: 0, originY: 0, clipPath: [[0, 0], [1, 0], [0, 1]] }}>
    <button press={() => {}} style={{ width: 200, height: 100, scale: 0.8 }} />
  </box>
  const laid = lay([one(view)], 960, 540, means)
  const picks = (x: number, y: number): boolean => !!press(laid, { click: [x, y] }).run
  equal("picking respects nesting, scale, pivot, triangle and resolution", [picks(130, 45), picks(125, 108), picks(20, 20), picks(148, 45)], [true, false, false, false])
}

if (wrong.length) throw new Error(`${wrong.length} are wrong\n${wrong.join("\n")}`)
