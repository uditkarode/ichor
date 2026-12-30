/** What each game has over its picture without writing it: what the use key does, messages and what people say while no screen of the game shows those, the bars of a cutscene, what is said in it, dialogues, and a picture that fades. A screen of the game with the name captions or dialogue takes the place of that one. */
import { covers, hasPointer } from "./camera.js"
import { narrated } from "./cutscene.js"
import { settings } from "./settings.js"
import type { World } from "./world.js"

/** Pixels of each of the two bars, for a picture that is 2.39 times as wide as it is high. */
const BAR = 138
const FULL = { position: "absolute", left: 0, top: 0, right: 0, bottom: 0 } as const
/** Seconds that the hint how to skip shows for. */
const HINTS = 5

/** What an action is on, as the player finds it on a key or a gamepad. */
const keyOf = (action: string): string => { const name = settings().face.keys[action] ?? ""; return name.charAt(0).toUpperCase() + name.slice(1) }
const LINE = { color: "#ffffff", backgroundColor: "#00000090", padding: [6, 16] } as const

interface Spoken { who: string; text: string; choices: { text: string; choose: () => void }[] }
interface Over { name: string; layer: number; root: JSX.Element }

export function overlays(w: World): Over[] {
  const out: Over[] = []
  const add = (name: string, layer: number, root: JSX.Element): void => { out.push({ name, layer, root }) }
  const { fade, color, bars } = covers(w)
  const film = w.s.cutscene
  const dark = film?.skipping ? 1 : fade
  if (dark > 0) add("fade", -900, <box style={{ ...FULL, opacity: dark, backgroundColor: (film?.skipping ? "#000000" : color) as `#${string}` }} />)
  const high = Math.round(BAR * Math.max(bars, film && w.files.cutscenes.get(film.name)?.bars !== false ? 1 : 0))
  if (high > 0) add("bars", -899, <><box style={{ position: "absolute", left: 0, right: 0, top: 0, height: high, backgroundColor: "#000000" }} /><box style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: high, backgroundColor: "#000000" }} /></>)
  if (film && !film.skipping && !w.files.screens.has("captions")) {
    const told = narrated(w)
    const lines = [...w.face.lines as { who: string; text: string }[], ...(told ? [{ who: "", text: told }] : [])]
    if (lines.length) add("captions", 890, (
      <box style={{ position: "absolute", left: 0, right: 0, bottom: BAR + 22, alignItems: "center", gap: 6 }}>
        {lines.slice(-2).map((l, i) => <text key={i} style={{ fontSize: 32, maxWidth: 1240, textAlign: "center", color: "#ffffff", backgroundColor: "#00000090", padding: [6, 16] }}>{l.who ? `${l.who}: ${l.text}` : l.text}</text>)}
      </box>
    ))
    if (w.s.camera.time < HINTS || w.s.time - film.begun < HINTS && film.shot === 0) add("skip", 891, <text style={{ position: "absolute", right: 48, bottom: 52, fontSize: 22, color: "#ffffffa0" }}>{`${keyOf("jump")} to skip`}</text>)
  }
  const talk = w.face.dialogue as Spoken | null
  if (!film && !talk && w.s.stage === "play" && !w.s.screens.paused) {
    const has = new Set([...w.files.screens.values()].flatMap(s => s.shows ?? []))
    const { prompt, message, lines } = w.face as { prompt: string | null; message: string | null; lines: { who: string; text: string }[] }
    const said = has.has("lines") ? [] : lines.slice(-3), told = has.has("message") ? null : message, uses = has.has("prompt") || hasPointer(w) ? null : prompt
    if (!has.has("prompt") && w.s.camera.view.name === "eyes") add("dot", -50, <box style={{ ...FULL, justifyContent: "center", alignItems: "center" }}><box style={{ width: 8, height: 8, borderRadius: 4, borderWidth: 1, borderColor: "#00000080", backgroundColor: uses === null ? "#ffffff90" : "#ffffff" }} /></box>)
    if (said.length || told !== null || uses !== null) add("hints", -49, (
      <box style={{ position: "absolute", left: 0, right: 0, bottom: 64, alignItems: "center", gap: 10 }}>
        {uses === null ? null : (
          <box style={{ ...LINE, flexDirection: "row", alignItems: "center", gap: 12, padding: [6, 16, 6, 8] }}>
            <box style={{ minWidth: 32, height: 32, padding: [0, 7], alignItems: "center", justifyContent: "center", backgroundColor: "#0a0a0a", borderWidth: 1, borderColor: "#77716a" }}><text style={{ fontSize: 19 }}>{keyOf("use")}</text></box>
            <text style={{ fontSize: 24 }}>{uses}</text>
          </box>
        )}
        {told === null ? null : <text style={{ ...LINE, fontSize: 28, maxWidth: 1100, textAlign: "center" }}>{told}</text>}
        {said.map((l, i) => <text key={i} style={{ ...LINE, fontSize: 28, maxWidth: 1240, textAlign: "center" }}>{l.who ? `${l.who}: ${l.text}` : l.text}</text>)}
      </box>
    ))
  }
  if (talk && !w.files.screens.has("dialogue")) add("dialogue", 892, (
    <box style={{ position: "absolute", left: 0, right: 0, bottom: 64, alignItems: "center" }}>
      <box style={{ width: 1040, backgroundColor: "#000000d0", padding: [26, 34], gap: 14 }}>
        {talk.who ? <text style={{ fontSize: 22, fontWeight: "bold", color: "#dcd7cf" }}>{talk.who}</text> : null}
        <text style={{ fontSize: 30, lineHeight: 1.35, color: "#ffffff" }}>{talk.text}</text>
        {talk.choices.length
          ? <box style={{ gap: 8 }}>{talk.choices.map((c, i) => (
            <button key={i} press={c.choose} focused={{ backgroundColor: "#dcd7cf", color: "#161514" }} style={{ alignItems: "flex-start", borderWidth: 1, borderColor: "#ffffff30", padding: [12, 18] }}>
              <text style={{ fontSize: 26 }}>{`${i + 1}. ${c.text}`}</text>
            </button>
          ))}</box>
          : <text style={{ fontSize: 20, color: "#ffffff80", alignSelf: "flex-end" }}>{keyOf("jump")}</text>}
      </box>
    </box>
  ))
  return out
}
