/** Tests of the controls of runtime/ui.ts and of what moves in runtime/moving.ts. pkg/script/controls_tests.blood runs them. */
import { buttons, lay, paint, press, UNTOUCHED, type Act, type Box, type Held, type Means, type View } from "../runtime/ui.js"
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

if (wrong.length) throw new Error(`${wrong.length} are wrong\n${wrong.join("\n")}`)
