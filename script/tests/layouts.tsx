/** Screens whose boxes are known: x, y, width and height of each one in the order of the file, as Chrome 160 lays them out with the same letters. */
export interface Layout { name: string; view: JSX.Element; boxes: readonly (readonly [number, number, number, number])[] }

const Row = ({ children, style }: { children: JSX.Child; style?: JSX.Style }): JSX.Element => <box style={{ flexDirection: "row", ...style }}>{children}</box>

export const layouts: readonly Layout[] = [
  {
    name: "a row shares its room by flex",
    view: <Row style={{ width: 700, gap: 10, padding: 20 }}><box style={{ width: 100, height: 30 }} /><box style={{ flex: 1 }} /><box style={{ flex: 2 }} /></Row>,
    boxes: [[0, 0, 700, 70], [20, 20, 100, 30], [130, 20, 180, 30], [320, 20, 360, 30]],
  },
  {
    name: "what grows stops at its greatest width, and the others get the rest",
    view: <Row style={{ width: 600 }}><box style={{ flexGrow: 1, maxWidth: 100 }} /><box style={{ flexGrow: 1, width: 50 }} /><box style={{ flexGrow: 3 }} /></Row>,
    boxes: [[0, 0, 600, 0], [0, 0, 100, 0], [100, 0, 162.5, 0], [262.5, 0, 337.5, 0]],
  },
  {
    name: "a sum of flex below one leaves room",
    view: <Row style={{ width: 400 }}><box style={{ flex: 0.25, height: 9 }} /><box style={{ flex: 0.5 }} /></Row>,
    boxes: [[0, 0, 400, 9], [0, 0, 100, 9], [100, 0, 200, 9]],
  },
  {
    name: "shrinking goes by size and factor, and stops at the longest word",
    view: <Row style={{ width: 300 }}><box style={{ width: 200, height: 5 }} /><box style={{ width: 200, flexShrink: 2 }} /><box style={{ width: 100, flexShrink: 0 }} /><text style={{ width: 200 }}>Unmistakable words</text></Row>,
    boxes: [[0, 0, 300, 48], [0, 0, 74.66, 5], [74.66, 0, 0, 48], [74.66, 0, 100, 48], [174.66, 0, 125.34, 48]],
  },
  {
    name: "a row that wraps, whose lines share the height",
    view: <Row style={{ width: 340, height: 300, flexWrap: "wrap", gap: 20 }}>{[100, 150, 120, 90, 200].map(width => <box style={{ width }} />)}</Row>,
    boxes: [[0, 0, 340, 300], [0, 0, 100, 86.67], [120, 0, 150, 86.67], [0, 106.67, 120, 86.66], [140, 106.67, 90, 86.66], [0, 213.33, 200, 86.67]],
  },
  {
    name: "all ways to justify",
    view: <box style={{ width: 400 }}>{(["flex-start", "center", "flex-end", "space-between", "space-around", "space-evenly"] as const).map(justifyContent =>
      <Row style={{ justifyContent }}><box style={{ width: 40, height: 10 }} /><box style={{ width: 60 }} /><box style={{ width: 80 }} /></Row>)}</box>,
    boxes: [[0, 0, 400, 60], [0, 0, 400, 10], [0, 0, 40, 10], [40, 0, 60, 10], [100, 0, 80, 10], [0, 10, 400, 10], [110, 10, 40, 10], [150, 10, 60, 10], [210, 10, 80, 10], [0, 20, 400, 10], [220, 20, 40, 10], [260, 20, 60, 10], [320, 20, 80, 10], [0, 30, 400, 10], [0, 30, 40, 10], [150, 30, 60, 10], [320, 30, 80, 10], [0, 40, 400, 10], [36.66, 40, 40, 10], [149.98, 40, 60, 10], [283.33, 40, 80, 10], [0, 50, 400, 10], [55, 50, 40, 10], [150, 50, 60, 10], [265, 50, 80, 10]],
  },
  {
    name: "too much to justify",
    view: <box style={{ width: 100, padding: [0, 0, 0, 200] }}>{(["center", "flex-end", "space-between", "space-around"] as const).map(justifyContent =>
      <Row style={{ justifyContent, width: 100 }}><box style={{ width: 80, height: 10, flexShrink: 0 }} /><box style={{ width: 60, flexShrink: 0 }} /></Row>)}</box>,
    boxes: [[0, 0, 200, 40], [200, 0, 100, 10], [180, 0, 80, 10], [260, 0, 60, 10], [200, 10, 100, 10], [160, 10, 80, 10], [240, 10, 60, 10], [200, 20, 100, 10], [200, 20, 80, 10], [280, 20, 60, 10], [200, 30, 100, 10], [200, 30, 80, 10], [280, 30, 60, 10]],
  },
  {
    name: "all ways to align",
    view: <Row style={{ height: 100, alignItems: "center", gap: 5 }}><box style={{ width: 30, height: 40 }} /><box style={{ width: 30, height: 40, alignSelf: "flex-start" }} /><box style={{ width: 30, height: 40, alignSelf: "flex-end" }} /><box style={{ width: 30, alignSelf: "stretch" }} /><text>middle</text></Row>,
    boxes: [[0, 0, 1920, 100], [0, 30, 30, 40], [35, 0, 30, 40], [70, 60, 30, 40], [105, 0, 30, 100], [140, 38, 61.7, 24]],
  },
  {
    name: "shares of the parent, where that knows its size",
    view: <Row style={{ width: 500, height: 200, padding: 10 }}><box style={{ width: "50%", height: "25%" }} /><box style={{ width: "25%" }}><box style={{ height: "50%" }} /></box><box><box style={{ width: 20, height: 20 }} /><box style={{ height: "50%" }} /></box></Row>,
    boxes: [[0, 0, 500, 200], [10, 10, 240, 45], [250, 10, 120, 180], [250, 10, 120, 90], [370, 10, 20, 180], [370, 10, 20, 20], [370, 30, 20, 90]],
  },
  {
    name: "a share of a height that nobody knows is no height",
    view: <list><box><box style={{ height: "50%" }} /><box style={{ height: 40 }} /></box></list>,
    boxes: [[0, 0, 1920, 40], [0, 0, 1920, 40], [0, 0, 1920, 13.33], [0, 13.33, 1920, 26.67]],
  },
  {
    name: "least and greatest sizes",
    view: <box style={{ width: 400, alignItems: "flex-start" }}><box style={{ minWidth: 120, height: 10 }} /><box style={{ width: 300, maxWidth: "50%", height: 10 }} /><box style={{ minHeight: 30, width: 10 }} /><box style={{ height: 100, maxHeight: 20, width: 10 }} /></box>,
    boxes: [[0, 0, 400, 70], [0, 0, 120, 10], [0, 10, 200, 10], [0, 20, 10, 30], [0, 50, 10, 20]],
  },
  {
    name: "margins, padding and borders",
    view: <box style={{ width: 300, padding: [10, 20, 30, 40], borderWidth: 5, borderColor: "#ffffff" }}><box style={{ margin: 10, height: 20 }} /><box style={{ margin: [-5, 0, 0, -15], height: 20 }} /><box style={{ padding: 8, width: 10, height: 10 }} /></box>,
    boxes: [[0, 0, 300, 121], [55, 25, 210, 20], [30, 50, 245, 20], [45, 70, 16, 16]],
  },
  {
    name: "a screen with a middle that grows",
    view: <box style={{ flexGrow: 1 }}><box style={{ height: 80 }} /><Row style={{ flex: 1 }}><box style={{ width: 240 }} /><box style={{ flex: 1 }}><box style={{ height: "100%" }} /></box></Row><box style={{ height: 40 }} /></box>,
    boxes: [[0, 0, 1920, 1080], [0, 0, 1920, 80], [0, 80, 1920, 960], [0, 80, 240, 960], [240, 80, 1680, 960], [240, 80, 1680, 960], [0, 1040, 1920, 40]],
  },
  {
    name: "flex in a column without a height is as high as what is in it",
    view: <box style={{ alignSelf: "flex-start" }}><box style={{ flex: 1 }}><text>One</text></box><box style={{ flex: 1, padding: 10 }}><text style={{ fontSize: 40 }}>Two</text></box></box>,
    boxes: [[0, 0, 96.69, 93], [0, 0, 96.69, 24], [0, 0, 96.69, 24], [0, 24, 96.69, 69], [10, 34, 76.69, 49]],
  },
  {
    name: "absolute goes by the edges of the nearest box with a position",
    view: <box style={{ position: "relative", margin: 50, width: 400, height: 300, borderWidth: 10 }}>
      <box style={{ position: "absolute", left: 10, right: 20, top: 30, bottom: 40 }} /><box style={{ position: "absolute", right: 0, bottom: 0, width: "50%", height: "10%" }} />
      <box style={{ padding: 25 }}><box style={{ position: "absolute", left: "25%", top: 5, margin: 3 }}><text>In a corner</text></box></box></box>,
    boxes: [[50, 50, 400, 300], [70, 90, 350, 210], [250, 312, 190, 28], [60, 60, 380, 50], [158, 68, 98.61, 24], [158, 68, 98.61, 24]],
  },
  {
    name: "absolute without edges is where it would be if it were alone",
    view: <box style={{ width: 400, height: 200, justifyContent: "center", alignItems: "flex-end" }}><box style={{ width: 50, height: 50 }} /><box style={{ position: "absolute", width: 100, height: 20 }} /><box style={{ position: "absolute", top: 0 }}><text>Up</text></box></box>,
    boxes: [[0, 0, 400, 200], [350, 75, 50, 50], [300, 90, 100, 20], [373.45, 0, 26.55, 24], [373.45, 0, 26.55, 24]],
  },
  {
    name: "relative moves a box and leaves its place",
    view: <box><box style={{ height: 20, position: "relative", left: 15, top: -5 }}><box style={{ height: 10 }} /></box><box style={{ height: 20, position: "relative", right: 15, bottom: 5 }} /></box>,
    boxes: [[0, 0, 1920, 40], [15, -5, 1920, 20], [15, -5, 1920, 10], [-15, 15, 1920, 20]],
  },
  {
    name: "text breaks between words, after hyphens and where it says so",
    view: <box style={{ width: 260 }}><text>The quick brown fox jumps over a well-known, lazy dog — and on.</text><text>{"First line\nand a second"}</text><text style={{ width: 90 }}>Incomprehensibilities</text></box>,
    boxes: [[0, 0, 260, 144], [0, 0, 260, 72], [0, 72, 260, 48], [0, 120, 90, 24]],
  },
  {
    name: "text is as wide as its letters, with what moves them closer",
    view: <box style={{ alignItems: "flex-start" }}><text>AVAST, Tomorrow We Toil</text><text style={{ fontWeight: "bold", fontSize: 32 }}>AVAST, Tomorrow We Toil</text><text style={{ fontFamily: "serif", fontSize: 27 }}>AVAST, Tomorrow We Toil</text><text style={{ fontFamily: "mono" }}>AVAST, Tomorrow We Toil</text><text style={{ letterSpacing: 3 }}>AVAST</text></box>,
    boxes: [[0, 0, 1920, 150], [0, 0, 238.02, 24], [0, 24, 395.77, 39], [0, 63, 309.97, 37], [0, 100, 276, 26], [0, 126, 77.7, 24]],
  },
  {
    name: "texts in a text share its lines",
    view: <box style={{ width: 330, textAlign: "center" }}><text>You took <text style={{ fontWeight: "bold", fontSize: 34 }}>12 coins</text> out of the drawer, and <text style={{ fontFamily: "mono" }}>nobody</text> saw it.</text><text style={{ lineHeight: 1.5 }}>Lines that are<text style={{ fontSize: 40 }}> higher</text> than their letters</text></box>,
    boxes: [[0, 0, 330, 157], [0, 0, 330, 67], [0, 67, 330, 90]],
  },
  {
    name: "text beside something else gets what is left",
    view: <Row style={{ width: 300, gap: 12, alignItems: "center" }}><box style={{ width: 64, height: 64, flexShrink: 0 }} /><text>A lantern that somebody left behind on the terrace.</text></Row>,
    boxes: [[0, 0, 300, 72], [0, 4, 64, 64], [76, 0, 224, 72]],
  },
  {
    name: "a button has its words in the middle",
    view: <box style={{ alignItems: "flex-start", gap: 6 }}><button press={() => {}} style={{ padding: [8, 24] }}><text>Again</text></button><button press={() => {}} style={{ width: 200, height: 60 }}><text>Go</text></button><button press={() => {}} style={{ flexDirection: "row", gap: 4 }}><box style={{ width: 8, height: 8 }} /><text>Dot</text></button></box>,
    boxes: [[0, 0, 1920, 136], [0, 0, 100.44, 40], [24, 8, 52.44, 24], [0, 46, 200, 60], [86.75, 64, 26.48, 24], [0, 112, 44.31, 24], [0, 120, 8, 8], [12, 112, 32.31, 24]],
  },
  {
    name: "pictures keep their shape",
    view: <box style={{ alignItems: "flex-start", width: 500 }}><image src="map.png" /><image src="map.png" style={{ width: 100 }} /><image src="map.png" style={{ height: 30 }} /><image src="map.png" style={{ maxHeight: 50 }} /><Row style={{ height: 40 }}><image src="map.png" /><text>beside</text></Row></box>,
    boxes: [[0, 0, 500, 270], [0, 0, 200, 100], [0, 100, 100, 50], [0, 150, 60, 30], [0, 180, 100, 50], [0, 230, 141.38, 40], [0, 230, 80, 40], [80, 230, 61.38, 40]],
  },
  {
    name: "what is in a list does not shrink",
    view: <box style={{ height: 200 }}><box style={{ height: 50 }} /><list style={{ padding: 5, gap: 5 }}>{[1, 2, 3, 4].map(() => <box style={{ height: 60 }} />)}</list></box>,
    boxes: [[0, 0, 1920, 200], [0, 0, 1920, 31.14], [0, 31.14, 1920, 168.86], [5, 36.14, 1910, 60], [5, 101.14, 1910, 60], [5, 166.14, 1910, 60], [5, 231.14, 1910, 60]],
  },
  {
    name: "a grid in a list",
    view: <list style={{ width: 320, flexDirection: "row", flexWrap: "wrap", gap: 10, padding: 10 }}>{[1, 2, 3, 4, 5].map(() => <box style={{ width: 90, height: 90 }} />)}</list>,
    boxes: [[0, 0, 320, 210], [10, 10, 90, 90], [110, 10, 90, 90], [210, 10, 90, 90], [10, 110, 90, 90], [110, 110, 90, 90]],
  },
  {
    name: "what is not displayed is not there",
    view: <Row style={{ gap: 10 }}><box style={{ width: 10, height: 10 }} /><box style={{ width: 10, display: "none" }} />{null}{false}<box style={{ width: 10 }} /></Row>,
    boxes: [[0, 0, 1920, 10], [0, 0, 10, 10], [20, 0, 10, 10]],
  },
]
