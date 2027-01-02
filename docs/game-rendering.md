# Rendering a game

Declare `ichor.game.Rendering` in your [native game](../pkg/game/README.md). The game supplies typed parameters, camera views and pipelines. The GPU runs Slang or Metal. Omit the `rendering` field to use the engine defaults. See [Headlong](../games/headlong/game.blood) for a working custom raster pipeline.

## A small example

Set `rendering: style()` in `ichor.game.Game<State>`. The two backends below use the same passes.

```blood
fn style() -> ichor.game.Rendering {
    let pipeline = ichor.game.Pipeline {
        passes: [ichor.game.Pass {
            name: "finish", shader: "finish", inputs: ["color", "depth"], display: true
        }]
    }
    ichor.game.Rendering {
        parameters: [("amount", 0.7)]
        raster: pipeline.clone(), traced: move pipeline
    }
}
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

Set `w.stage.shader_values[0] = 0.25` to change `amount` without recompiling. The first entries follow the declaration order. Declare up to 64 finite values. Names begin with a letter and use ASCII letters, digits and underscores.

Use `w.stage.film` for the main camera. Set `directed` to true, then set `eye`, `yaw`, `pitch`, `roll` and `fov_y`. Angles are in radians. Zero yaw faces north, along −Z. `film.project(point, width, height)` returns an optional screen position, and `film.ray(point, width, height)` returns a unit direction from the camera. Use the same dimensions for drawing and input. Reset `directed` to false to hand camera positioning back to the player.

## Meshes and instances

Define procedural geometry with `ichor.scene.Shape.Triangles`. Each triangle uses three indices. Provide normals and UVs for every vertex. Duplicate vertices at hard edges and UV seams.

```blood
fn panel() -> ichor.game.Model {
    let vertices: Vec<math.Vec3> = [
        math.Vec3.new(-1.0, 0.0, 0.0), math.Vec3.new(1.0, 0.0, 0.0)
        math.Vec3.new(1.0, 2.0, 0.0), math.Vec3.new(-1.0, 2.0, 0.0)
    ]
    let uv: Vec<math.Vec2> = [math.Vec2.Y, math.Vec2.ONE, math.Vec2.X, math.Vec2.ZERO]
    let shape = ichor.scene.Shape.Triangles(move vertices, [math.Vec3.Z for _ in 0..4], move uv, [0, 1, 2, 2, 3, 0])
    ichor.game.Model {
        name: "panel", size: .Some(math.Vec3.new(2.0, 2.0, 0.1)), made_of: "wood"
        parts: [ichor.scene.ModelPart { shape: move shape, finish: ichor.scene.Finish.read("#dfc799") }]
    }
}
```

Register the model with `p.define(panel(), true)` when building a place. The second argument enables instancing. For a library model add its name to `p.filling.copied`. To change geometry at run time set `dynamic: true` on a single-piece model. Call `w.deform("panel", points, normals)` with its original vertex count and one normal per point. Keep vertices within the original bounds. All uses share the changed mesh. Topology, UVs and collision stay fixed.

```blood
fn panels(mut w: ichor.game.World) {
    let b = w.batch("panel", 0, true)
    b.instance(math.Vec3.new(-2.0, 0.0, -5.0), ichor.game.rotation(0.52),
        math.Vec3.new(1.0, 2.0, 1.0), ichor.game.Appearance { tag: 7 })
    b.instance(math.Vec3.new(2.0, 0.0, -5.0), math.Quat.IDENTITY,
        math.Vec3.ONE, ichor.game.Appearance { data: [0.1, 0.6, 0.9, 1.0], layers: 2 })
    w.show(move b)
}
```

Batches persist by model name and numeric group until replaced. An empty batch clears a group. `w.batch` recycles its storage. For compact uniform-scale instances use `b.add(at, turn, scale)`. Visual instances have no separate physics bodies.

## Transforms and shader data

Use `w.put` for an individual thing’s position and rotation. `ichor.game.rotation(yaw, pitch, roll)` takes radians. `w.appearance(thing, scale, style)` changes its visual scale and supplies `ichor.game.Appearance`. The physics body retains its declared size. Both `appearance` and `instance` support `tag`, `layers` and `data`. Tags and layers are unsigned 24-bit integers. The defaults are tag zero, layer mask one and four zero floats. In a shader use `game_tag(F, instance)` and `game_data(F, instance)`. In an image pass request `instance` and get the index with `instance_at(F, uv)`. Sky returns zero for both helpers.

## Camera textures

Declare up to four views. This camera looks back along positive Z and updates every second frame.

```blood
fn monitor() -> ichor.game.Rendering {
    ichor.game.Rendering {
        captures: [ichor.game.Capture {
            name: "rear", width: 512, height: 256, eye: math.Vec3.Y, yaw: 180.0
            every: 2, mask: 1, clip: [0.0, 0.0, 1.0, 0.0]
        }]
        raster: ichor.game.Pipeline { material: "monitor" }
    }
}
```

Assign the display surface `ichor.game.Appearance { tag: 7, layers: 2 }`. In `shaders/monitor.h` sample the texture using its UVs.

```cpp
void game_material(FRAME, uint instance, uint material, float3 p, float2 uv,
                   INOUT(float3) normal, INOUT(float3) diffuse,
                   INOUT(float3) specular, INOUT(float) roughness) {
    if (game_tag(F, instance) == 7u)
        diffuse = tex_clamp(F.capture_rear, uv).rgb;
}
```

The sample is linear RGBA16F before display processing. Image passes can also read `F.capture_rear` directly. The capture values follow the declared parameters in `w.stage.shader_values`. Each camera uses seven consecutive floats in the order eye X, Y, Z, yaw, pitch, roll and vertical field of view. Capture angles use degrees with positive pitch pointing down. For a mirror, the game supplies the reflected camera and matching UVs.

The mask selects objects with at least one matching layer bit. The default includes all layers. The optional clip plane keeps points where `dot(plane.xyz, point) + plane.w >= 0`. Each dimension can be 1 to 4096 pixels. Start small and increase `every` to reduce work.

Captures omit the interface and image passes. Capture samplers read black inside a capture to avoid feedback. Raster uses forward lighting with the main shadow map. Tracing uses a single primary ray with direct sunlight, sky and emission, skipping glass and up to 32 excluded hits. It omits indirect lighting and denoising.

## Shader files

Use the file stem as the shader name. Vulkan looks for `finish.slang` and Metal looks for `finish.metal`. Both fall back to `finish.h`. You can use one shared file, supply a different implementation for each backend, or support just one backend. Include helpers from the same directory with `#include "common.h"`. Use include guards when multiple hooks include the same helper.

These shaders have the same trust as engine shaders. Run only games whose native code you trust. The engine supplies the platform header, the `Frame` declaration and the entry point. `FRAME` declares the argument named `F`. Shared code uses `float2`, `float3`, `float4`, `mix` and the texture helpers below. Native language features remain available in the backend files.

## Inputs and passes

The `passes` list describes dependencies. An input names a built-in, a PNG texture, another pass, or the previous output of a pass. Declare exactly one `display: true` when using passes. The renderer works backwards from that output and schedules producers before consumers. It rejects cycles within a frame and unused passes. All passes run before the interface and frame interpolation.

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

Map a texture with `textures: [("palette", "ramp.png")]` on the rendering definition. Put the PNG in `assets/`. Declare `"palette"` as an input to read `F.in_palette`. Scene hooks can access the same texture as `F.asset_palette`. The engine reuses its uploaded game pictures.

The `raster` and `traced` fields are independent `ichor.game.Pipeline` values. Use tracing for passes that need normals or motion. An empty pipeline uses the engine defaults for that mode. Parameters, captures and texture names are shared.

## Compute and history

```blood
fn history() -> ichor.game.Pipeline {
    ichor.game.Pipeline {
        passes: [
            ichor.game.Pass { name: "signal", shader: "signal", inputs: ["color"], scale: 0.5, compute: true }
            ichor.game.Pass { name: "finish", shader: "finish", inputs: ["signal", "previous_signal"], display: true }
        ]
    }
}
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

Use `raster: ichor.game.Pipeline { surface: "ink" }` for a game that supplies its own surface colors. `game_surface` returns linear RGB before the main camera's display processing. It receives a normalized, camera-facing geometric vertex normal and the base color with its texture and brightness. It also runs for camera textures, where `F.capture_view != 0u`. Instance tags, clipping, cutout alpha, material blend opacity, depth, picking, the sky and post-processing still work.

This choice applies to the whole raster plan. It skips the engine's surface lighting, shadow passes, normal and specular textures, emission, glass and water shading, and fog. Omit `material` and `lighting` in that plan. Use those hooks instead when combining custom code with built-in lighting.

`raster.vertex` changes world-space vertex positions for raster drawing and shadows. Stay within the original bounds. Culling, collision, normals and ray tracing still use the original geometry. A vertex hook refreshes fixed shadows each frame.

## Checking a game

`ichor try` runs Blood tests and checks the graph, file references and includes. The native compiler runs when opening the renderer. `ichor serve` reloads shader changes. Use `ichor do shot` to see the result. Game passes appear as `game/NAME` in the timed steps. `ichor pack` includes the plan and shader sources. Vulkan packages also compile the required shader variants. A Metal package still needs Apple hardware to compile and run its shaders.
