/** Tests of runtime/ui.ts. pkg/script/ui_tests.blood runs them. */
import { again, buttons, find, inspect, lay, marks, paint, press, problems, same, UNTOUCHED, written, type Act, type Box, type Held, type Means, type Past, type Sights, type View } from "../runtime/ui.js"
import { Refusal } from "../runtime/refusal.js"
import { fonts } from "../runtime/metrics.js"
import { layouts } from "./layouts.js"

const means: Means = { fonts, pictures: [{ name: "map.png", width: 200, height: 100 }] }
const wrong: string[] = []
const one = (root: JSX.Element, name = "s", layer = 0): View => ({ name, layer, root })
const boxes = (b: Box): Box[] => b.children.flatMap(c => [c, ...boxes(c)])

function equal(what: string, got: unknown, expected: unknown): void {
  const a = JSON.stringify(got), b = JSON.stringify(expected)
  if (a !== b) wrong.push(`${what}:\n  got      ${a}\n  expected ${b}`)
}
function refused(what: string, by: () => unknown, ...words: string[]): void {
  try { by() } catch (e) {
    if (!(e instanceof Refusal)) { wrong.push(`${what}: ${String(e)}`); return }
    const all = `${e.why} ${(e.more.valid ?? []).join(" ")}`
    for (const w of words) if (!all.includes(w)) wrong.push(`${what}: "${w}" is not in "${all}"`)
    return
  }
  wrong.push(`${what}: it was not refused`)
}

for (const l of layouts) {
  const got = boxes(lay([one(l.view)], 1920, 1080, means).screens[0]!).map(b => [b.x, b.y, b.width, b.height] as const)
  if (got.length !== l.boxes.length || got.some((b, i) => b.some((v, k) => Math.abs(v - l.boxes[i]![k]!) > 0.1))) {
    wrong.push(`${l.name}:\n  got      ${got.map(b => b.map(v => v.toFixed(2)).join(" ")).join(", ")}\n  expected ${l.boxes.map(b => b.join(" ")).join(", ")}`)
  }
}

// --- Elements

const Line = ({ label, children }: { label: string; children?: JSX.Child }): JSX.Element => <box name={label}><text>{label}</text>{children}</box>
{
  const screen = lay([one(<box><><Line label="a" /><Line label="b"><text>c</text></Line></>{["x", "y"].map(k => <box key={k} />)}Score: {12}<box />{null}</box>)], 1920, 1080, means).screens[0]!
  equal("components, fragments, keys and words", boxes(screen).filter(b => b.parent !== screen).map(b => [b.path, b.tag, b.name ?? (b.letters ? String.fromCodePoint(...b.letters.codes) : "")]), [
    ["s/0/0.0", "box", "a"], ["s/0/0.0/0", "text", "a"], ["s/0/0.1", "box", "b"], ["s/0/0.1/0", "text", "b"], ["s/0/0.1/1", "text", "c"],
    ["s/0/x", "box", ""], ["s/0/y", "box", ""], ["s/0/2", "text", "Score: 12"], ["s/0/4", "box", ""],
  ])
}
// What the types refuse already is refused at run time too, for values that come from elsewhere.
const any = (v: unknown): never => v as never
refused("a style that is none", () => <box style={any({ colour: "#fff" })} />, "colour", "color")
refused("a value that is none", () => <box style={{ alignItems: any("left") }} />, "alignItems", "flex-start")
refused("a number that is none", () => <box style={{ width: NaN }} />, "width", "null")
refused("a color that is none", () => <text style={{ color: "#12" }}>x</text>, "color", "#ffcc00")
refused("less than no padding", () => <box style={{ padding: [-1, 0] }} />, "padding", "below 0")
refused("a button without press", () => <button press={any(undefined)} />, "press")
refused("something a box does not take", () => <box {...any({ onClick: 1 }) as object} />, "onClick", "children")
refused("a picture that is not there", () => lay([one(<image src="mop.png" />)], 1920, 1080, means), "mop.png", "map.png")
refused("a box in a text", () => lay([one(<text>a<box /></text>)], 1920, 1080, means), "<box>", "<text>")
refused("a button in a button", () => lay([one(<button press={() => {}}><box><button press={() => {}} /></box></button>)], 1920, 1080, means), "<button>")

const same_view = (n: number): View[] => [one(<box style={{ gap: 4 }}><text>{n}</text><button press={() => { throw n }}>Go</button></box>)]
equal("the same view", [same(same_view(1), same_view(1)), same(same_view(1), same_view(2)), same(same_view(1), [])], [true, false, false])
{
  const past: Past = [], press = (): void => {}
  type Look = { readonly wide?: number; readonly say?: string; readonly does?: () => void; readonly more?: JSX.Style }
  const view = ({ wide = 4, say = "a", does = press, more = {} }: Look = {}): JSX.Element[] => again(past, () => [<box style={{ width: wide, padding: [1, 2], ...more }}><text>b</text></box>, <text>{say}</text>, <button press={does}><text>c</text></button>])
  let last = view()
  const kept = (look?: Look): boolean[] => { const now = view(look), same = now.map((e, i) => e === last[i]); last = now; return same }
  equal("elements that are made again", [kept(), kept({ wide: 5 }), kept({ wide: 5, say: "x" }), kept({ wide: 5, say: "x", does: () => {} }), kept(), kept({ more: { opacity: 0.5 } }), kept(), kept({ more: { padding: [1, 3] } })],
    [[true, true, true], [false, true, true], [true, false, true], [true, true, false], [false, false, false], [false, true, true], [false, true, true], [false, true, true]])
  refused("a style that is wrong the second time", () => view({ wide: NaN }), "width")
}

// --- Painting, whose numbers are explained in ui.ts

const at = (view: JSX.Element, width = 1920, height = 1080, held: Held = UNTOUCHED): number[] => paint(lay([one(view)], width, height, means, held))
equal("a box", at(<box style={{ position: "absolute", left: 10, top: 20, width: 100, height: 50, borderRadius: 8, borderWidth: 2, borderColor: "#fff", backgroundColor: "#10203080" }} />),
  [1920, 1080, 1, 10, 20, 100, 50, 8, 2, 0x10203080, 0xffffffff])
equal("a box on a smaller picture", at(<box style={{ position: "absolute", left: 10, top: 20, width: 100, height: 50, backgroundColor: "#ff0000" }} />, 960, 540), [960, 540, 1, 5, 10, 50, 25, 0, 0, 0xff0000ff, 0xffffffff])
equal("a bar", at(<bar value={0.25} style={{ position: "absolute", width: 200, height: 10, color: "#00ff00", backgroundColor: "#000000" }} />),
  [1920, 1080, 1, 0, 0, 200, 10, 0, 0, 255, 0x00ff00ff, 1, 0, 0, 50, 10, 0, 0, 0x00ff00ff, 0])
equal("letters", at(<text style={{ fontFamily: "mono", fontSize: 100, color: "#ff000080" }}>I I</text>), [1920, 1080, 2, 4, 100, 0xff000080, 102, 2, 73, 0, 73, 120])
equal("one thing that shines through", at(<text style={{ fontFamily: "mono", fontSize: 100, opacity: 0.5 }}>I</text>).slice(2, 6), [2, 4, 100, 0xffffff80])
equal("a group", at(<box style={{ position: "absolute", opacity: 0.5, width: 40, height: 40, backgroundColor: "#000" }}><box style={{ height: 10, width: 80, backgroundColor: "#fff" }} /></box>),
  [1920, 1080, 5, 0, 0, 80, 40, 0.5, 1, 0, 0, 40, 40, 0, 0, 255, 0xffffffff, 1, 0, 0, 80, 10, 0, 0, 0xffffffff, 0xffffffff, 6])
equal("nothing", at(<box><box /><text> </text></box>), [1920, 1080])
{
  const rows = <list style={{ position: "absolute", width: 100, height: 100, borderRadius: 6 }}>{[0, 1, 2, 3].map(i => <box style={{ height: 50, backgroundColor: i % 2 ? "#ffffff" : "#000000" }} />)}</list>
  equal("a list leaves out what is outside, and shows how far it is", at(rows, 1920, 1080, { focus: null, scroll: { "s/0": 60 } }),
    [1920, 1080, 4, 0, 0, 100, 100, 6, 1, 0, -10, 100, 50, 0, 0, 0xffffffff, 0xffffffff, 1, 0, 40, 100, 50, 0, 0, 255, 0xffffffff, 1, 0, 90, 100, 50, 0, 0, 0xffffffff, 0xffffffff,
      1, 92, 32, 4, 46, 2, 0, 0xffffff80, 0, 4, 0, 0, 1920, 1080, 0])
}

// --- Marks

const over = (more: object = {}, inside: JSX.Child = <box style={{ width: 40, height: 20, backgroundColor: "#ff0000" }} />): JSX.Element => <mark over={[1, 2, 3]} {...more}>{inside}</mark>
equal("a mark is behind the rest of its screen, beside its point", at(<box style={{ position: "absolute", width: 10, height: 10, backgroundColor: "#ffffff" }}>{over({ up: 0.5, out_of_view: "edge" })}</box>),
  [1920, 1080, 8, 9, 0, 0, 0, 0, 0.5, 1, 0, 40, 20, 24, 1, -20, -20, 40, 20, 0, 0, 0xff0000ff, 0xffffffff, 1, 0, 0, 10, 10, 0, 0, 0xffffffff, 0xffffffff])
equal("an arrow on a picture of half the size", at(over({}, <arrow style={{ color: "#00ff00" }} />), 960, 540).slice(14), [7, 0, -6, 12, Math.PI, 0x00ff00ff])
equal("a mark that shows nothing", at(over({}, null)), [1920, 1080])
equal("marks over others", [same([one(over())], [one(over())]), same([one(over({ over: "a" }))], [one(over({ over: "b" }))]), same([one(over({ over: { name: "a" } }))], [one(over({ over: "a" }))])], [true, false, true])
refused("a mark over nothing", () => <mark {...any({}) as { over: "player" }} />, "over", "none")
refused("a mark with a place of its own", () => over({ style: { left: 4 } }), "left")
refused("a word that is none", () => over({ out_of_view: "side" }), "out_of_view", "edge")
refused("a button in a mark", () => lay([one(over({}, <button press={() => {}} />))], 1920, 1080, means), "<button>", "<mark>")
refused("a mark in a list", () => lay([one(<list>{over()}</list>)], 1920, 1080, means), "<mark>", "<list>")
refused("an arrow by itself", () => lay([one(<arrow />)], 1920, 1080, means), "<mark>")
{
  const screen = lay([one(<box><text>Score</text>{over({ over: "ann" }, <text>Ann</text>)}{over({ over: "ben" }, <text>Ben</text>)}</box>)], 1920, 1080, means), [ann, ben] = marks(screen)
  const sights: Sights = new Map([[ann!, { seen: "at the edge", x: 100, y: 200, turn: Math.PI / 2 }], [ben!, { seen: "behind a wall", x: 0, y: 0, turn: 0 }]])
  equal("only marks that show are read", [written(screen, sights), written(screen)], ["Score Ann", "Score Ann Ben"])
  equal("marks in words", inspect(screen, sights).split("\n").slice(3), [
    "    mark over ann 82,176 37x24, at the edge, its arrow points 90 degrees clockwise from up", `      text "Ann" 82,176 37x24, 20 px #ffffff`, "    mark over ben, behind a wall",
  ])
}

// --- Pressing

const Menu = ({ rows = 8 }: { rows?: number }): JSX.Element => <box style={{ position: "absolute", left: 100, top: 100, gap: 10 }}>
  <list name="saves" style={{ height: 200, width: 400 }}>{Array.from({ length: rows }, (_, i) => <button key={i} press={() => {}} style={{ height: 50 }}>Save {i}</button>)}</list>
  <box style={{ flexDirection: "row", gap: 10 }}>{["Load", "Back"].map(x => <button key={x} press={() => {}} style={{ width: 100, height: 40 }}>{x}</button>)}</box></box>
const hud = one(<button press={() => {}} style={{ position: "absolute", left: 120, top: 120, width: 1000, height: 100 }}>Behind</button>, "hud")
const menu = [hud, one(<Menu />, "menu", 5)]

/** Does one act after the other. Returns the path of the button with the focus after each, and what was pressed. */
function play(views: View[], ...acts: Act[]): string[] {
  let held = UNTOUCHED
  return acts.map(a => {
    const r = press(lay(views, 1920, 1080, means, held), a)
    held = r.held
    return r.pressed ? `press ${r.pressed.path}` : `${held.focus ?? "-"}${Object.values(held.scroll).map(v => ` ${v}`).join("")}`
  })
}
equal("the front screen has the focus", buttons(lay(menu, 1920, 1080, means)).length, 10)
equal("keys go round", play(menu, { go: "down" }, { go: "down" }, { go: "enter" }, { go: "up" }, { go: "up" }, { go: "left" }, { go: "left" }, { go: "right" }, { go: "enter" }),
  ["menu/0/0/0", "menu/0/0/1", "press menu/0/0/1", "menu/0/0/0", "menu/0/1/Back", "menu/0/1/Load", "menu/0/1/Load", "menu/0/1/Back", "press menu/0/1/Back"])
equal("a list follows the focus", play(menu, ...Array.from({ length: 9 }, () => ({ go: "down" }) as const)).slice(3), ["menu/0/0/3 9", "menu/0/0/4 59", "menu/0/0/5 109", "menu/0/0/6 159", "menu/0/0/7 200", "menu/0/1/Load 200"])
equal("next goes in order", play([one(<Menu rows={2} />)], { go: "next" }, { go: "next" }, { go: "next" }, { go: "next" }, { go: "next" }, { go: "before" }), ["s/0/0/0", "s/0/0/1", "s/0/1/Load", "s/0/1/Back", "s/0/0/0", "s/0/1/Back"])
equal("the mouse", play(menu, { point: [150, 160] }, { click: [150, 160] }, { click: [900, 150] }, { point: [5, 5] }, { wheel: 70, at: [150, 160] }, { click: [150, 160] }, { wheel: 9999 }),
  ["menu/0/0/1", "press menu/0/0/1", "press hud/0", "hud/0", "hud/0 70", "press menu/0/0/2", "menu/0/0/2 200"])
{
  const cover = one(<box style={{ position: "absolute", left: 0, top: 0, width: 400, height: 1080, backgroundColor: "#000000" }} />, "cover", 9)
  equal("what is hidden is not pressed", play([...menu, cover], { click: [150, 160] }, { click: [900, 150] }), ["-", "press hud/0"])
  equal("half the size", press(lay(menu, 960, 540, means), { click: [75, 80] }).pressed?.path, "menu/0/0/1")
}
equal("a button by its text", [find(lay(menu, 1920, 1080, means), "save 3").path, find(lay(menu, 1920, 1080, means), "Load").path], ["menu/0/0/3", "menu/0/1/Load"])
refused("a text that no button has", () => find(lay(menu, 1920, 1080, means), "Lod"), "Lod", "Load", "Back")
equal("what is gone is not held", lay([hud], 1920, 1080, means, { focus: "menu/0/0/1", scroll: { "menu/0/0": 50 } }).held, UNTOUCHED)

// --- What agents read

equal("inspect", inspect(lay([one(<box name="panel" style={{ position: "absolute", left: 40, top: 30, width: 300, padding: 20, gap: 10, backgroundColor: "#000000" }}><text style={{ fontWeight: "bold", fontSize: 24 }}>Oil lamp</text>
  <bar value={0.4} /><list style={{ height: 60 }}><button press={() => {}} style={{ height: 40 }}>Light it</button><button press={() => {}} style={{ height: 40 }}>Drop it</button></list></box>, "lamp")], 1920, 1080, means, { focus: "lamp/0/2/0", scroll: {} })).split("\n"), [
  "screen lamp 1920x1080",
  "  box panel 40,30 300x157",
  `    text "Oil lamp" 60,50 260x29, 24 px bold #ffffff`,
  "    bar 60,89 260x8, 40%",
  "    list 60,107 260x60, shows 0 to 60 of 80",
  "      button 60,107 260x40, focus 1, has it",
  `        text "Light it" 159,115 62x24, 20 px #ffffff`,
  "      button 60,147 260x40, focus 2, cut off to 60,147 260x20",
  `        text "Drop it" 159,155 61x24, 20 px #ffffff, cut off to 159,155 61x12`,
])

const facts = (...views: View[]): string[] => problems(views, means).map(p => `${p.what}: ${p.element}, ${p.why}. ${p.change}. ${p.at.length}`)
const panel: JSX.Style = { position: "absolute", left: 100, top: 100, backgroundColor: "#202020" }
equal("nothing is wrong", facts(one(<Menu />)), [])
equal("small and weak text", facts(one(<box style={panel}><text style={{ fontSize: 11 }}>tiny</text><text style={{ color: "#606060" }}>gray</text><text style={{ color: "#777777", fontSize: 30 }}>large gray</text></box>)), [
  `small text: <text> "tiny" (s/0/0), its letters are 11 px, and less than 14 px are hard to read. set its fontSize to 14 or more. 3`,
  `weak contrast: <text> "gray" (s/0/1), its color #606060 has a contrast of 2.6 to #202020 behind it, and needs 4.5. make it lighter, up to #ffffff, or change what is behind it. 3`,
])
equal("text over a bar", facts(one(<box style={panel}><bar value={0.5} style={{ width: 200, height: 40, color: "#eeeeee" }} /><text style={{ position: "absolute", left: 60, top: 8 }}>75 of 150</text></box>)),
  [`weak contrast: <text> "75 of 150" (s/0/1), its color #ffffff has a contrast of 1.2 to #eeeeee behind it, and needs 4.5. make it darker, up to #000000, or change what is behind it. 3`])
equal("text over the world", facts(one(<text style={{ color: "#808080" }}>who knows</text>), one(<box style={{ ...panel, backgroundColor: "#00000080" }}><text>fine</text></box>, "t")), [])
equal("text without a place", facts(one(<box style={panel}><text style={{ width: 60 }}>Incomprehensible</text><button press={() => {}} style={{ height: 20, width: 150 }}>Two lines of text here</button><box style={{ height: 10 }}><text>low</text></box></box>)), [
  `text cut off: <text> "Incomprehensible" (s/0/0), it is 164 px wide, and has a place of 60 px. give it 104 px more, or a fontSize of 7. 3`,
  `text cut off: <text> "Two lines of text here" (s/0/1/0), it goes 14 px over the top edge of <button> "Two lines of text here" (s/0/1). make that 28 px higher, or the text shorter or smaller. 3`,
  `text cut off: <text> "low" (s/0/2/0), it goes 14 px over the bottom edge of <box> (s/0). make that 14 px higher, or the text shorter or smaller. 3`,
])
equal("outside, and only on narrow screens", problems([one(<box style={{ position: "absolute", left: 1900, top: 0, width: 100, height: 50, backgroundColor: "#ffffff" }} />)], means).map(p => [p.what, p.why, p.at]),
  [["outside the screen", "it goes 80 px over the right edge of the screen", ["1920x1080", "1280x720"]]])
equal("buttons on each other, and one behind", facts(one(<box style={{ position: "absolute", left: 0, top: 0 }}><button press={() => {}} style={{ width: 100, height: 40 }}>A</button><button press={() => {}} style={{ width: 100, height: 40, margin: [-10, 0, 0, 0] }}>B</button></box>, "front", 1), hud), [
  `out of reach: <button> "Behind" (hud/0), the focus can't get to it, since the screen "front" is in front and has buttons too. show one of the two screens at a time. 3`,
  `buttons overlap: <button> "A" (front/0/0), 100x10 px of it are also in <button> "B" (front/0/1). move them apart, or put them into a box with a gap. 3`,
])
equal("a button nobody can get to", facts(one(<button press={() => {}} style={{ position: "absolute", width: 0, height: 0 }} />)), [`out of reach: <button> (s/0), the focus can't get to it, since it is 0 by 0 px. give it a size and a place on the screen. 3`])
equal("small text in a mark, which nothing else is behind or before", facts(one(<><box style={{ width: 200, height: 40, backgroundColor: "#ffffff" }} />{over({}, <text style={{ fontSize: 11 }}>tiny</text>)}</>)), [
  `small text: <text> "tiny" (s/0.1/0), its letters are 11 px, and less than 14 px are hard to read. set its fontSize to 14 or more. 3`])
equal("letters that no font has", facts(one(<text>漢字 A</text>)), [`missing letters: <text> "漢字 A" (s/0), no font has "漢", "字". run \`uv run tools/fonts.py GAME\` in the folder of the engine, which makes a font with the letters of texts/ja.ts, zh.ts, zh_tw.ts and ko.ts. 3`])

if (wrong.length) throw new Error(`${wrong.length} are wrong\n${wrong.join("\n")}`)
;(globalThis as unknown as { shown: () => string }).shown = () => JSON.stringify(paint(lay(menu, 640, 360, means, { focus: "menu/0/0/1", scroll: {} })))

// Sent straight through the real list decoder and CPU painter by pkg/script/ui_tests.blood.
;(globalThis as unknown as { effects: () => string }).effects = () => JSON.stringify(at(<>
  <box style={{ position: "absolute", top: 0, left: 0, width: 400, height: 300, x: 100, y: 100,
    clipPath: [[0, 0], [1, 0], [0, 1]], backgroundColor: "#f00", shader: [["add", "b", "v", 1]] }} />
  <box style={{ position: "absolute", top: 0, left: 600, width: 300, height: 300, gradient: ["#f00", "#00f"] }} />
  <box style={{ position: "absolute", top: 0, left: 1000, width: 200, height: 200, backgroundColor: "#f00" }}>
    <box style={{ width: 200, height: 200, backgroundColor: "#0f0", mixBlendMode: "plus-lighter" }} />
  </box>
  <box style={{ position: "absolute", top: 0, left: 1300, width: 400, height: 200, maskImage: "map.png" }}>
    <box style={{ width: 400, height: 200, backgroundColor: "#fff" }} />
  </box>
  <text style={{ position: "absolute", top: 500, left: 200, fontSize: 320, rotate: -5, textStrokeWidth: 15,
    textStrokeColor: "#f00", textShadow: { x: 40, y: 40, color: "#0f0" }, characters: { y: 120, scale: 1.2 }, characterProgress: 0.8 }}>HI</text>
</>, 192, 108))
