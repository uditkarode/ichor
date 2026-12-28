/** What each game has over its picture without writing it: the bars of a cutscene, what is said in it, dialogues, and a picture that fades. A screen of the game with the name captions or dialogue takes the place of that one. */
import { covers } from "./camera.js"
import { narrated } from "./cutscene.js"
import type { World } from "./world.js"

/** Pixels of each of the two bars, for a picture that is 2.39 times as wide as it is high. */
const BAR = 138
const FULL = { position: "absolute", left: 0, top: 0, right: 0, bottom: 0 } as const
/** Seconds that the hint how to skip shows for. */
const HINTS = 5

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
        {lines.slice(-2).map((l, i) => <text key={i} style={{ fontSize: 32, maxWidth: 1240, textAlign: "center", color: "#ffffff", backgroundColor: "#000000a0", borderRadius: 6, padding: [6, 16] }}>{l.who ? `${l.who}: ${l.text}` : l.text}</text>)}
      </box>
    ))
    if (w.s.camera.time < HINTS || w.s.time - film.begun < HINTS && film.shot === 0) add("skip", 891, <text style={{ position: "absolute", right: 48, bottom: 52, fontSize: 22, color: "#ffffffa0" }}>Space to skip</text>)
  }
  const talk = w.face.dialogue as Spoken | null
  if (talk && !w.files.screens.has("dialogue")) add("dialogue", 892, (
    <box style={{ position: "absolute", left: 0, right: 0, bottom: 64, alignItems: "center" }}>
      <box style={{ width: 1040, backgroundColor: "#14161be6", borderRadius: 12, padding: [26, 34], gap: 14 }}>
        {talk.who ? <text style={{ fontSize: 22, fontWeight: "bold", color: "#f2c46d" }}>{talk.who}</text> : null}
        <text style={{ fontSize: 30, lineHeight: 1.35, color: "#ffffff" }}>{talk.text}</text>
        {talk.choices.length
          ? <box style={{ gap: 8 }}>{talk.choices.map((c, i) => (
            <button key={i} press={c.choose} style={{ alignItems: "flex-start", backgroundColor: "#2a2f3a", borderRadius: 8, padding: [12, 18] }}>
              <text style={{ fontSize: 26, color: "#ffffff" }}>{`${i + 1}. ${c.text}`}</text>
            </button>
          ))}</box>
          : <text style={{ fontSize: 20, color: "#ffffff80", alignSelf: "flex-end" }}>Space</text>}
      </box>
    </box>
  ))
  return out
}
