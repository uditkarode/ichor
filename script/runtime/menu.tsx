/**
 * The pause screen that every game has, with its parts for the settings and for saved games. A game that has a file of the same
 * name in ui/ shows that in its place.
 */
import { AUTO, list } from "./saves.js"
import type { Listed } from "./saves.js"
import { actionsOf, detailNow, DETAILS, GENERATIONS, hasPhotoLook, makesFrames, resolutionNow, resolutions, settings, upscalerName, UPSCALINGS } from "./settings.js"
import type { Upscaling } from "./settings.js"
import { nameOf, wordsIn } from "./words.js"
import type { Words } from "./words.js"
import { words as spaced } from "./world.js"
import type { World } from "./world.js"

export type Menu = "pause" | "settings" | "save" | "load"
export const MENUS: readonly string[] = ["pause", "settings", "save", "load"]
/** In front of all screens of games that say nothing about their layer. */
export const MENU_LAYER = 900

const BEHIND = "#000000dc", INK = "#f1efec", QUIET = "#a5a09a", LINE = "#ffffff30", LIGHT = "#dcd7cf", DARK = "#161514"
/** How something looks that the mouse or the keys are at. */
const HERE: JSX.Style = { backgroundColor: LIGHT, color: DARK }

/** Whether a game has a part of the menu. */
export function has(w: World, what: "save" | "settings" | "restart" | "quit"): boolean {
  const m = w.files.game.menu
  return m !== false && (m?.[what] ?? true)
}
const texts = (): Words => wordsIn(settings().face.language)
const clock = (seconds: number): string => { const s = Math.floor(seconds), two = (n: number): string => String(n).padStart(2, "0"); return s >= 3600 ? `${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}` : `${Math.floor(s / 60)}:${two(s % 60)}` }
const capital = (t: string): string => t.charAt(0).toUpperCase() + t.slice(1)

/** All parts are over the game, which gets darker, with their name at the top. */
const Sheet = ({ title, children }: { title: string; children?: JSX.Child }): JSX.Element => (
  <box style={{ width: "100%", height: "100%", backgroundColor: BEHIND, color: INK, alignItems: "center", transition: 0.15, enter: { opacity: 0 } }}>
    <text style={{ fontSize: 46, letterSpacing: 2, margin: [118, 0, 44, 0] }}>{title}</text>
    {children}
  </box>
)
/** A thin frame around choices that are below each other. */
const Choices = ({ wide, children }: { wide: number; children?: JSX.Child }): JSX.Element => (
  <box style={{ width: wide, backgroundColor: "#000000b0", borderWidth: 1, borderColor: LINE }}>{children}</box>
)
const Item = ({ label, name, press, on = false, left = false }: { label: string; name?: string; press: () => void; on?: boolean; left?: boolean }): JSX.Element => (
  <button press={press} name={name} focused={HERE} style={{ height: 56, padding: [0, 24], alignItems: left ? "flex-start" : "center", ...(on ? { backgroundColor: "#ffffff26" } : {}) }}><text style={{ fontSize: 24 }}>{label}</text></button>
)
/** What leads back, with its key, and what else is at the lower edge. */
const Foot = ({ w, wide, children }: { w: World; wide: number; children?: JSX.Child }): JSX.Element => (
  <box style={{ width: wide, height: 116, flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
    <button name={texts().back} press={() => { w.back() }} focused={{ color: DARK, backgroundColor: LIGHT }} style={{ flexDirection: "row", gap: 14, height: 48, padding: [0, 14] }}>
      {settings().by === "keys" && <box style={{ height: 30, padding: [0, 8], justifyContent: "center", backgroundColor: "#0a0a0a", borderWidth: 1, borderColor: "#77716a" }}><text style={{ fontSize: 17, color: INK }}>Esc</text></box>}
      <text style={{ fontSize: 22 }}>{texts().back}</text>
    </button>
    {children}
  </box>
)

function pause(w: World): JSX.Element {
  const t = texts(), ends = w.s.stage !== "play"
  return (
    <Sheet title={t.paused}>
      <box style={{ margin: [120, 0, 0, 0] }}>
        <Choices wide={420}>
          <Item label={t.resume} press={() => { w.closeMenu() }} />
          {has(w, "save") && !ends && <Item label={t.save} press={() => { w.openMenu("save") }} />}
          {has(w, "save") && list(w.files).length > 0 && <Item label={t.load} press={() => { w.openMenu("load") }} />}
          {has(w, "settings") && <Item label={t.settings} press={() => { w.openMenu("settings") }} />}
          {has(w, "restart") && <Item label={t.restart} press={() => { w.closeMenu(); w.s.next = { place: w.s.place, anew: true } }} />}
          {has(w, "quit") && <Item label={t.quit} press={() => { w.wants.quit = true }} />}
        </Choices>
      </box>
    </Sheet>
  )
}

/** One saved game, with its picture. */
const Card = ({ save, t, press }: { save: Listed; t: Words; press: () => void }): JSX.Element => (
  <button press={press} focused={HERE} name={save.slot} style={{ flexDirection: "row", justifyContent: "flex-start", gap: 24, padding: 12, borderWidth: 1, borderColor: LINE, textAlign: "left" }}>
    {save.picture === null ? <box style={{ width: 192, height: 108, backgroundColor: LINE }} /> : <image src={save.picture} style={{ width: 192, height: 108 }} />}
    <box style={{ gap: 6, flex: 1 }}>
      <text style={{ fontSize: 23 }}>{capital(spaced(save.place))}</text>
      <text style={{ fontSize: 19, opacity: 0.75 }}>{[save.when, clock(save.time)].filter(x => x !== "").join("   ")}</text>
      {save.slot === AUTO && <text style={{ fontSize: 19, opacity: 0.75 }}>{t.auto}</text>}
      {save.broken !== null && <text style={{ fontSize: 19, color: "#ff9d8f" }}>{capital(save.broken)}</text>}
    </box>
  </button>
)

function save(w: World): JSX.Element {
  const t = texts(), all = list(w.files).filter(s => s.slot !== AUTO)
  const into = (slot: string): void => { w.askSave(slot); w.closeMenu(); w.wants.word = t.saved }
  const free = (): string => { let n = 1; while (all.some(s => s.slot === `save_${n}`)) n++; return `save_${n}` }
  return (
    <Sheet title={t.save}>
      <list style={{ width: SAVES, flex: 1, gap: 8 }}>
        <Choices wide={SAVES}><Item left label={t.new_save} press={() => { into(free()) }} /></Choices>
        {all.map(s => <Card key={s.slot} save={s} t={t} press={() => { into(s.slot) }} />)}
      </list>
      <Foot w={w} wide={SAVES} />
    </Sheet>
  )
}
function load(w: World): JSX.Element {
  const t = texts(), all = list(w.files)
  return (
    <Sheet title={t.load}>
      <list style={{ width: SAVES, flex: 1, gap: 8 }}>
        {all.length ? all.map(s => <Card key={s.slot} save={s} t={t} press={() => { w.wants.load = s.slot }} />) : <text style={{ fontSize: 22, color: QUIET }}>{t.no_saves}</text>}
      </list>
      <Foot w={w} wide={SAVES} />
    </Sheet>
  )
}
const SAVES = 860

const Row = ({ label, children }: { label: string; children?: JSX.Child }): JSX.Element => (
  <box style={{ gap: 0 }}>
    <box style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", height: 57, padding: [0, 24], gap: 24 }}>
      <text style={{ fontSize: 22 }}>{label}</text>
      {children}
    </box>
    <box style={{ height: 1, backgroundColor: LINE }} />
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
const SETTINGS = 1240
/** That the graphics card can’t do the upscaling that was chosen, or null when it can. */
export function noRoom(): string | null { const t = texts(), { refused } = settings(); return refused === null ? null : t.no_room.replace("{}", t[refused as Exclude<Upscaling, "auto">]) }
/** Asks what to do with changes that are not saved. */
function leaving(w: World): JSX.Element {
  const t = texts(), leave = (): void => { w.s.screens = { ...w.s.screens, leaves: false }; w.back() }
  return (
    <Sheet title={t.save_changes}>
      <box style={{ margin: [120, 0, 0, 0] }}>
        <Choices wide={420}>
          <Item label={t.keep} press={() => { settings().save(); leave() }} />
          <Item label={t.dont_save} press={() => { settings().drop(); leave() }} />
          <Item label={t.back} press={() => { w.back() }} />
        </Choices>
      </box>
    </Sheet>
  )
}
function options(w: World): JSX.Element {
  if (w.s.screens.leaves) return leaving(w)
  const menu = w.files.game.menu, extra = menu && menu.preferences
  const t = texts(), s = settings().face, { by } = settings(), page = w.s.screens.page, languages = [...w.files.texts.keys()], asks = w.s.screens.asks
  const names: Readonly<Record<string, string>> = { ...t, back: t.backward }
  return (
    <Sheet title={t.settings}>
      <box style={{ flexDirection: "row", gap: 28, flex: 1, width: SETTINGS, alignItems: "flex-start" }}>
      <Choices wide={300}>
        {PAGES.map(p => <Item key={p} left name={p} on={p === page} label={t[p as "sound" | "controls" | "picture" | "game"]} press={() => { w.s.screens = { ...w.s.screens, page: p, asks: null, scroll: {} } }} />)}
      </Choices>
      <list key={page} style={{ flex: 1, height: "100%" }}>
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
              <button name={`key ${a}`} press={() => { w.s.screens = { ...w.s.screens, asks: a } }} focused={HERE} style={{ width: 200, height: 40, borderWidth: 1, borderColor: LINE }}>
                <text style={{ fontSize: 20 }}>{asks === a ? (by === "keys" ? t.press_key : t.press_button) : keyName(s.keys[a]!)}</text>
              </button>
            </Row>
          ))}
        </>}
        {page === "picture" && <>
          {resolutions().length > 0 && <Row label={t.resolution}><choice name={t.resolution} value={s.resolution} of={resolutions()} say={v => (v === "auto" ? t.on_its_own : v.replace("x", " × "))} set={v => { s.resolution = v }} /></Row>}
          {s.resolution !== resolutionNow() && <text style={{ fontSize: 18, color: QUIET, padding: [10, 24] }}>{t.next_start}</text>}
          <Row label={upscalerName() || t.upscaling}><choice name={upscalerName() || t.upscaling} value={s.upscaling} of={UPSCALINGS} say={v => (v === "auto" ? t.on_its_own : t[v as Exclude<Upscaling, "auto">])} set={v => { s.upscaling = v }} /></Row>
          {noRoom() !== null && <text style={{ fontSize: 18, color: QUIET, padding: [10, 24] }}>{noRoom()}</text>}
          {upscalerName() !== "" && makesFrames() && <Row label={t.frame_generation}><choice name={t.frame_generation} value={s.frame_generation} of={GENERATIONS} say={v => (v === "auto" ? t.on_its_own : t[v as "on" | "off"])} set={v => { s.frame_generation = v }} /></Row>}
          {hasPhotoLook() && <Row label={t.photo_look}><switch name={t.photo_look} on={s.photo_look} set={v => { s.photo_look = v }} /></Row>}
          <Row label={t.detail}><choice name={t.detail} value={s.detail} of={DETAILS} say={v => (v === "auto" ? t.on_its_own : t[v as "high" | "low"])} set={v => { s.detail = v }} /></Row>
          {s.detail !== detailNow() && <text style={{ fontSize: 18, color: QUIET, padding: [10, 24] }}>{t.next_start}</text>}
          <Row label={t.full_screen}><switch name={t.full_screen} on={s.full_screen} set={v => { s.full_screen = v }} /></Row>
          <Row label={t.camera_shake}><switch name={t.camera_shake} on={s.camera_shake} set={v => { s.camera_shake = v }} /></Row>
        </>}
        {page === "game" && <>
          {languages.length > 1 && <Row label={t.language}><choice name={t.language} value={s.language} of={languages} say={nameOf} set={v => { s.language = v }} /></Row>}
          <Level label={t.interface_size} value={s.interface_size} from={0.7} to={1.4} step={0.1} set={v => { s.interface_size = v }} />
          <Level label={t.subtitles} value={s.subtitles} from={0.5} to={2} step={0.1} set={v => { s.subtitles = v }} />
          {extra && w.call("menu.preferences", extra, {}) as JSX.Child}
        </>}
      </list>
      </box>
      <Foot w={w} wide={SETTINGS}>
        <box style={{ flexDirection: "row", gap: 14 }}>
          <button press={() => { settings().reset() }} focused={HERE} style={{ height: 48, padding: [0, 14] }}><text style={{ fontSize: 22 }}>{t.reset}</text></button>
          <button press={() => { settings().save() }} focused={HERE} style={{ height: 48, padding: [0, 28], borderWidth: 1, borderColor: LINE }}><text style={{ fontSize: 22, opacity: settings().unsaved ? 1 : 0.4 }}>{t.keep}</text></button>
        </box>
      </Foot>
    </Sheet>
  )
}

export const menus: Readonly<Record<Menu, (w: World) => JSX.Element>> = { pause, settings: options, save, load }
