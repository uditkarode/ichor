# Rendering a game

A game can change how surfaces are shaded and run GPU passes over the picture before the interface. TypeScript describes the passes and changes numbers as the game runs. The GPU executes native Slang or Metal. Games that leave out `rendering` use the usual renderer.

## A small example

In `game.ts`, give `game` a `rendering` field. A larger game can put the same definition in `rendering.ts` and import it.

```ts
import { game, rendering } from "ichor"

const style = rendering({
  parameters: { amount: 0.7 },
  passes: [
    { name: "finish", shader: "finish", inputs: ["color", "depth"], output: "display" }
  ]
})

export default game({ title: "Home", first: "home", rendering: style })
```

Create `shaders/finish.h` in the game. This example fades distant objects toward a tint.

```cpp
float4 paint(FRAME, float2 uv) {
    float3 c = tex_clamp(F.in_color, uv).rgb;
    float distance_fade = smoothstep(3.0f, 30.0f, depth_at(F, uv));
    float3 tint = float3(0.35f, 0.55f, 0.74f);
    return float4(mix(c, tint, distance_fade * F.param_amount), 1.0f);
}
```

A rule can call `world.render.set("amount", 0.25)`. Changes apply on the next picture, survive a snapshot restore, and require no shader compilation. Declare up to 64 finite float values. All names start with a letter and use ASCII letters, digits and underscores.

The game can also drive a perspective camera with `world.camera.frame({ eye: [0, 2, 5], turn: 0, down: 10, roll: 2, fov: 55 })`. The angles and vertical field of view are in degrees. Zero turn faces north. Pass `null` to release the camera. Pointer rays and screen projections follow the roll.

`world.camera.project([x, y, z])` returns layout pixels from the top left or `null` outside the frame. `world.camera.ray(x, y)` returns a world-space origin `from` and a unit direction `way`. Use the same coordinates as `world.uiSize`. Both use the camera before shake.

## Meshes and instances

An asset can generate triangles in TypeScript. For example, put this in `assets/panel.ts`.

```ts
import { mesh, model } from "ichor"

export default model({
  size: [2, 2, 0.1], made_of: "wood",
  parts: [mesh({
    positions: [[-1,0,0], [1,0,0], [1,2,0], [-1,2,0]],
    indices: [0,1,2, 2,3,0],
    uvs: [[0,1], [1,1], [1,0], [0,0]],
    material: "#dfc799", dynamic: true
  })]
})
```

Each group of three indices defines a triangle. Omit `normals` to average the face normals at shared vertices. Duplicate vertices at hard edges or UV seams. Supply the appearance through the usual material and texture system. For example, a road generator supplies the road shape, UVs and an asphalt material.

Static meshes can share a model with other parts. A dynamic mesh occupies its own model. Call `world.render.updateMesh("panel", [[-1,0,0], [1,0,0], [0.8,2,0], [-0.8,2,0]])` to change positions across all uses of the model. The optional third argument gives new normals. Keep vertices inside the original bounds. Indices, UVs, collision and the vertex count stay fixed.

For many copies, declare `shows: ["panel"]` on a kind and call this in a rule.

```ts
self.show(copies([
  { at: [-2,0,-5], rotation: [0,30,0], scale: [1,2,1], renderTag: 7 },
  { at: [2,0,-5], shaderData: [0.1,0.6,0.9,1], layers: 2 }
]), { model: "panel" })
```

Import `copies` from `"ichor"`. A new batch replaces the previous batch for that model. An empty batch clears it. `copies(list, previousBatch)` can reuse a buffer of the same length. Each copy is visual and has no separate physics body.

## Transforms and shader data

A kind can return `{ parent: "stand", local: [0,1,0], rotation: [10,20,0], pivot: [0,0,0], scale: 0.5 }` from `pose`. The parent supplies the origin and axes. Without a parent the placement supplies them. Angles are in degrees, given as X, Y, Z and composed in YXZ order. Local negative Z points forward. `thing.toWorld(point)` and `thing.toLocal(point)` convert between spaces. Scale affects the drawing and child transforms. The physics body retains its declared size.

Both a pose and a copy accept `renderTag`, `layers` and `shaderData`. Tags and layers are unsigned 24-bit integers. The defaults are tag zero, layer mask one, and four zero floats. In a shader use `game_tag(F, instance)` and `game_data(F, instance)`. In an image pass request the `instance` input and get the index with `instance_at(F, uv)`. Sky returns zero for both helpers.

## Camera textures

Declare up to four views in the rendering definition. This camera looks back along positive Z and updates every second frame.

```ts
const style = rendering({
  captures: {
    rear: { size: [512,256], eye: [0,1,0], turn: 180, down: 0, fov: 60,
            every: 2, mask: 1, clip: [0,0,1,0] }
  },
  material: "monitor"
})
```

Tag a display surface with `pose: () => ({ renderTag: 7, layers: 2 })`. In `shaders/monitor.h` sample the texture using its UVs.

```cpp
void game_material(FRAME, uint instance, uint material, float3 p, float2 uv,
                   INOUT(float3) normal, INOUT(float3) diffuse,
                   INOUT(float3) specular, INOUT(float) roughness) {
    if (game_tag(F, instance) == 7u)
        diffuse = tex_clamp(F.capture_rear, uv).rgb;
}
```

The sample is linear RGBA16F before display processing. Image passes can also read `F.capture_rear` directly. Use `world.render.camera("rear", { eye, turn, down, fov })` to move the view or pass `null` to restore its initial pose. For a mirror, the game supplies the reflected camera and matching UVs.

The mask selects objects with at least one matching layer bit. The default includes all layers. The optional clip plane keeps points where `dot(plane.xyz, point) + plane.w >= 0`. Each dimension can be 1 to 4096 pixels. Start small and increase `every` to reduce work.

Captures omit the interface and image passes. Capture samplers read black inside a capture to avoid feedback. Raster uses forward lighting with the main shadow map. Tracing uses a single primary ray with direct sunlight, sky and emission, skipping glass and up to 32 excluded hits. It omits indirect lighting and denoising.

## Shader files

Use the file stem as the shader name. Vulkan looks for `finish.slang` and Metal looks for `finish.metal`. Both fall back to `finish.h`. You can use one shared file, supply a different implementation for each backend, or support just one backend. Include helpers from the same directory with `#include "common.h"`. Use include guards when multiple hooks include the same helper.

These shaders have the same trust as engine shaders. Run only games whose native code you trust. The engine supplies the platform header, the `Frame` declaration and the entry point. `FRAME` declares the argument named `F`. Shared code uses `float2`, `float3`, `float4`, `mix` and the texture helpers below. Native language features remain available in the backend files.

## Inputs and passes

The `passes` list describes dependencies. An input names a built-in, a PNG texture, another pass, or the previous output of a pass. Declare exactly one `output: "display"` when using passes. The renderer works backwards from that output and schedules producers before consumers. It rejects cycles within a frame and unused passes. All passes run before the interface and frame interpolation.

| Input | Access in an image pass |
| --- | --- |
| `color` | `tex_clamp(F.in_color, uv)` samples the finished display color before game passes and UI. |
| `depth` | `depth_at(F, uv)` gives distance along the camera axis in meters. |
| `world` | `world_at(F, uv)` reconstructs a world position from depth. The sky has no surface. |
| `instance`, `material` | `instance_at(F, uv)` and `material_at(F, uv)` return unsigned scene indices. Sky returns `0xffffffffu`. Indices can change on scene reload. |
| `normal` | `tex_clamp(F.in_normal, uv).xyz` gives the world-space shading normal used for reconstruction. Tracing only. |
| `motion` | `F.in_motion` holds the renderer's motion guide in UV units. Tracing only. |
| `albedo` | `F.in_albedo` holds the diffuse reconstruction guide, including transmission. Tracing only. |
| `hdr` | `F.in_hdr` is the reconstructed linear picture before lens and display effects. Tracing only. |

Use `tex_clamp(F.in_name, uv)` for a filtered sample, `tex_read(F.in_name, pixel)` for an integer texel, and `tex_size(F.in_name)` for its dimensions. UV runs from the top left to the bottom right. `F.size` is the output size, `F.scene_size` the resolution used for visibility, and `F.time` the renderer clock in seconds. `F.eye` and `normalize(camera_ray(F, uv))` give the ray origin and direction. The position reconstruction uses the camera axes without subpixel jitter.

Map a texture with `textures: { palette: "ramp.png" }` on the rendering definition. Put the PNG in `assets/`. Declare `"palette"` as an input to read `F.in_palette`. Scene hooks can access the same texture as `F.asset_palette`. The engine reuses its uploaded game pictures.

A plan can replace the shared hooks and passes for just one rendering mode. For example, set `raster: { passes: [...] }` for a depth-based effect and `traced: { passes: [...] }` for one that also needs normals. An empty replacement uses the engine defaults for that mode. Parameters and texture names are shared.

## Compute and history

```ts
const style = rendering({
  passes: [
    { name: "signal", shader: "signal", inputs: ["color"], scale: 0.5, compute: true },
    { name: "finish", shader: "finish", inputs: ["signal", "previous_signal"], output: "display" }
  ]
})
```

In `shaders/signal.h` a compute pass writes its output directly. The engine dispatches an 8 by 8 grid of threads per group and calls the function only for pixels within the target. Use separate passes for operations that require results from other groups.

```cpp
void compute(FRAME, uint2 px) {
    float2 uv = (float2(px) + 0.5f) / F.size;
    tex_write(F.target, px, tex_clamp(F.in_color, uv));
}
```

In `shaders/finish.h`, check `F.history_valid` before any previous-frame read. History starts invalid and resets on cuts, renderer resets, resize and graph replacement.

```cpp
float4 paint(FRAME, float2 uv) {
    float4 now = tex_clamp(F.in_signal, uv);
    if (F.history_valid == 0u) return now;
    return mix(now, tex_clamp(F.in_previous_signal, uv), 0.3f);
}
```

A compute pass can also request `words: 256` to write 256 unsigned 32-bit values with `F.words[i]`. A consumer of `signal` then reads `F.words_signal[i]`. A consumer of `previous_signal` reads `F.words_previous_signal[i]`. Initialize every element you read and keep indices in range. Scratch memory has no defined initial contents.

Intermediate images use RGBA16F. Scale is a fraction of display width and height up to 1. The final display is full resolution. The planner reuses compatible storage after the last reader. History uses two slots. A final raster pass that reads `color` can write directly to the display. Ichor supplies a separate full-resolution color input. Passes that need history or buffer storage keep their own outputs and use a final copy.

## Scene hooks

Each optional field names a shader file stem. Several fields can use the same file. Only define the functions you select. Hooks share `F.time`, `F.param_name`, `F.camera_position` and `F.sun_direction`. Other engine frame fields are internal and can change.

```cpp
// material
void game_material(FRAME, uint instance, uint material, float3 p, float2 uv,
                   INOUT(float3) normal, INOUT(float3) diffuse,
                   INOUT(float3) specular, INOUT(float) roughness) {
    roughness = max(roughness, 0.4f);
}

// lighting
float3 game_lighting(FRAME, float3 p, float3 normal, float3 view, float3 lit) {
    return lit;
}

// environment
float3 game_environment(FRAME, float3 direction, float3 sky) {
    return sky;
}

// raster.surface
float3 game_surface(FRAME, uint instance, uint material, float3 p, float2 uv,
                    float3 normal, float3 base) {
    return base;
}

// raster.vertex
float3 game_vertex(FRAME, uint instance, uint material, uint vertex, float3 p) {
    return p;
}
```

`material` runs after material textures and before lighting. Keep normals normalized and roughness positive. `lighting` gets combined light. Raster calls it during forward shading before emission and fog. Tracing calls it after reconstruction and lens filtering, before rain, bloom blending and tone mapping. The traced guides describe the front surface. The hook has no per-lamp shadow or visibility guarantee. `environment` affects the visible sky. It leaves the illumination used by the light solver intact.

Use `raster: { surface: "ink" }` for a game that supplies its own surface colors. `game_surface` returns linear RGB before the main camera's display processing. It receives a normalized, camera-facing geometric vertex normal and the base color with its texture and brightness. It also runs for camera textures, where `F.capture_view != 0u`. Instance tags, clipping, cutout alpha, material blend opacity, depth, picking, the sky and post-processing still work.

This choice applies to the whole raster plan. It skips the engine's surface lighting, shadow passes, normal and specular textures, emission, glass and water shading, and fog. Omit `material` and `lighting` in that plan. Use those hooks instead when combining custom code with built-in lighting.

`raster.vertex` changes world-space vertex positions for raster drawing and shadows. Stay within the original bounds. Culling, collision, normals and ray tracing still use the original geometry. A vertex hook refreshes fixed shadows each frame.

## Checking a game

`ichor try` checks the TypeScript, graph, file references and includes. The native compiler runs when opening the renderer. `ichor serve` reloads shader changes. Use `ichor do shot` to see the result. Game passes appear as `game/NAME` in the timed steps. `ichor pack` includes the plan and shader sources. Vulkan packages also compile the required shader variants. A Metal package still needs Apple hardware to compile and run its shaders.
