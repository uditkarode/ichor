/** An ordinary modal screen. All navigation and editing state dies on close. */
import { audio, graphics, input, screen, ui } from "ichor"
import type { Detail, Language, Screen, Upscaling, World } from "ichor"
import type { Save } from "ichor/standard"
import { standardSaves } from "./saves.js"
import { apply, current, details, generations, standardSettings, upscalings } from "./settings.js"
import { nameOf, wordsIn } from "./words.js"
import type { Words } from "./words.js"

interface Options { saves?: boolean; settings?: boolean; restart?: boolean; quit?: boolean }
const spaced = (name: string): string => name.replace(/_/g, " ")
const AUTO = "auto"
const PAGES = ["sound", "controls", "picture", "game"] as const
type Page = typeof PAGES[number]
type Panel = "pause" | "settings" | "save" | "load"

class Menu {
  readonly world: World
  readonly options: Options
  private rows?: Save[]
  panel: Panel = "pause"
  page: Page = "sound"
  leaving = false
  private original = current()
  private launch = { resolution: graphics.resolution, detail: graphics.detail }
  resolution = this.launch.resolution
  detail = this.launch.detail

  constructor(world: World, options: Options) {
    this.world = world
    this.options = options
  }

  get saves(): Save[] { return this.rows ??= standardSaves.list() }
  settings(): void {
    const { resolution = "auto", detail = "auto" } = standardSettings.display()
    this.launch = { resolution, detail }
    this.original = current()
    Object.assign(this, this.launch)
    this.panel = "settings"
  }
  get dirty(): boolean {
    return this.resolution !== this.launch.resolution || this.detail !== this.launch.detail ||
      JSON.stringify(this.original) !== JSON.stringify(current())
  }
  change(page: Page): void { input.capture(null); this.page = page }
  back(): void {
    input.capture(null)
    if (this.panel === "pause") this.world.closeScreen()
    else if (this.panel === "settings" && this.dirty) this.leaving = !this.leaving
    else this.panel = "pause"
  }
  save(): void {
    const next = { resolution: this.resolution, detail: this.detail }
    standardSettings.save(next)
    this.original = current()
    this.launch = next
  }
  discard(): void {
    apply(this.original)
    Object.assign(this, this.launch)
  }
  reset(): void {
    standardSettings.reset()
    this.resolution = this.detail = "auto"
  }
}

export function pauseMenu(options: Options = {}): Screen {
  let menu: Menu
  return screen({
    modal: true,
    open({ world }) { menu = new Menu(world, options) },
    close() { if (menu.panel === "settings" && menu.dirty) menu.discard() },
    back() { menu.back() },
    page({ by }) {
      if (menu.panel === "settings" && !menu.leaving) menu.change(PAGES[(PAGES.indexOf(menu.page) + by + PAGES.length) % PAGES.length]!)
    },
    view() { return panels[menu.panel](menu) },
  })
}

const BEHIND = "#000000dc", INK = "#f1efec", QUIET = "#a5a09a", LINE = "#ffffff30", LIGHT = "#dcd7cf", DARK = "#161514"
/** How something looks that the mouse or the keys are at. */
const HERE: JSX.Style = { backgroundColor: LIGHT, color: DARK }

const texts = (): Words => wordsIn(ui.language)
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
const Foot = ({ w, wide, children }: { w: Menu; wide: number; children?: JSX.Child }): JSX.Element => (
  <box style={{ width: wide, height: 116, flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
    <button name={texts().back} press={() => { w.back() }} focused={{ color: DARK, backgroundColor: LIGHT }} style={{ flexDirection: "row", gap: 14, height: 48, padding: [0, 14] }}>
      {input.device === "keys" && <box style={{ height: 30, padding: [0, 8], justifyContent: "center", backgroundColor: "#0a0a0a", borderWidth: 1, borderColor: "#77716a" }}><text style={{ fontSize: 17, color: INK }}>Esc</text></box>}
      <text style={{ fontSize: 22 }}>{texts().back}</text>
    </button>
    {children}
  </box>
)

function pause(w: Menu): JSX.Element {
  const t = texts(), ends = w.world.stage !== "play"
  return (
    <Sheet title={t.paused}>
      <box style={{ margin: [120, 0, 0, 0] }}>
        <Choices wide={420}>
          <Item label={t.resume} press={() => { w.world.closeScreen() }} />
          {w.options.saves !== false && !ends && <Item label={t.save} press={() => { w.panel = "save" }} />}
          {w.options.saves !== false && w.saves.length > 0 && <Item label={t.load} press={() => { w.panel = "load" }} />}
          {w.options.settings !== false && <Item label={t.settings} press={() => { w.settings() }} />}
          {w.options.restart !== false && <Item label={t.restart} press={() => { w.world.closeScreen(); w.world.restart() }} />}
          {w.options.quit !== false && <Item label={t.quit} press={() => { w.world.quit() }} />}
        </Choices>
      </box>
    </Sheet>
  )
}

/** One saved game, with its picture. */
const Card = ({ save, t, press }: { save: Save; t: Words; press: () => void }): JSX.Element => (
  <button press={press} focused={HERE} name={save.slot} style={{ flexDirection: "row", justifyContent: "flex-start", gap: 24, padding: 12, borderWidth: 1, borderColor: LINE, textAlign: "left" }}>
    {save.picture === null ? <box style={{ width: 192, height: 108, backgroundColor: LINE }} /> : <image src={save.picture} style={{ width: 192, height: 108 }} />}
    <box style={{ gap: 6, flex: 1 }}>
      <text style={{ fontSize: 23 }}>{capital(spaced(save.place))}</text>
      <text style={{ fontSize: 19, opacity: 0.75 }}>{[save.when, clock(save.time)].filter(x => x !== "").join("   ")}</text>
      {save.slot === AUTO && <text style={{ fontSize: 19, opacity: 0.75 }}>{t.auto}</text>}
    </box>
  </button>
)

function save(w: Menu): JSX.Element {
  const t = texts(), all = w.saves.filter(s => s.slot !== AUTO)
  const into = (slot: string): void => { standardSaves.save(w.world, slot); w.world.closeScreen() }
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
function load(w: Menu): JSX.Element {
  const t = texts(), all = w.saves
  return (
    <Sheet title={t.load}>
      <list style={{ width: SAVES, flex: 1, gap: 8 }}>
        {all.length ? all.map(s => <Card key={s.slot} save={s} t={t} press={() => { standardSaves.load(w.world, s.slot) }} />) : <text style={{ fontSize: 22, color: QUIET }}>{t.no_saves}</text>}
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
const keyName = (key: string): string => (key.length === 1 ? key.toUpperCase() : capital(key))

const SETTINGS = 1240
/** That the graphics card can’t do the upscaling that was chosen, or null when it can. */
function noRoom(): string | null { const t = texts(), refused = graphics.rejectedUpscaling; return refused === null ? null : t.no_room.replace("{}", t[refused as Exclude<Upscaling, "auto">]) }
/** Asks what to do with changes that are not saved. */
function leaving(w: Menu): JSX.Element {
  const t = texts(), leave = (): void => { w.leaving = false; w.back() }
  return (
    <Sheet title={t.save_changes}>
      <box style={{ margin: [120, 0, 0, 0] }}>
        <Choices wide={420}>
          <Item label={t.keep} press={() => { w.save(); leave() }} />
          <Item label={t.dont_save} press={() => { w.discard(); leave() }} />
          <Item label={t.back} press={() => { w.back() }} />
        </Choices>
      </box>
    </Sheet>
  )
}
function options(w: Menu): JSX.Element {
  if (w.leaving) return leaving(w)
  const t = texts(), by = input.device, page = w.page, languages = ui.languages, asks = input.capturing
  const names: Readonly<Record<string, string>> = { ...t, back: t.backward }
  return (
    <Sheet title={t.settings}>
      <box style={{ flexDirection: "row", gap: 28, flex: 1, width: SETTINGS, alignItems: "flex-start" }}>
      <Choices wide={300}>
        {PAGES.map(p => <Item key={p} left name={p} on={p === page} label={t[p as "sound" | "controls" | "picture" | "game"]} press={() => { w.change(p) }} />)}
      </Choices>
      <list key={page} style={{ flex: 1, height: "100%" }}>
        {page === "sound" && <>
          <Level label={t.volume} value={audio.volume} set={v => { audio.volume = v }} />
          <Level label={t.music} value={audio.music} set={v => { audio.music = v }} />
          <Level label={t.speech} value={audio.speech} set={v => { audio.speech = v }} />
          <Level label={t.effects} value={audio.effects} set={v => { audio.effects = v }} />
        </>}
        {page === "controls" && <>
          {by === "keys" ? <>
            <Level label={t.mouse_speed} value={input.mouse_speed} from={0.2} to={3} step={0.1} set={v => { input.mouse_speed = v }} />
            <Row label={t.invert_look}><switch name={t.invert_look} on={input.invert_look} set={v => { input.invert_look = v }} /></Row>
          </> : <>
            <Level label={t.stick_speed} value={input.stick_speed} from={0.2} to={3} step={0.1} set={v => { input.stick_speed = v }} />
            <Row label={t.invert_look}><switch name={t.invert_look} on={input.invert_stick} set={v => { input.invert_stick = v }} /></Row>
            <Row label={t.rumble}><switch name={t.rumble} on={input.rumble} set={v => { input.rumble = v }} /></Row>
          </>}
          {input.actions.map(a => (
            <Row key={a} label={names[a] ?? capital(spaced(a))}>
              <button name={`key ${a}`} press={() => { input.capture(a) }} focused={HERE} style={{ width: 200, height: 40, borderWidth: 1, borderColor: LINE }}>
                <text style={{ fontSize: 20 }}>{asks === a ? (by === "keys" ? t.press_key : t.press_button) : keyName(input.keys[a]!)}</text>
              </button>
            </Row>
          ))}
        </>}
        {page === "picture" && <>
          {graphics.resolutions.length > 1 && <Row label={t.resolution}><choice name={t.resolution} value={w.resolution} of={graphics.resolutions} say={v => (v === "auto" ? t.on_its_own : v.replace("x", " × "))} set={v => { w.resolution = v }} /></Row>}
          {w.resolution !== graphics.resolution && <text style={{ fontSize: 18, color: QUIET, padding: [10, 24] }}>{t.next_start}</text>}
          <Row label={graphics.upscaler || t.upscaling}><choice name={graphics.upscaler || t.upscaling} value={graphics.upscaling} of={upscalings} say={v => (v === "auto" ? t.on_its_own : t[v as Exclude<Upscaling, "auto">])} set={v => { graphics.upscaling = v as Upscaling }} /></Row>
          {noRoom() !== null && <text style={{ fontSize: 18, color: QUIET, padding: [10, 24] }}>{noRoom()}</text>}
          {graphics.upscaler !== "" && graphics.supportsFrameGeneration && <Row label={t.frame_generation}><choice name={t.frame_generation} value={graphics.frame_generation} of={generations} say={v => (v === "auto" ? t.on_its_own : t[v as "on" | "off"])} set={v => { graphics.frame_generation = v as typeof graphics.frame_generation }} /></Row>}
          {graphics.supportsPhotoLook && <Row label={t.photo_look}><switch name={t.photo_look} on={graphics.photo_look} set={v => { graphics.photo_look = v }} /></Row>}
          <Row label={t.detail}><choice name={t.detail} value={w.detail} of={details} say={v => (v === "auto" ? t.on_its_own : t[v as "high" | "low"])} set={v => { w.detail = v as Detail }} /></Row>
          {w.detail !== graphics.detail && <text style={{ fontSize: 18, color: QUIET, padding: [10, 24] }}>{t.next_start}</text>}
          <Row label={t.full_screen}><switch name={t.full_screen} on={graphics.full_screen} set={v => { graphics.full_screen = v }} /></Row>
          <Row label={t.camera_shake}><switch name={t.camera_shake} on={graphics.camera_shake} set={v => { graphics.camera_shake = v }} /></Row>
        </>}
        {page === "game" && <>
          {languages.length > 1 && <Row label={t.language}><choice name={t.language} value={ui.language} of={languages} say={nameOf} set={v => { ui.language = v as Language }} /></Row>}
          <Level label={t.interface_size} value={ui.scale} from={0.7} to={1.4} step={0.1} set={v => { ui.scale = v }} />
          <Level label={t.subtitles} value={ui.subtitles} from={0.5} to={2} step={0.1} set={v => { ui.subtitles = v }} />
        </>}
      </list>
      </box>
      <Foot w={w} wide={SETTINGS}>
        <box style={{ flexDirection: "row", gap: 14 }}>
          <button press={() => { w.reset() }} focused={HERE} style={{ height: 48, padding: [0, 14] }}><text style={{ fontSize: 22 }}>{t.reset}</text></button>
          <button press={() => { w.save() }} focused={HERE} style={{ height: 48, padding: [0, 28], borderWidth: 1, borderColor: LINE }}><text style={{ fontSize: 22, opacity: w.dirty ? 1 : 0.4 }}>{t.keep}</text></button>
        </box>
      </Foot>
    </Sheet>
  )
}

const panels: Readonly<Record<Panel, (w: Menu) => JSX.Element>> = { pause, settings: options, save, load }
