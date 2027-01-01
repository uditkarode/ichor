/** What `ichor help patterns` tells: how the file of a garment is written, for whoever makes one. pkg/clothes/garment.blood reads it. */

const SKIRT = `{
  "ichor": "garment 1", "title": "Tube skirt", "source": "drafted for this game", "license": "CC0", "order": 10, "fabric": "jersey", "dye": "#2f3640",
  "made_for": { "height": 1.72, "waist": 0.76, "waist_height": 1.07, "hips": 1.0, "hip_height": 0.86 }, "ease": { "waist": 0.0, "hips": 0.0 },
  "pattern": { "units_in_meter": 100, "panels": {
      "front": { "vertices": [[-24, 0], [24, 0], [25, 39], [19, 60], [-19, 60], [-25, 39]], "around": "hips", "side": "front",
        "edges": [{ "endpoints": [0, 1] }, { "endpoints": [1, 2] }, { "endpoints": [2, 3] }, { "endpoints": [3, 4] }, { "endpoints": [4, 5] }, { "endpoints": [5, 0] }] },
      "back": { "vertices": [[-24, 0], [24, 0], [25, 39], [19, 60], [-19, 60], [-25, 39]], "around": "hips", "side": "back",
        "edges": [{ "endpoints": [0, 1] }, { "endpoints": [1, 2] }, { "endpoints": [2, 3] }, { "endpoints": [3, 4] }, { "endpoints": [4, 5] }, { "endpoints": [5, 0] }] } },
    "stitches": [[{ "panel": "front", "edge": 1 }, { "panel": "back", "edge": 5 }], [{ "panel": "front", "edge": 2 }, { "panel": "back", "edge": 4 }],
      [{ "panel": "front", "edge": 4 }, { "panel": "back", "edge": 2 }], [{ "panel": "front", "edge": 5 }, { "panel": "back", "edge": 1 }]] },
  "sits": [{ "panel": "front", "edge": 3, "at": "waist" }, { "panel": "back", "edge": 3, "at": "waist" }],
  "hems": [{ "panel": "front", "edge": 0, "fold": 0.02, "turns": 1 }, { "panel": "back", "edge": 0, "fold": 0.02, "turns": 1 },
    { "panel": "front", "edge": 3, "fold": 0.03, "turns": 1 }, { "panel": "back", "edge": 3, "fold": 0.03, "turns": 1 }]
}`

export const patternHelp = (): object => ({
  ok: true,
  about: "The file of a garment says which flat pieces of cloth it is cut out of and how they are sewn together, as patterns for tailors do. The engine cuts and sews them, fits them to the body of whoever wears them, and moves the cloth. assets/clothes/NAME/NAME.garment.json is such a file, and ichor check clothes FILE tells all that is wrong with it at once.",
  mesh: "For clothing already fitted to a skinned FBX, use ichor check clothes NAME.fbx to list pieces. Mark its material with layer garment in figure.json. Give the garment ichor, title, order and fabric as usual and add mesh in place of the pattern. The source and license are optional. For example, `mesh: { material: \"Outfit\", pieces: [0], trim: [1] }` simulates piece 0 and carries piece 1 along as trim. Omit pieces to use all surfaces of the material except trim. The original geometry and textures follow the cloth. See script/new/BODIES.md.",
  units: "Places on a piece are in the units of the pattern, with y up: `units_in_meter` is 100 for centimeters. All other numbers are in meters, and angles in degrees.",
  garment: {
    weave_scale: "Spacing of the main fabric’s threads relative to the sample, from 0.25 to 4. A value of 0.5 doubles the thread count. The default is 1.",
    order: "0 to 100, which garment lies outside: underwear 0, trousers 10, shirt 20, jumper 30, jacket 40, coat 50. `tucked: true` puts the lower end of a shirt into the trousers or the skirt that is worn with it, and `takes_in: true` in the file of those says that others can be tucked into them",
    fabric: "cotton, twill, denim, jersey, rib, knit, fleece, wool, corduroy, nylon, satin, linen, leather or silk. `dye` is its color, or \"indigo\" for blue jeans, which goes over blue to white as it wears, and `wash: { fade, uneven, creased, flecks }` sets overall dye loss, wear on raised cloth, small creases and the lightness of scattered fibres in the base dye, each from 0 to 1",
    made_for: "the measures of the body that the pieces are drawn for. ichor check clothes names each one that it needs. Heights are from the floor up: height, neck_height, shoulder_height, chest_height, waist_height, hip_height, inseam, knee_height, calf_height, ankle_height. Lengths are shoulders, arm and arm_to_elbow, and the others go around head, neck, chest, waist, hips, thigh, knee, calf, ankle, upper_arm, elbow and wrist",
    ease: "how much wider than that body the garment is at each of them. On other bodies it keeps this room",
  },
  pieces: {
    edges: "They follow each other counterclockwise for whoever looks at the outside of the cloth. Each is a line that is sewn or folded, so what a tailor adds for seams is not drawn. `curvature` bends one: { type: \"quadratic\", params: [[along, left]] } or { type: \"cubic\", params: [[along, left], [along, left]] }, as shares of its length",
    around: "the part of the body that it goes around: hips, spine, chest, upperChest, neck, head, and leftUpperArm, leftLowerArm, leftUpperLeg, leftLowerLeg and those of the right. It can reach along the whole trunk, arm or leg",
    side: "where its middle is on someone who stands with their arms down, with their own left: front, front left, left, back left, back, back right, right or front right",
    padding: "Thickness of filling in meters, from 0 to 0.04. It compresses at edges and under overlaps. The cloth sheet still supplies the motion.",
    more: "`warp` is the way of the threads and `up` the way that goes up the body, both [0, 1] by default. `layers`, `fabric` and `dye` are for a piece that differs, `faced: true` is for one with the same cloth on its inside as well, as a collar or a flap, which has 2 layers or more, `under` names the piece that it lies beneath, and `open` lists edges that are left as they are cut",
  },
  seams: "`stitches` has two edges for each seam. The start of one is sewn to the end of the other, or to its start with \"right_wrong\" as a third item. Both are as long as each other, or { seam: [NUMBER], gathers: true } in `sewing` says that the longer one is drawn together. Every edge is in a seam, a hem or a fastening, or it is `open`. A seam that `sewing` does not name is a plain one without stitches that show.",
  sits: "{ panel, edge, at, above }: an edge that lies at the neck, shoulder, chest, waist, hips, crotch, knee, ankle, elbow or wrist. One is enough, since the seams lead to all other pieces.",
  grips: "{ NAME: { panel, edge, from, to } or { panel, at: [x, y] } }: the places that hands and hooks hold it at, by the names that games use, such as collar, shoulder_left, front_right, cuff_left or waist_right. `from` and `to` are shares of the edge",
  to_see: {
    sewing: "{ seam: [0, 4], kind, rows, on, thread, from_edge, gap, stitch, stitches, thick, pucker, allowance, loopers }: kind is plain, overlock or \"flat felled\", `rows` of stitches lie on the piece `on`, `thread` is their color, and `stitches` is lock, chain or cover, which runs from row to row on the inside. A seam has kind plain, rows 0, stitches lock, thick 0.0005, pucker 0.5, takes_up 0 and allowance 0.01 where they are left out, and all others have to be there as soon as there are rows. `loopers` is the thread on the inside, { thread, stitch, thick, within }, the first three as in the rows when they are left out, and drawn only so many meters `within` from a hem or an open edge when that is said. Without it nothing is drawn there. Around the cut edges of an overlocked seam it needs `thread` and `stitch`",
    hems: "{ panel, edge, fold, turns, twist, loose } and the stitches as in sewing",
    patches: "{ name, what, on, at, turn, vertices, edges, open, ends, under, sewing }: what is pocket, loop, flap, label, placket, facing or patch. All of its edges are sewn onto the piece `on`, but those in `open`, and `ends` sews single ones to other pieces",
    fastenings: "{ name, kind, at, to, size, of, face, thread, way, dye, closed }: kind is button, snap, hook, zip, tie or rivet, `at` and `to` are { panel, at: [x, y] } or, for a zip, { panel, edge }, and `of` is copper, brass, steel, nickel, gunmetal (dark and dull), plastic, horn, shell, wood or cloth. What `to` is on lies over what `at` is on. A rivet has no `to`, and a button without it is only sewn on and holds nothing together. `closed`, true when it is left out, says how it is put on: false, or for a zip a share from 0 to 1, and the two sides hang apart from there on. `face` is the kind of button: ringed or dished, with a plain edge and a dent in the middle, for one with a shank behind it, and two holes or four holes for a flat one. `thread` is the color of the stitches around a buttonhole, in the holes of a flat button and at a hook. `way` is a direction on the piece of `to`, such as [1, 0]: from a button along its hole, from the bend of a hook to where it opens, and along the bow of a tie, whose `size` is how long the bow is. What is of plastic or cloth needs a `dye`",
    creases: "{ panel, from, to, angle, toward }: a fold that was pressed in, as of a collar",
    tacks: "{ panel, at, size, turn, thread }: short dense zigzags of thread, as at the corners of pockets",
    fold: "In `wear`, `what: \"fold\"` raises a roll on the panel at [x, y]. Give `size` as [length, width] in pattern units. Both are positive and the width is at most the length and at most 12 cm. `turn` is in degrees, with the steep side below the roll at zero. `amount` from 0 to 1 controls the height.",
    wear: "{ what, panel, at, size, turn, amount }: fade, whiskers, fray or crease on a spot with size [WIDE, HIGH], or with `edge` in place of `at` and size as one number, how far in from there it is worn. A dye fades to the color that its fabric has without any. Leather neither fades nor wears yet",
  },
  garment_code: "Patterns of GarmentCode can be pasted in as they are. Then each piece needs `around` and `side`, and the garment what is above.",
  example: SKIRT, wear: "ichor help clothes",
})
