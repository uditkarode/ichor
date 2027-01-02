# How to make a body in Blender

Use `ichor check body FILE` to check a person before adding them to a game.

## Skinned FBX figures

The engine reads FBX directly, including embedded pictures. Keep external pictures under the model's folder at their original relative paths. A prop only needs the model and its pictures. To use the human animation library and wear clothes, put a `figure.json` beside the skinned model. Keep one figure per folder.

For a playable figure, Ichor fits clothes and skin in the FBX bind pose. Use that same pose for contact geometry, grips and fastenings. You can save the scene with the armature posed. When you load the FBX as a static model, Ichor uses the saved pose and the material settings from `figure.json`. The entire original outfit stays visible. A dedicated `solid_mesh` stays hidden.

    ichor check body visitor.fbx
    ichor add character visitor.fbx game=games/example name=visitor

The second command copies the FBX, the profile and the pictures it uses into `assets/figures/visitor/` in the game. You can also put them there yourself, with the model named `visitor.fbx`. Set `Role.figure` to `"visitor"` and declare the available garments in `Role.wardrobe`.

### Wearing clothes from the FBX

Run `ichor check clothes visitor.fbx` to list the skinned object names and the connected surfaces of each material. Each material's piece numbers start at zero. The bounds are in meters. The command reads the FBX without changing it or requiring a profile.

Set the clothing material's `layer` to `"garment"` in `figure.json` and leave it out of `hide`. This reserves its geometry for the wardrobe. Static models still show all the original clothes. A shirt painted on skin has no independent surface to simulate.

When separate Blender objects share a material, name the garment's use of it in the figure profile. For example, a body and a coat can both use the same texture atlas.

    "materials": {
      "Atlas": { "layer": "skin" },
      "Shell": { "source": { "node": "Coat", "material": "Atlas" }, "layer": "garment" }
    }

Use `"mesh": { "material": "Shell" }` in the garment. Only the faces of `Coat` using `Atlas` belong to `Shell`. The original material and the new name each take their own settings. Use a unique object name from `ichor check clothes` and a new name for each such assignment.

For example, put this file in `assets/clothes/tee/tee.garment.json` and add `"tee"` to the character’s `wardrobe.garments`. Use the material name and piece numbers reported for your model.

    {
      "ichor": "garment 1", "title": "T-shirt", "source": "Example", "license": "CC0",
      "order": 20, "fabric": "jersey", "mesh": { "material": "Outfit", "pieces": [2] }
    }

Omit `pieces` to use the whole material. List attached details such as buttons in `mesh.trim`, for example `"trim": [1]`. They follow the fabric without adding simulation points. Each piece can belong to only one of the two lists. Use a separate garment file for each item in a shared material.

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

### Characters and clothing in a native game

Add the figure to a place in `game()` and keep the returned actor ID in the game's state. The player uses `ichor.game.PLAYER`. For a visible player set `p.filling.player` and supply `p.filling.player_wardrobe`.

```blood
fn visitor(mut p: ichor.game.Place) -> u64 {
    p.actor(ichor.game.Role {
        name: "guest", kind: "visitor", figure: "visitor", at: [1.0, 0.0, -2.0], heading: 0.0
        wardrobe: ichor.game.Wardrobe { garments: ["tee"] }
    })
}
```

Call `w.wear(who, [ichor.game.Wear { garment: "tee" }])` from `start` or when changing the outfit. Order items from the skin outward. Set `dye`, `tucked` or `closed` for individual garments as needed. `Wardrobe.outfits` declares combinations the engine can fit in advance. Read the current pose with `w.actor(who)` and move a character using `w.pose(who, pose)`. A pose includes position, heading, movement speed and stance flags.

Use `ichor add clip gestures.fbx figure=visitor name=greet` to import a movement. During the gesture, submit `w.act(ichor.game.Move { who, name: "greet", since: elapsed, seconds: duration })` each tick. Times are in seconds. The game controls when to start and stop the motion.

For a removable item, add an `ichor.game.Weave` to `p.cloths` with its model name, garment and figure. Place a thing of that model, include its kind in the wardrobe and supply `thing: .Some(id)` on `Wear`. Removing it from the outfit lets the loose sheet continue moving. `w.stage.cloth_of(id)` maps the thing to its sheet in `w.stage.cloths`. See [cloths.blood](../pkg/game/cloths.blood) for poses, fastening values, ray contact and fit queries.

To coordinate a reach with a gesture, add a grip once at the desired time and remove it on release.

```blood
fn catch_cuff(mut w: ichor.game.World, coat: u64, who: u64) {
    w.stage.cloth_grips.push(ichor.game.ClothGrip {
        id: 7, cloth: coat, place: "left_cuff", person: .Some(who), bone: "right_hand", reach: 0.1
    })
}

fn release_cuff(mut w: ichor.game.World) {
    w.stage.cloth_grips.retain({ g => g.id != 7 })
}
```

The grip ID is unique among active holds. The `cloth` field takes the thing index. Use `w.stage.cloth_grasps` to check whether the hand has caught the sheet and `cloth_slips` for grips pulled loose. Consume slip IDs before reusing them. The GPU supplies measurements after drawing. `Cloth.now` is empty before readback and in a simulation without graphics. `GarmentPlace.at(cloth)` gives the world-space position of a named grip from that measurement.

### Writing figure.json

Use the names in the FBX exactly. The reader converts the file's axes and units to meters with +Y up. The person should face +Z in the bind pose.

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
- `source` and `license` are optional credits in the FBX profile.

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
| `cloth` | clothes. A property `fabric` says of what, such as `denim`, `jersey`, `wool` or `leather`. `ichor help patterns` lists them, and `none` is for what has no threads that one could see, such as a cape of plastic. All others also need `threads` or `bolt`, see below |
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
      "about": "a woman with short gray hair"
    }

- `person` is `woman`, `man` or `child`: whose movements the body gets. A child gets those of a woman, in its own size.
- `about` is a line for `ichor help figures`. It can be left out.
- `source` and `license` are optional credits. You can supply any text.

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

Submit `w.act(ichor.game.Move { who, name: "stance.stroll" })` while using the cycle. The cycle can walk in place or travel forward. The importer measures foot contacts and stride timing on both library skeletons. The engine removes net horizontal travel from a moving cycle and plays the steps in time with the character's movement.

For any format, `blend_in=` and `blend_out=` set how long a gesture takes to reach its full pose and return to idle. Give seconds of the cut clip. The times scale with `act`'s duration. When a continuous motion is split into two clips, use `blend_out=0` on the first and `blend_in=0` on the second to keep their shared pose at the join.

`ichor add clip` takes the animation of a person in a `.glb`, `.gltf` or `.vrm` file, with the bones named as above or in the same kind of file beside it. Turn *Animation* on for that export. A custom property `does`, `speed`, `loops`, `way`, `height`, `stands`, `hangs`, `blend_in` or `blend_out` of an action says that about the clip, and otherwise the command does:

    ichor add clip wave.glb game=FOLDER name=hello does="waves with both hands" speed=0 loops=no hangs=both
