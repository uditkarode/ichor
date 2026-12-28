/**
 * The pause screen that every game has, with its parts for the settings and for saved games. A game that has a file of the same
 * name in ui/ shows that in its place.
 */
import { AUTO, list } from "./saves.js"
import type { Listed } from "./saves.js"
import { actionsOf, QUALITIES, settings } from "./settings.js"
import { nameOf, wordsIn } from "./words.js"
import type { Words } from "./words.js"
import { words as spaced } from "./world.js"
import type { World } from "./world.js"

export type Menu = "pause" | "settings" | "save" | "load"
export const MENUS: readonly string[] = ["pause", "settings", "save", "load"]
/** In front of all screens of games that say nothing about their layer. */
export const MENU_LAYER = 900

const DIM = "#07090c8c", PANEL = "#0c0f13", INK = "#f1f3f5", QUIET = "#a9b0b8", LINE = "#ffffff1f"
/** How a row looks that the mouse or the keys are at. */
const HERE: JSX.Style = { backgroundColor: "#ffffff1f" }

/** Whether a game has a part of the menu. */
export function has(w: World, what: "save" | "settings" | "restart" | "quit"): boolean {
  const m = w.files.game.menu
  return m !== false && (m?.[what] ?? true)
}
const texts = (): Words => wordsIn(settings().face.language)
const clock = (seconds: number): string => { const s = Math.floor(seconds), two = (n: number): string => String(n).padStart(2, "0"); return s >= 3600 ? `${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}` : `${Math.floor(s / 60)}:${two(s % 60)}` }
const capital = (t: string): string => t.charAt(0).toUpperCase() + t.slice(1)

/** The panel at the left that all parts are in, over the game, which gets darker. */
const Sheet = ({ title, above, wide, children }: { title: string; above?: string; wide: number; children?: JSX.Child }): JSX.Element => (
  <box style={{ width: "100%", height: "100%", backgroundColor: DIM, transition: 0.15, enter: { opacity: 0 } }}>
    <box style={{ width: wide, height: "100%", backgroundColor: PANEL, padding: [72, 48, 48, 48], gap: 28, color: INK, transition: 0.18, enter: { left: -40 } }}>
      <box style={{ padding: [0, 20], gap: 6 }}>
        {above !== undefined && <text style={{ fontSize: 20, color: QUIET }}>{above}</text>}
        <text style={{ fontSize: 44, fontWeight: "bold" }}>{title}</text>
      </box>
      {children}
    </box>
  </box>
)
const Item = ({ label, press }: { label: string; press: () => void }): JSX.Element => (
  <button press={press} focused={HERE} style={{ alignItems: "flex-start", padding: [13, 20], borderRadius: 6 }}><text style={{ fontSize: 28 }}>{label}</text></button>
)

function pause(w: World): JSX.Element {
  const t = texts(), ends = w.s.stage !== "play"
  return (
    <Sheet title={t.paused} above={w.files.game.title} wide={480}>
      <box style={{ gap: 4 }}>
        <Item label={t.resume} press={() => { w.closeMenu() }} />
        {has(w, "save") && !ends && <Item label={t.save} press={() => { w.openMenu("save") }} />}
        {has(w, "save") && list(w.files).length > 0 && <Item label={t.load} press={() => { w.openMenu("load") }} />}
        {has(w, "settings") && <Item label={t.settings} press={() => { w.openMenu("settings") }} />}
        {has(w, "restart") && <Item label={t.restart} press={() => { w.closeMenu(); w.s.next = { place: w.s.place, anew: true } }} />}
        {has(w, "quit") && <Item label={t.quit} press={() => { w.wants.quit = true }} />}
      </box>
    </Sheet>
  )
}

/** One saved game, with its picture. */
const Card = ({ save, t, press }: { save: Listed; t: Words; press: () => void }): JSX.Element => (
  <button press={press} focused={HERE} name={save.slot} style={{ flexDirection: "row", justifyContent: "flex-start", gap: 20, padding: 12, borderRadius: 8, textAlign: "left" }}>
    {save.picture === null ? <box style={{ width: 192, height: 108, borderRadius: 4, backgroundColor: LINE }} /> : <image src={save.picture} style={{ width: 192, height: 108, borderRadius: 4 }} />}
    <box style={{ gap: 6, flex: 1 }}>
      <text style={{ fontSize: 24 }}>{capital(spaced(save.place))}</text>
      <text style={{ fontSize: 18, color: QUIET }}>{[save.when, clock(save.time)].filter(x => x !== "").join(" \u00b7 ")}</text>
      {save.slot === AUTO && <text style={{ fontSize: 18, color: QUIET }}>{t.auto}</text>}
      {save.broken !== null && <text style={{ fontSize: 18, color: "#ff9d8f" }}>{capital(save.broken)}</text>}
    </box>
  </button>
)

function save(w: World): JSX.Element {
  const t = texts(), all = list(w.files).filter(s => s.slot !== AUTO)
  const into = (slot: string): void => { w.askSave(slot); w.closeMenu(); w.wants.word = t.saved }
  const free = (): string => { let n = 1; while (all.some(s => s.slot === `save_${n}`)) n++; return `save_${n}` }
  return (
    <Sheet title={t.save} above={t.paused} wide={760}>
      <list style={{ flex: 1, gap: 8, padding: 4 }}>
        <Item label={t.new_save} press={() => { into(free()) }} />
        {all.map(s => <Card key={s.slot} save={s} t={t} press={() => { into(s.slot) }} />)}
      </list>
      <Item label={t.back} press={() => { w.back() }} />
    </Sheet>
  )
}
function load(w: World): JSX.Element {
  const t = texts(), all = list(w.files)
  return (
    <Sheet title={t.load} above={t.paused} wide={760}>
      <list style={{ flex: 1, gap: 8, padding: 4 }}>
        {all.length ? all.map(s => <Card key={s.slot} save={s} t={t} press={() => { w.wants.load = s.slot }} />) : <text style={{ fontSize: 22, color: QUIET, padding: 20 }}>{t.no_saves}</text>}
      </list>
      <Item label={t.back} press={() => { w.back() }} />
    </Sheet>
  )
}

const Row = ({ label, children }: { label: string; children?: JSX.Child }): JSX.Element => (
  <box style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", height: 56, padding: [0, 16], gap: 24, borderRadius: 6 }}>
    <text style={{ fontSize: 22 }}>{label}</text>
    {children}
  </box>
)
/** A slider with its value beside it, as a share of what is usual. */
const Level = ({ label, value, set, from = 0, to = 1, step = 0.05 }: { label: string; value: number; set: (v: number) => void; from?: number; to?: number; step?: number }): JSX.Element => (
  <Row label={label}>
    <box style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
      <text style={{ fontSize: 20, color: QUIET, width: 64, textAlign: "right" }}>{`${Math.round(value * 100)}%`}</text>
      <slider name={label} value={value} from={from} to={to} step={step} set={set} style={{ width: 280 }} />
    </box>
  </Row>
)
/** Keys by the words that are on them. */
export const keyName = (key: string): string => (key.length === 1 ? key.toUpperCase() : capital(key))

export const PAGES: readonly string[] = ["sound", "controls", "picture", "game"]
function options(w: World): JSX.Element {
  const t = texts(), s = settings().face, { by } = settings(), page = w.s.screens.page, languages = [...w.files.texts.keys()], asks = w.s.screens.asks
  const names: Readonly<Record<string, string>> = { ...t, back: t.backward }
  return (
    <Sheet title={t.settings} above={w.files.game.title} wide={820}>
      <tabs value={page} of={PAGES} set={v => { w.s.screens = { ...w.s.screens, page: v, asks: null, scroll: {} } }} say={v => t[v as "sound" | "controls" | "picture" | "game"]} style={{ padding: [0, 20], gap: 36, fontSize: 24 }} />
      <list key={page} style={{ flex: 1, gap: 2, padding: 4 }}>
        {page === "sound" && <>
          <Level label={t.volume} value={s.volume} set={v => { s.volume = v }} />
          <Level label={t.music} value={s.music} set={v => { s.music = v }} />
          <Level label={t.speech} value={s.speech} set={v => { s.speech = v }} />
          <Level label={t.effects} value={s.effects} set={v => { s.effects = v }} />
        </>}
        {page === "controls" && <>
          {by === "keys" ? <>
            <Level label={t.mouse_speed} value={s.mouse_speed} from={0.2} to={3} step={0.1} set={v => { s.mouse_speed = v }} />
            <Row label={t.invert_look}><switch name={t.invert_look} on={s.invert_look} set={v => { s.invert_look = v }} /></Row>
          </> : <>
            <Level label={t.stick_speed} value={s.stick_speed} from={0.2} to={3} step={0.1} set={v => { s.stick_speed = v }} />
            <Row label={t.invert_look}><switch name={t.invert_look} on={s.invert_stick} set={v => { s.invert_stick = v }} /></Row>
            <Row label={t.rumble}><switch name={t.rumble} on={s.rumble} set={v => { s.rumble = v }} /></Row>
          </>}
          {actionsOf(w.files).filter(a => by === "keys" || settings().buttons[a] !== undefined).map(a => (
            <Row key={a} label={names[a] ?? capital(spaced(a))}>
              <button name={`key ${a}`} press={() => { w.s.screens = { ...w.s.screens, asks: a } }} focused={HERE} style={{ width: 200, height: 40, borderRadius: 6, borderWidth: 1, borderColor: "#ffffff40" }}>
                <text style={{ fontSize: 20, ...(asks === a ? { color: "#ffd98a" } : {}) }}>{asks === a ? (by === "keys" ? t.press_key : t.press_button) : keyName(s.keys[a]!)}</text>
              </button>
            </Row>
          ))}
        </>}
        {page === "picture" && <>
          <Row label={t.quality}><choice name={t.quality} value={s.quality} of={QUALITIES} say={v => (v === "auto" ? t.on_its_own : t[v as "low" | "medium" | "high"])} set={v => { s.quality = v }} /></Row>
          <Row label={t.full_screen}><switch name={t.full_screen} on={s.full_screen} set={v => { s.full_screen = v }} /></Row>
          <Row label={t.camera_shake}><switch name={t.camera_shake} on={s.camera_shake} set={v => { s.camera_shake = v }} /></Row>
        </>}
        {page === "game" && <>
          {languages.length > 1 && <Row label={t.language}><choice name={t.language} value={s.language} of={languages} say={nameOf} set={v => { s.language = v }} /></Row>}
          <Level label={t.interface_size} value={s.interface_size} from={0.7} to={1.4} step={0.1} set={v => { s.interface_size = v }} />
          <Level label={t.subtitles} value={s.subtitles} from={0.5} to={2} step={0.1} set={v => { s.subtitles = v }} />
        </>}
      </list>
      <box style={{ flexDirection: "row", justifyContent: "space-between" }}>
        <Item label={t.back} press={() => { w.back() }} />
        <Item label={t.reset} press={() => { settings().reset() }} />
      </box>
    </Sheet>
  )
}

export const menus: Readonly<Record<Menu, (w: World) => JSX.Element>> = { pause, settings: options, save, load }
