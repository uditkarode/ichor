# How to make a body in Blender

Use `ichor check body FILE` to check a person before adding them to a game.

## Skinned FBX figures

The engine reads FBX directly, including embedded pictures. Keep external pictures under the model's folder at their original relative paths. A prop only needs the model and its pictures. To use the human animation library and wear clothes, put a `figure.json` beside the skinned model. Keep one figure per folder.

For a playable figure, Ichor fits clothes and skin in the FBX bind pose. Use that same pose for contact geometry, grips and fastenings. You can save the scene with the armature posed. When you load the FBX as a static model, Ichor uses the saved pose and the material settings from `figure.json`. The entire original outfit stays visible. A dedicated `solid_mesh` stays hidden.

    ichor check body visitor.fbx
    ichor add character visitor.fbx game=games/example name=visitor

The second command copies the FBX, the profile and the pictures it uses into `assets/figures/visitor/` in the game. You can also put them there yourself, with the model named `visitor.fbx`. Use `figure: "visitor"` and the same `wear` list as for other figures.

### Wearing clothes from the FBX

Run `ichor check clothes visitor.fbx` to list the skinned object names and the connected surfaces of each material. Each material's piece numbers start at zero. The bounds are in meters. The command reads the FBX without changing it or requiring a profile.

Set the clothing material's `layer` to `"garment"` in `figure.json` and leave it out of `hide`. This reserves its geometry for the wardrobe. Static models still show all the original clothes. A shirt painted on skin has no independent surface to simulate.

When separate Blender objects share a material, name the garment's use of it in the figure profile. For example, a body and a coat can both use the same texture atlas.

    "materials": {
      "Atlas": { "layer": "skin" },
      "Shell": { "source": { "node": "Coat", "material": "Atlas" }, "layer": "garment" }
    }

Use `"mesh": { "material": "Shell" }` in the garment. Only the faces of `Coat` using `Atlas` belong to `Shell`. The original material and the new name each take their own settings. Use a unique object name from `ichor check clothes` and a new name for each such assignment.

For example, put this file in `assets/clothes/tee/tee.garment.json` and add `"tee"` to the figure's `wear` list. Use the material name and piece numbers reported for your model.

    {
      "ichor": "garment 1", "title": "T-shirt", "source": "Example", "license": "CC0",
      "order": 20, "fabric": "jersey", "mesh": { "material": "Outfit", "pieces": [2] }
    }

Omit `pieces` to use the whole material. List attached details such as buttons in `mesh.trim`, for example `"trim": [1]`. They follow the fabric without adding simulation points. Each piece can belong to only one of the two lists. Use a separate garment file for each item in a shared material. See the [shirt](../../games/wardrobe_alley/assets/clothes/fbx_jersey/fbx_jersey.garment.json) and [shorts](../../games/wardrobe_alley/assets/clothes/fbx_shorts/fbx_shorts.garment.json).

If a garment uses several materials, list them together in `mesh.parts`. Mark each as `"layer": "garment"` in the figure. Piece numbers start at zero for each material.

    "mesh": {
      "parts": [
        { "material": "Shell" },
        { "material": "Sleeves", "pieces": [0, 1] },
        { "material": "Hardware", "trim": [0, 1] }
      ]
    }

Vertices shared along material boundaries stay sewn together in the simulation. Align the seam vertices in Blender. Leave a gap at an opening that should stay free. Each material keeps its own textures and shading. The garment's `fabric` controls how the cloth moves. Trim retains its original finish.

The engine keeps the original triangles, UVs and textures for drawing and builds a lighter cloth surface for motion and contact. A mesh garment uses the fit of its source figure. Use a sewing pattern for clothing that needs to resize to different bodies.

A fitted garment relaxes toward the bends in its bind pose. To give fabric a stiff lining, increase `mesh.bend_scale`. For example, a structured cap might use `"mesh": { "material": "Knit", "bend_scale": 25 }`. The default is 1. Values from 0.01 to 100 scale bending stiffness while keeping the fabric's weight and resistance to stretching.

Name a grip on the mesh when an action must catch a particular patch, for example the other sleeve when the wrists cross. Each point is in meters on the garment in the figure's bind pose, in the same space as the contact segments. The importer projects the mark onto a triangle once. The hand aims at that spot as the triangle moves and holds the fabric around it.

    "mesh": {
      "material": "Canvas",
      "grips": { "left_cuff": [0.65, 1.43, -0.08] }
    }

Use `at: "left_cuff"` in a grip or a cloth cue. Add `reach: 0.1` to let the arm adjust when the animated hand comes within 10 cm of the patch. The elbow bends first. Near full extension the wrist can turn to bring the fingertips to the fabric. The grip still requires contact within 3 cm. After contact the hand carries the patch through the rest of the motion, keeping the adjustment until release. This lets the hand pause on the fabric without tugging it.

When a patch can twist away from the fingers, give it a radius in meters.

    "grips": { "left_cuff": { "at": [0.65, 1.43, -0.08], "radius": 0.08 } }

The mark at `at` defines the center in the bind pose. The hand reaches for the nearest connected triangle in that area as the cloth moves. The hand still has to come within 3 cm of the moving fabric. It keeps the triangle it catches until it lets go. Only whole triangles count, so use a radius that covers the intended patch. A plain point keeps the exact target.

`ichor do cloths seconds=0` reports the world positions of named grips under `handles`. Compare those with `hands` from `ichor do wears 0` to time the contact for person 0.

If two edges can open, keep them separate in the mesh. To join them, give `mesh.fastenings` a list of pairs of points in the same bind coordinates as grips. A button, snap, hook or tie uses one pair. A zip uses a row of pairs in the order they close.

    "mesh": {
      "material": "Shell",
      "fastenings": [
        { "kind": "snap", "name": "neck", "pairs": [
          [[-0.008, 1.41, 0.11], [0.008, 1.41, 0.11]]
        ] },
        { "kind": "zip", "name": "pocket", "closed": false, "pairs": [
          [[0.07, 1.18, 0.13], [0.07, 1.19, 0.13]],
          [[0.10, 1.18, 0.12], [0.10, 1.19, 0.12]],
          [[0.13, 1.18, 0.11], [0.13, 1.19, 0.11]]
        ] }
      ]
    }

Fastenings start closed unless you set `closed`. For a zip you can also give a fraction from 0 to 1. The garment's pose can set `fastened: { neck: false, pocket: 0.5 }`. To close a pair, bring its two sides within 3 cm of each other. Read `thing.closed` to see how far each has closed.

### Moving clothes with an animation

Use `cloth` on an existing gesture or a clip you import. Each cue names a cloth thing in the scene. For example, with a scarf hanging from a grip called `top` and the right hand touching it at the start of the wave

    self.act("wave", { cloth: [
      { time: 0, thing: "scarf", grip: "hand", bone: "right_hand" },
      { time: 0, thing: "scarf", release: "top" },
      { time: 0.95, thing: "scarf", release: "hand" }
    ] })

Cues run in the order listed, including those at the same time. Each hand can have its own grip. The fabric can slip out if the hand moves too fast or pulls too hard.

For a new movement, export an action with the same bones as the figure. A separate FBX can carry just the animated armature.

    ichor add clip remove_coat.fbx game=games/example figure=visitor name=remove_coat does="removes a coat"

A garment that stays on follows the actor automatically. To pull one off, make it a thing so that the cloth continues moving after it leaves the wardrobe. For example, define `kinds/coat.ts` with

    import { kind } from "ichor"
    export default kind({ model: { garment: "jacket", figure: "visitor" } })

Place a thing called `coat` in the scene. For a character starting in `wear: ["tee"]`, add `wardrobe: [["tee", { kind: "coat" }]]`. Put the coat on with `self.wear([...self.wears, world.thing("coat")])`. Use the same setup for an imported mesh garment by replacing `"jacket"` with its name.

A hand can straighten a collar or tug on a sleeve while the garment is worn. Grip the fabric as the hand reaches it and release it after the adjustment. To remove the garment, open any fastenings before the hand starts pulling. A `fastened` cue changes only the named fastenings. For a coat with a button called `chest` and a zip called `front`, use `{ time: 0.1, thing: "coat", fastened: { chest: false, front: 0.5 } }` to undo the button and open the zip halfway. Follow it with `{ time: 0.3, thing: "coat", fastened: { front: false } }` to finish opening it. The changes last after the gesture ends. A fastening driven by the coat's `pose` still follows that pose.

Use `take_off` to free the garment while the hand keeps its grip.

    self.act("remove_coat", { cloth: [
      { time: 0.4, until: 0.6, thing: "coat", grip: "cuff", bone: "right_hand", at: "left_cuff", reach: 0.1 },
      { time: 0.6, thing: "coat", take_off: true },
      { time: 1.6, thing: "coat", release: "cuff" }
    ] })

The right hand tries to catch the cuff from 0.4 to 0.6 seconds. Omit `until` to let the hand try until the gesture ends or is interrupted. A successful grip can continue across gestures. At 0.6 seconds the coat leaves the body even if the hand missed. At 1.6 seconds the hand lets go. The clip supplies the body motion, so an arm still in a sleeve has to slide out of it.

For a garment without named grips, omit `at` in the gesture. The hand catches the closest part of the surface. Add `reach: 0.08` to let the hand adjust by up to 8 cm as the fabric moves. Use a named grip when it matters which fold or layer the hand catches.

Before starting another gesture, check where the fabric ended up. `cloth_at` gives the position of the mark on an imported mesh or the center of a grip region on a pattern. It uses the last measured frame, even after release. It takes a named place on a garment, or a corner, edge or pair of fabric coordinates on a flat sheet. It returns `null` before the first measurement and in `ichor try`.

For example, at the end of a pull, play the next clip only if the other cuff is still above knee height. Here the character's knees are about half a meter above their feet.

    const cuff = coat.cloth_at("right_cuff")
    if (cuff && cuff[1] > self.at[1] + 0.5) {
      self.act("pull_free", { cloth: [
        { time: 0.3, thing: "coat", grip: "hem", bone: "left_hand", at: "right_cuff", reach: 0.1 },
        { time: 1.3, thing: "coat", release: "hem" }
      ] })
    }

For a loose garment that should rest upright on a surface, use `model: { garment: "cap", figure: "ann", upright: true }` in its kind. This sets the initial orientation without attaching it to anything. Give it a solid surface to rest on. Start the pickup with the grip cues and omit `take_off`.

To put a held garment on, move it into place with the hands and use a `put_on` cue when it fits. For a cap, name two places on its rim in `mesh.grips`. Reach for them before the lift so both hands have time to settle while the cap is still worn.

    self.act("lift_cap", { cloth: [
      { time: 1.78, thing: "cap", grip: "right", at: "right_rim", reach: 0.10, bone: "right_hand" },
      { time: 1.78, thing: "cap", grip: "left", at: "left_rim", reach: 0.10, bone: "left_hand" },
      { time: 2.05, until: 2.20, thing: "cap", take_off: true, if_held: ["left", "right"] },
      { time: 4.12, until: 4.5, thing: "cap", put_on: true, if_held: ["left", "right"] }
    ] })

With `if_held`, a cue runs only if the person already holds every named grip on that item. Set `until` to allow time for a late contact. The cue runs once when both hands catch, or expires at the deadline. Without `until`, Ichor checks once. Other cues keep their times, so a later release can still free the other hand.

With `until`, the first frame in that interval where the garment fits completes `put_on`. Without it, the fit is tested once. A successful fit adds the cap to the outfit and releases both grips. If the cap is still too far away, the hands keep it. Check `self.wears` after the cue to decide whether to try again or release it.

### Writing figure.json

See the [alley figure](../../games/wardrobe_alley/assets/figures/visitor/figure.json) for a complete profile. Use the names in the FBX exactly. The reader converts the file's axes and units to meters with +Y up. The person should face +Z in the bind pose.

- `person` selects the `woman` or `man` clip library. `origin` is the point on the ground between the feet, subtracted from the converted positions. Measure `height`, `eyes` and `ball` (the ball of the foot) up from there.
- `bones` binds each animation `role` to an FBX joint by `node`. Include hips, spine, chest, upperChest, neck, head and the shoulder, upper arm, lower arm, hand, upper leg, lower leg, foot and toes on each side. Use names such as `leftUpperArm`. A link can set a `pivot` relative to the origin and a unit quaternion `turn` in x, y, z, w order to rotate the library's bind axes.
- If the armature has a separate motion bone, map it to `root`. If the skeleton starts at the pelvis, omit `root`. The engine puts the motion root at the hips, takes travel from the hips, and leaves the source rotation and skin weights on `hips`.
- When the bind pose differs from the library pose, a link can name another mapped role as its `aim`. For instance, `{ "node": "UpperArm.L", "role": "leftUpperArm", "aim": "leftLowerArm" }` aligns the upper arm with the direction from the shoulder to the elbow. Set the lower arm's aim to `leftHand` to align the forearm too. The importer uses both pivots in the bind pose and applies any explicit `turn` before aligning the direction. Import the figure's actions with the same profile.
- To choose where a hand touches cloth, put `grip` on its bone link, for example `{ "node": "Wrist.L", "role": "leftHand", "grip": [0.76, 1.41, 0.03] }`. Give the point in meters in the figure's bind pose, relative to `origin`, just like `pivot`. It follows the hand through wrist turns, including on rigs without finger tracks. Each hand can have its own point. By default the hand reaches with the index finger.
- `weights` maps extra weighted nodes to bound roles. Every joint with a nonzero weight on a visible part needs a link or a weight mapping.
- Give the clothes a surface to touch with either `solid_mesh` or the pair `solid` and `step`.

For `solid_mesh`, make a separate, closed mesh in Blender that follows the body under its clothes. Keep it simple, with enough loops around the joints to bend smoothly. Bind it to the armature, transfer the body's weights, check the outward normals, and export it with the figure. Use its object name in `figure.json`, for example `"solid_mesh": "Contact"`. Leave this object out of `hide`. It participates in contact and stays invisible. The importer joins coincident corners across materials and UV seams. Those corners must have matching weights.

For `solid`, list tapered segments. Each segment follows a `role`. Its `start` and `end` give x, y, z and radius in meters in the bind pose relative to the origin. `step` is the spacing in meters at which the engine samples the joined surface.

These fields are optional.

- Set `start_in_bind` to `true` to show the FBX bind pose until the first movement or action. Normal animation continues from then on.
- A fitted layer that stays on the character can also shape that contact surface. For example, use `"shirt": {"layer": "cloth", "contact": true}` in `materials` for a shirt beneath a removable jacket. The shirt keeps its fabric shading. Leave `contact` off removable garments.
- `hide` lists nodes to leave out, such as the original outfit. In `materials`, each key names an FBX material or a `source` on one object. Its `layer` can be `skin`, `body`, `head`, `hair`, `strands`, `eyes`, `lashes`, `mouth`, `cloth`, `garment` or `thing`. Set `color_from_opacity` to true if the exporter connected its RGBA picture to opacity alone. You can also set `two_sided`, `alpha` (`OPAQUE`, `MASK` or `BLEND`), `cutoff` and `roughness`.
- `hems` lists garments whose opening spans both legs. Give the `garment` name and the `hip` and `knee` contact points on the positive X side in the fitting pose. The other side mirrors them. `front` gives the last three control values of a cubic curve for extra room down the front, starting at zero at the hips and ending at the knee. These distances are in meters at full stride. They scale with how far the leading knee advances from the fitting pose, as a fraction of the hip-to-knee length.
- `offsets` displaces vertices of a `material` by a vector `by`. `patches` fills gaps left by hidden clothing using a named `material` on the contact surface. Its `inset` moves the patch inward, with extra depth `border` at the edges. Each of `u` and `v` gives three coefficients to multiply by x, y, z and a fourth to add to the sum.
- Both use `planes` to select a region. For each plane, the dot product of the position and `normal` must be at most `limit`. An optional `fade` softens the boundary on the inside.
- Include `source` and `license` when distributing a figure.

## glTF and VRM figures

The remaining sections describe preparing a `.glb`, `.gltf` or `.vrm` in Blender.

To begin with something that works, run this in the folder of the engine. It makes a plain body with all bones, shapes and materials:

    blender -b --python tools/blender_body.py -- body.glb body.blend

Open `body.blend`, put your own shape in the place of the plain one, and export it as below.

## The body

- **Size:** real size in meters. In Blender, one unit is one meter.
- **Place:** it stands on the ground, z = 0 in Blender, in the middle.
- **Front:** it looks at you in the front view (Numpad 1), which is along -Y. Its left arm is at +X, on the right side of your screen.
- **Pose:** a T-pose. Arms go straight out to the sides with palms down. Legs are straight, and feet are side by side and point straight ahead.
- **Apply all:** select the mesh and the armature, then *Object > Apply > All Transforms*.

If the armature has another rest pose: pose it as a T-pose, apply the armature modifier of the mesh, use *Pose > Apply > Apply Pose as Rest Pose*, and add the modifier again. Do that before you make shape keys, since Blender applies no modifier to a mesh that has them.

## The bones

Give the bones these names, and nobody has to say which is which. They are those of VRM 1.0. Where a bone begins is where the body bends.

| Needed | |
|---|---|
| `hips` | at the crotch. All others hang on it |
| `spine` | the lowest bone of the trunk |
| `head` | from the top of the neck |
| `leftUpperArm` `leftLowerArm` `leftHand` | from the shoulder joint, the elbow and the wrist |
| `leftUpperLeg` `leftLowerLeg` `leftFoot` | from the hip joint, the knee and the ankle |
| the same with `right` | |

| Better with | |
|---|---|
| `chest` `upperChest` `neck` | the trunk bends softly |
| `leftShoulder` | shoulders rise with the arms |
| `leftToes` | feet bend at the ball |
| `leftEye` | eyes look around. The bone begins in the middle of the eyeball |
| `jaw` | the mouth moves, when there is no shape `aa` |
| `leftThumbMetacarpal` `leftThumbProximal` `leftThumbDistal` | the thumb |
| `leftIndexProximal` `leftIndexIntermediate` `leftIndexDistal`, and `Middle`, `Ring`, `Little` | hands hold things |

Every corner of the mesh needs a weight. To get them, select the mesh, then the armature with Shift, and use *Object > Parent > With Automatic Weights*. Look at shoulders, hips and knees in a pose, and paint the weights better where they fold badly.

Other bones are fine, such as those of a skirt or of long hair. They move with the bone that they hang on.

## The face

Shape keys with these names let the face move: `blinkLeft`, `blinkRight`, `aa` (the mouth opens), `mouthSmileLeft` and `mouthSmileRight`. Each shows the end of that movement alone.

## The materials

Say of each material what it is. In *Material Properties > Custom Properties*, add a property `is` of the type String with one of these words:

| `is` | |
|---|---|
| `skin` | bare skin |
| `eyes` | eyeballs |
| `hair` | hair, beards and brows. A property `runs` with `u` or `v` says along which side of its texture the hair runs |
| `lashes` | eyelashes |
| `mouth` | teeth, tongue and gums |
| `nails` | nails |
| `glasses` | glasses |
| `cloth` | clothes. A property `fabric` says of what, such as `denim`, `jersey`, `wool` or `leather`. `ichor help fabric` lists them all, and `none` is for what has no threads that one could see, such as a cape of plastic. All others also need `threads` or `bolt`, see below |
| `thing` | anything else |

- Give each material a name of its own, and give skin a material of its own.
- A body that is to wear garments of the engine has no clothes of its own, and its skin is one closed surface from head to toe: the same corners go on from one part to the next, and only the eyes and the mouth are holes. `wears_garments` in the answer of `ichor add character` says whether it can, or why not. What isn't said to be skin, such as the shoes of the body, is not in the way of cloth.
- The mesh needs UVs, since the threads of cloth and the pictures lie on them. A property `threads` says how those of cloth run: `hang` is up each piece as it stands, which is right for most clothes, and `flat` is up in the picture, for UVs whose pieces all stand upright. When the UVs are to scale, `bolt` says it better: a property of the type *Float Array* with the meters of cloth that the picture is wide and high, such as 1.4 and 1.4. A third number turns the warp clockwise by so many degrees.
- Light goes through all of a material or through none of it: glasses get a *Transmission* of 1, no metal, no emission and no holes, and all else gets 0.
- Colors, roughness, metal and normal maps come from the *Principled BSDF*.

**One material for several things:** paint a second picture on the same UVs with one flat color for each thing, without soft edges, and save it as PNG beside the model. `what.json` beside `what.png` says what the colors are, and the file below names the picture as `labels`.

    {"#ff0000": {"is": "cloth", "garment": "jacket", "fabric": "wool", "threads": "hang"}, "#00ff00": {"is": "skin"}}

## The export

1. Select the mesh and the armature.
2. *File > Export > glTF 2.0*, with the format *glTF Binary (.glb)*.
3. *Include*: turn on *Selected Objects* and *Custom Properties*.
4. *Transform*: leave *+Y Up* on.
5. *Data > Mesh*: turn on *UVs* and *Normals*. *Data > Shape Keys* and *Data > Skinning* stay on.
6. Turn *Animation* off.

## The file beside it

Then run

    ichor add character body.glb game=FOLDER name=NAME

It writes `body.body.json` beside the model, with an empty field for all that the model does not say, and tells what goes into each. For a body that follows the names above, that is this:

    {
      "person": "woman",
      "about": "a woman with short gray hair",
      "source": "made by us",
      "license": "own work"
    }

- `person` is `woman`, `man` or `child`: whose movements the body gets. A child gets those of a woman, in its own size.
- `about` is a line for `ichor help figures`. It can be left out.
- `license` is one of the words in `licenses/sources.json`, such as `CC0` or `CC BY 4.0`. What you made yourself is your `own work`. What allows less than to pass it on in a game is `not to pass on`: it works at home, and `ichor pack` refuses it.

A model whose bones, shapes or materials have other names says here which is which, with `bones`, `face` and `materials`. `ichor help bodies` has an example. Fill in the fields and run the command again.

The answer names a picture of the figure in poses. Look at it: elbows and knees bend where the bones have them, and nothing is left behind.

## Movements

For an FBX, export the armature with **Bake Animation** in Blender. Include every joint in the source mapping. The first command below lists takes and node names.

    ichor add clip gestures.fbx
    ichor add clip gestures.fbx game=games/example figure=visitor name=greet clip="Armature|Greeting"

Use `figure=visitor` when the action uses the same joints as the installed FBX. Ichor takes the rest pose and roles from that figure. For an independent armature, use `bones=FILE` with its own joint map. If you omit both options, the importer reads `figure.json` next to the motion file.

An action can use just part of the skeleton. For instance, an arm motion can use this `arm.json` with no mesh or body measurements.

    {"bones":[
      {"role":"leftUpperArm", "node":"arm.L", "aim":"leftLowerArm"},
      {"role":"leftLowerArm", "node":"forearm.L", "aim":"leftHand"},
      {"role":"leftHand", "node":"hand.L"}
    ]}

    ichor add clip reach.fbx game=games/example bones=arm.json name=reach rest=0 begin=0.2

The names in `node` must match the source FBX. Unmapped parent controls still contribute to the rotations. When reusing part of a figure's joint map, keep its `aim` entries and include the joints they point at so the hand follows the same path. Omit `hips` for a rotation-only gesture. Joint maps also accept `origin`, `pivot` and `turn` as in a figure profile.

To scale hip movement to the character's legs, map `hips`, `leftToes` and `rightToes`. For a gesture exported without legs, map `hips` and give the vertical distance in meters from the toe joints to the hips in the source rest pose, for example `"hips_height": 0.92` alongside `"bones"`. With a positive `speed`, Ichor always measures from the mapped toes.

By default the importer uses each joint's bind pose where available and its saved transform otherwise. If the armature is already posed, export a rest frame and give its time in `rest=` seconds. Use `begin=` to keep that frame out of playback.

FBX actions keep the authored height. The defaults are `speed=0 loops=no height=file hangs=none`. Use `begin=` and `end=` in seconds to cut a clip. Time cloth cues from the start of the cut. For hands that swing freely, use `hangs=left`, `right` or `both`. Leave a hand that has to make contact out of this list.

For a walking cycle, give the speed of the source figure in meters per second.

    ichor add clip steps.fbx game=games/example figure=visitor name=stroll speed=1.2 loops=yes way=walks hangs=both

Use `self.stance("stroll")`. The cycle can walk in place or travel forward. The importer measures foot contacts and stride timing on both library skeletons. The engine removes net horizontal travel from a moving cycle and plays the steps in time with the character's movement.

For any format, `blend_in=` and `blend_out=` set how long a gesture takes to reach its full pose and return to idle. Give seconds of the cut clip. The times scale with `act`'s duration. When a continuous motion is split into two clips, use `blend_out=0` on the first and `blend_in=0` on the second to keep their shared pose at the join.

`ichor add clip` takes the animation of a person in a `.glb`, `.gltf` or `.vrm` file, with the bones named as above or in the same kind of file beside it. Turn *Animation* on for that export. A custom property `does`, `speed`, `loops`, `way`, `height`, `stands`, `hangs`, `blend_in` or `blend_out` of an action says that about the clip, and otherwise the command does:

    ichor add clip wave.glb game=FOLDER name=hello does="waves with both hands" speed=0 loops=no hangs=both
