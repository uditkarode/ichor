// No ray-query types or instructions in this module, even on a capable card.
#define RASTER
#include "slang/platform.h"
#undef ACCEL
#define ACCEL uint2
#include "core/types.h"
#include "core/sheets.h"
#include "frame"
#include "core/math.h"
#include "core/wear.h"
#include "core/leaf.h"
#include "core/hair.h"
#include "core/fabrics.h"
#include "core/cloth.h"
#include "core/brdf.h"
#include "core/sky.h"
#include "core/clouds.h"
#include "core/fine.h"
#include "core/holes.h"
#include "core/rain.h"
#include "core/land.h"
#include "core/water.h"
#include "core/scene.h"
#include "core/camera.h"
#include "passes/lights.h"
#include "passes/figures.h"
#include "passes/wind.h"
#include "passes/interface.h"

// Pick a short list once a frame, including moving lamps and flashlights.
// LampSpot.way holds the lamp index in this renderer.
#define RASTER_LIGHTS 32
KERNEL_LINE(raster_lamps) {
    float scores[RASTER_LIGHTS];
    uint ids[RASTER_LIGHTS];
    uint count = 0u;
    for (uint i = 0u; i < F.lamps_near; ++i) {
        Lamp l = F.lamps[i];
        float3 delta = F.lights[l.light].p + l.middle - F.camera_position;
        float weight = dot(delta, F.camera_forward) < -l.radius ? 0.15f : 1.0f;
        float score = weight * l.power * luminance(lamp_power(F, l.flags)) / (1.0f + dot(delta, delta));
        uint k = count;
        if (count == RASTER_LIGHTS) {
            if (scores[count - 1u] >= score) continue;
            --k;
        } else ++count;
        while (k > 0u) {
            if (scores[k - 1u] >= score) break;
            ids[k] = ids[k - 1u];
            scores[k] = scores[k - 1u];
            --k;
        }
        ids[k] = i;
        scores[k] = score;
    }
    for (uint i = 0u; i < count; ++i) {
        Lamp l = F.lamps[ids[i]];
        Light a = F.lights[l.light];
        LampSpot spot;
        spot.at = a.p + l.middle;
        spot.radius = max(0.07f, l.radius);
        spot.strength = l.power * (l.closed != 0u ? 0.25f : 0.7f) / max(luminance(a.radiance), 1e-6f);
        spot.way = ids[i];
        F.lamp_spots[i] = spot;
    }
}

// Clustered forward lighting. Bound each tile in view space, from one
// depth slice to the next. The final slice extends to infinity. Keep the
// strongest twelve overlapping lights, so distant lamps do not fill the
// budget of a nearby surface. Glass uses the same lists as opaque surfaces.
#define TILE_COLUMNS 32u
#define TILE_ROWS 16u
#define TILE_SLICES 12u
#define LIGHT_REACH 30.0f
KERNEL(cluster_lamps) {
    uint slice = px.y / TILE_ROWS;
    float2 tile = float2(px.x, px.y % TILE_ROWS);
    float2 scale = float2(length(F.camera_right),length(F.camera_up));
    float2 low = (tile * 2.0f / float2(TILE_COLUMNS,TILE_ROWS) - 1.0f) * scale;
    float2 high = ((tile+1.0f) * 2.0f / float2(TILE_COLUMNS,TILE_ROWS) - 1.0f) * scale;
    float nearZ = slice == 0u ? 0.0f : exp2(float(slice)-2.0f);
    float farZ = slice == TILE_SLICES-1u ? 1e9f : exp2(float(slice)-1.0f);
    float3 minimum = float3(min(low*nearZ,low*farZ), nearZ);
    float3 maximum = float3(max(high*nearZ,high*farZ), farZ);
    uint mask = 0u, count = 0u;
    for (uint k = 0u; k < min(F.lamps_near, uint(RASTER_LIGHTS)); ++k) {
        LampSpot spot = F.lamp_spots[k];
        Lamp lamp = F.lamps[spot.way];
        if (spot.strength <= 0.0f || !any(lamp_power(F,lamp.flags) > 0.0f)) continue;
        float3 d = spot.at - F.camera_position;
        float3 point = float3(dot(d,F.camera_right)/scale.x,-dot(d,F.camera_up)/scale.y,dot(d,F.camera_forward));
        float3 gap = point - clamp(point,minimum,maximum);
        if (dot(gap,gap) > sq(LIGHT_REACH + 0.001f)) continue;
        mask |= 1u << k;
        if (++count == 12u) break;
    }
    F.light_tiles[px.x + px.y * TILE_COLUMNS] = mask;
}

uint cluster_mask(FRAME, float2 pixel, float z) {
    if (F.lamps_near == 0u) return 0u;
    uint slice = uint(clamp(floor(log2(max(z,0.25f))) + 2.0f,0.0f,float(TILE_SLICES-1u)));
    uint2 tile = min(uint2(pixel / F.size * float2(TILE_COLUMNS,TILE_ROWS)), uint2(TILE_COLUMNS-1u,TILE_ROWS-1u));
    return F.light_tiles[tile.x + (tile.y + slice * TILE_ROWS) * TILE_COLUMNS];
}

// An orthographic light camera, snapped to texels to keep shadows steady.
float3 shadow_position(FRAME, float3 p, bool fixed) {
    float3 light = F.sun_direction;
    float3 x = normalize(cross(light, abs(light.y) < 0.99f ? float3(0,1,0) : float3(1,0,0)));
    float3 y = cross(light, x);
    float side = tex_size(F.cloud_shadow).x;
    float2 origin = F.shadow_origin.xy;
    if (!fixed) origin += F.shadow_crop - 0.25f * side;
    float2 xy = float2(dot(p,x), dot(p,y)) / 20.0f - origin * (2.0f / side);
    return float3(fixed ? xy * (2.0f/3.0f) : xy, 0.5f - (dot(p, light) - F.shadow_origin.z) / 160.0f);
}

#include "slang/visibility.h"

// The two sets of indexed draw commands are followed by two lists of
// instance offsets. All meshes of a model share the same surviving copies.
// Only the first count supplies a slot. The other counts follow it.
void list_copy(FRAME, uint command, uint list, uint parts, uint index) {
    uint slot = atomic_add(F.copy_words[command + 1u], 1u);
    for (uint i = 1u; i < parts; ++i) atomic_add(F.copy_words[command + i * 5u + 1u], 1u);
    F.copy_words[list + slot] = index * parts;
}

bool visible_copy(FRAME, uint* head, float3 p, float radius, uint index, uint count) {
    float3 d = p - F.camera_position;
    float z = dot(d, F.camera_forward);
    float3 right = F.camera_right, up = F.camera_up;
    float x = dot(right, right), y = dot(up, up);
    bool camera = z + radius > F.near
        && abs(dot(d, right)) <= z * x + radius * sqrt(x * (1.0f + x))
        && abs(dot(d, up)) <= z * y + radius * sqrt(y * (1.0f + y));
    bool shadow = false;
#ifndef GAME_SURFACE
    float3 q = shadow_position(F, p, false);
    shadow = max(abs(q.x), abs(q.y)) <= 1.0f + radius / 20.0f && abs(q.z - 0.5f) <= 0.5f + radius / 160.0f;
#endif
    uint parts = head[1], command = head[9], list = command + 10u * parts;
    if (F.occlusion != 0u) F.copy_words[list + 2u * count + index] = camera ? asuint(radius) : 0u;
    else if (camera) list_copy(F, command, list, parts, index);
    if (shadow) list_copy(F, command + 5u * parts, list + count, parts, index);
    return camera || shadow;
}

#include "passes/copies.h"

KERNEL_LINE(test_copies) {
    uint* head = F.copy_words + push.a;
    uint parts = head[1], command = head[9], list = command + 10u * parts;
    float r = asfloat(F.copy_words[list + 2u * constants.width + px.x]);
    if (r == 0.0f) return;
    uint* own = head + FLOCK_WORDS + px.x * head[11];
    Bounds b;
    b.center = asfloat(uint3(own[0],own[1],own[2]));
    b.extent = float3(r);
    if (!occluded(F,b)) list_copy(F,command,list,parts,px.x);
}

uint draw_instance(uint copy, uint draw) {
    if (constants.b == 0xffffffffu) return the_frame.draws[constants.a + draw * DRAW_WORDS + 5u];
    if (constants.b == 0u) return constants.a;
    if ((constants.b & 0x80000000u) != 0u) return constants.a + copy * (constants.b & 0x7fffffffu);
    return constants.a + the_frame.copy_words[constants.b + copy];
}

bool fixed_caster(FRAME, uint id) {
    // Copies use a list, and always render into the moving shadow map.
    if (constants.b != 0xffffffffu) return false;
    return (draw_flags(F,id) & 8u) != 0u;
}

struct Varying {
    float4 clip : SV_Position;
    float3 p : POSITION;
    float2 uv : TEXCOORD0;
    float3 normal : NORMAL;
    float4 tangent : TANGENT;
    nointerpolation uint instance : TEXCOORD1;
};

Varying project_vertex(FRAME, uint vertex, uint instance, bool shadow) {
    Instance i = F.instances[instance];
    uint at = i.first_vertex + vertex;
    float3 p = instance_point(i, F.positions[at]);
#ifdef GAME_VERTEX
    p = game_vertex(F, instance, i.material, vertex, p);
#endif
    Varying o;
    o.instance = instance;
    o.p = p;
    o.uv = triangle_uv(F, instance, uint3(at)).a;
    Vertex v = F.vertices[at];
    o.normal = instance_normal(i, unpack_direction(v.normal));
    o.tangent = float4(instance_vector(i, unpack_direction(v.tangent & 0xfffeffffu)), (v.tangent & 0x10000u) != 0u ? -1.0f : 1.0f);
    if (shadow) o.clip = float4(shadow_position(F, p, fixed_caster(F,instance)), 1.0f);
    else {
        float3 d = p - F.camera_position;
        float z = dot(d, F.camera_forward);
        float x = dot(d, F.camera_right) / dot(F.camera_right, F.camera_right);
        float y = dot(d, F.camera_up) / dot(F.camera_up, F.camera_up);
        // Vulkan's viewport grows downward, and z/w ranges from 0 to 1.
        o.clip = float4(x, -y, z - F.near, z);
    }
    return o;
}

[shader("vertex")]
float4 depth_vertex(uint vertex : SV_VulkanVertexID, uint copy : SV_InstanceID, uint draw : SV_DrawIndex) : SV_Position {
    uint id = draw_instance(copy,draw);
    Instance i = the_frame.instances[id];
    float3 p = instance_point(i,the_frame.positions[i.first_vertex + vertex]);
#ifdef GAME_VERTEX
    p = game_vertex(the_frame, id, i.material, vertex, p);
#endif
    return float4(shadow_position(the_frame,p,fixed_caster(the_frame,id)),1.0f);
}

[shader("vertex")]
Varying shadow_vertex(uint vertex : SV_VulkanVertexID, uint copy : SV_InstanceID, uint draw : SV_DrawIndex) {
    return project_vertex(the_frame, vertex, draw_instance(copy,draw), true);
}

[shader("vertex")]
Varying raster_vertex(uint vertex : SV_VulkanVertexID, uint copy : SV_InstanceID, uint draw : SV_DrawIndex) {
    return project_vertex(the_frame, vertex, draw_instance(copy,draw), false);
}

float4 raster_base(FRAME, Material m, float2 uv) {
    if (m.base_texture == NO_TEXTURE || (m.flags & MATERIAL_LAND) != 0u) return float4(1.0f);
    return F.textures[m.base_texture].t.Sample(s_repeat, uv);
}

[shader("fragment")]
void shadow_fragment(Varying o) {
    Material m = the_frame.materials[the_frame.instances[o.instance].material];
    if ((m.flags & MATERIAL_CUTOUT) != 0u && raster_base(the_frame, m, o.uv).a <= m.cutoff) discard;
}

float sunlit(FRAME, float3 p, float3 n) {
    float3 q = shadow_position(F, p + n * 0.018f, false);
    float edge = max(abs(q.x), abs(q.y));
    if (edge > 0.995f || q.z <= 0.0f || q.z >= 1.0f) return 1.0f;
    float2 xy = (q.xy * 0.5f + 0.5f) * tex_size(F.cloud_shadow) - 0.5f;
    int2 at = int2(floor(xy));
    float2 w = frac(xy);
    float z = q.z - 0.00006f;
    float a = step(z, tex_read(F.cloud_shadow, at).r);
    float b = step(z, tex_read(F.cloud_shadow, at + int2(1,0)).r);
    float c = step(z, tex_read(F.cloud_shadow, at + int2(0,1)).r);
    float d = step(z, tex_read(F.cloud_shadow, at + int2(1,1)).r);
    return lerp(lerp(lerp(a,b,w.x), lerp(c,d,w.x), w.y), 1.0f, smoothstep(0.84f, 0.995f, edge));
}

float daylight(FRAME) { return smoothstep(-0.10f, 0.22f, F.day_direction.y) * saturate(F.day_illuminance.r / 60.0f); }
float3 horizon(FRAME) { return lerp(float3(0.022f, 0.038f, 0.075f), float3(0.96f, 1.16f, 1.36f), daylight(F)); }
float3 sky_color(FRAME, float3 dir) {
    float3 zenith = lerp(float3(0.003f,0.006f,0.018f), float3(0.17f,0.39f,0.80f), daylight(F));
    float3 sky = lerp(horizon(F), zenith, sqrt(saturate(dir.y)) * (1.0f - 0.6f * F.clouds));
    float spot = saturate(dot(dir, F.sun_direction));
    return sky + float3(1,0.80f,0.54f) * (0.25f * pow(spot, 180.0f) + 5.0f * smoothstep(0.99986f,0.99993f,spot));
}

float3 highlight(float3 n, float3 v, float3 l, float rough, float3 spec) {
    float power = min(256.0f, 2.0f / max(0.005f, sq(sq(rough))));
    float3 h = normalize(v + l);
    return spec * ((power + 2.0f) * 0.125f) * pow(saturate(dot(n, h)), power);
}

struct Shaded { float4 color : SV_Target0; float4 id : SV_Target1; };

Shaded forward_shade(FRAME, Varying o, bool masked) {
    if (F.capture_view != 0u && (F.instances[o.instance].gameLayers & F.capture_mask) == 0u) discard;
    if (masked && dot(o.p, F.section) > F.section_from) discard;
    if (masked && o.instance < F.first_mover && o.p.y > F.slope_least && dot(o.p, F.slope) > F.slope_from) discard;
    Material m = F.materials[F.instances[o.instance].material];
    float4 tex = raster_base(F, m, o.uv);
    if (masked && (m.flags & MATERIAL_CUTOUT) != 0u && tex.a <= m.cutoff) discard;
    float opacity = (m.flags & MATERIAL_BLEND) != 0u ? saturate(m.cutoff * tex.a) : 1.0f;
    float3 to_eye = F.camera_position - o.p;
    float distance_ = length(to_eye);
    float3 v = to_eye / max(distance_, 1e-6f);
    float3 n = normalize(o.normal);
    if (dot(v, n) < 0.0f) n = -n;
    float3 base = m.base * tex.rgb;
#ifdef GAME_SURFACE
    // The game supplies the surface radiance for both views. Keep clip,
    // cutout, depth, translucency, instance picking and the final resolve.
    float3 c = game_surface(F, o.instance, F.instances[o.instance].material, o.p, o.uv, n, base * m.bright);
#else
    float3 spec = m.specular;
    float rough = m.roughness;
    float skin = skin_of(m, 0.0f);
    if (m.specular_texture != NO_TEXTURE) {
        float4 a = F.textures[m.specular_texture].t.Sample(s_repeat, placed_uv(F, m, PLACED_SPECULAR, o.uv));
        if ((m.flags & MATERIAL_PERSON) != 0u) {
            skin = a.g;
            rough = person_roughness(m, a.r, skin, 1.0f - a.a);
        } else if ((m.flags & MATERIAL_METAL_ROUGH) != 0u) {
            rough *= a.g;
            spec.x *= a.b;
        } else { spec *= a.rgb; rough = 1.0f - (1.0f - rough) * a.a; }
    }
    base = dyed(m, base, skin);
    if ((m.flags & MATERIAL_LAND) != 0u) {
        if (m.strand_texture == NO_TEXTURE) base = land_mean_at(F, o.p, n.y, m.depth > 0.5f);
        else {
            LandLook ground = land_look(F, m.strand_texture, o.p, n, 0.0f, ddx(o.p), ddy(o.p), m.depth > 0.5f);
            base = ground.color;
            n = ground.n;
            rough = ground.rough;
        }
    }
    if (m.normal_texture != NO_TEXTURE) {
        float2 xy = F.textures[m.normal_texture].t.Sample(s_repeat, placed_uv(F, m, PLACED_NORMAL, o.uv)).rg * 2.0f - 1.0f;
        float3 t = o.tangent.xyz - n * dot(n, o.tangent.xyz);
        if (dot(t,t) > 1e-10f) {
            t = normalize(t);
            n = normalize(xy.x * t + xy.y * cross(n, t) * o.tangent.w + n * sqrt(saturate(1.0f - dot(xy,xy))));
        }
    }
    if ((m.flags & MATERIAL_METAL_ROUGH) != 0u) {
        float metal = saturate(spec.x);
        spec = lerp(float3(m.specular.y), base, metal);
        base *= 1.0f - metal;
    }
    base *= m.bright;
    spec = saturate(spec * m.shine);
    rough = clamp(rough + m.rougher, 0.05f, 1.0f);
#ifdef GAME_MATERIAL
    game_material(F, o.instance, F.instances[o.instance].material, o.p, o.uv, n, base, spec, rough);
#endif
    float day = daylight(F);
    float3 ambient = lerp(float3(0.063f,0.093f,0.170f), float3(0.31f,0.37f,0.47f), day);
    float3 c = base * ambient * (0.70f + 0.28f * n.y);
    float3 sun = F.sun_direction;
    float3 key = lerp(float3(0.07f,0.10f,0.17f) * saturate(F.sun_illuminance.x * 3600.0f),
                      float3(1.25f,1.12f,0.93f) * (F.day_illuminance.r / 120.0f), day);
    c += key * (1.0f - 0.75f * F.clouds) * sunlit(F, o.p, n) * saturate(dot(n,sun)) * (base + highlight(n,v,sun,rough,spec));
    c += spec * sky_color(F, reflect(-v,n)) * (0.45f - 0.33f * rough);
    uint lights = cluster_mask(F,o.clip.xy,dot(-to_eye,F.camera_forward));
    while (lights != 0u) {
        uint k = firstbitlow(lights);
        lights &= lights - 1u;
        LampSpot spot = F.lamp_spots[k];
        float3 d = spot.at - o.p;
        float r2 = dot(d,d);
        if (r2 > sq(LIGHT_REACH)) continue;
        Lamp lamp = F.lamps[spot.way];
        Light a = F.lights[lamp.light];
        float3 l = d * rsqrt(max(r2,1e-8f));
        float falloff = spot.strength * beam_towards(lamp.flags, light_normal(a), -l) / (r2 + sq(spot.radius));
        float3 power = a.radiance * lamp_power(F, lamp.flags) * falloff * lerp(2.3f, 0.04f, day);
        c += power * (base * (0.08f + saturate(dot(n,l))) + highlight(n,v,l,rough,spec) * saturate(dot(n,l)));
    }
#ifdef GAME_LIGHTING
    c = game_lighting(F, o.p, n, v, c);
#endif
    float3 glow = m.emissive * lamp_power(F, m.flags);
    if (m.emissive_texture != NO_TEXTURE) glow *= F.textures[m.emissive_texture].t.Sample(s_repeat, placed_uv(F, m, PLACED_EMISSIVE, o.uv)).rgb;
    c += glow * lerp(2.0f,0.15f,day);
    if ((m.flags & (MATERIAL_GLASS | MATERIAL_WATER)) != 0u) {
        bool water = (m.flags & MATERIAL_WATER) != 0u;
        float fresnel = pow5(1.0f - saturate(dot(v,n)));
        opacity = lerp(water ? 0.70f : 0.16f, 0.92f, fresnel);
        c = lerp(water ? float3(0.02f,0.11f,0.14f) : c, sky_color(F,reflect(-v,n)), 0.25f + 0.7f * fresnel);
    }
    c = lerp(c, horizon(F), 1.0f - exp(-distance_ * F.fog));
#endif
    uint id = o.instance + 1u;
    Shaded result;
    result.color = float4(min(c,float3(64000.0f)), opacity);
    result.id = float4(id & 255u, (id >> 8) & 255u, (id >> 16) & 255u, id >> 24) / 255.0f;
    return result;
}

[shader("fragment")]
Shaded raster_fragment(Varying o) { return forward_shade(the_frame, o, true); }

// Only unclipped, opaque solids can unconditionally write early depth.
[shader("fragment")]
[earlydepthstencil]
Shaded solid_fragment(Varying o) { return forward_shade(the_frame, o, false); }

float3 display_color(FRAME, float2 uv, float3 sky) {
    float4 surface = tex_clamp(F.color, uv);
    float3 c = surface.rgb;
    c += (1.0f - surface.a) * sky;
    c *= exp2(F.exposure_bias);
    c = max(lerp(float3(luminance(c)), c, F.saturation), float3(0.0f));
    return saturate(c * (2.51f * c + 0.03f) / (c * (2.43f * c + 0.59f) + 0.14f));
}

// Smooth high-contrast steps in display space so a bright lamp cannot
// overwhelm its neighbors. Keep the interface sharp by drawing it afterwards.
KERNEL(raster_picture) {
    float2 at = float2(px) + 0.5f;
    float2 uv = at / F.size_out;
    float3 dir = camera_direction(F, at, F.size_out);
    float3 sky = sky_color(F, dir);
#ifdef GAME_ENVIRONMENT
    sky = game_environment(F, dir, sky);
#endif
    if (F.capture_view != 0u) {
        float4 scene = tex_clamp(F.color, uv);
        tex_write(F.display_out, px, float4(scene.rgb + (1.0f - scene.a) * sky, 1.0f));
        return;
    }
    float2 d = 1.0f / F.size_out;
    float3 c = display_color(F, uv, sky);
    float3 a = display_color(F, uv + float2(d.x,0), sky);
    float3 b = display_color(F, uv - float2(d.x,0), sky);
    float3 e = display_color(F, uv + float2(0,d.y), sky);
    float3 f = display_color(F, uv - float2(0,d.y), sky);
    float3 average = 0.25f * (a + b + e + f);
    float contrast = abs(luminance(average - c));
    c = lerp(c, average, 0.48f * smoothstep(0.005f, 0.045f, contrast));
    tex_write(F.display_out, px, float4(pow(c, float3(1.0f/2.2f)), 1.0f));
}

float3 raster_point(FRAME, uint2 pixel) {
    float z = F.near / max(1e-7f, 1.0f - tex_read(F.depth, pixel).x);
    float3 dir = camera_direction(F, float2(pixel) + 0.5f, F.size);
    return F.camera_position + dir * (z / dot(dir, F.camera_forward));
}

KERNEL(seek) {
    float2 at = float2(asfloat(push.a), asfloat(push.b)) + float2(px) * float2(asfloat(push.c), asfloat(push.d));
    uint2 pixel = uint2(clamp(at * F.size / F.size_out, float2(0.0f), F.size - 1.0f));
    uint4 bytes = uint4(tex_read(F.normal, pixel) * 255.0f + 0.5f);
    uint id = bytes.x | (bytes.y << 8) | (bytes.z << 16) | (bytes.w << 24);
    Found f = {};
    f.instance = id - 1u;
    f.pane = NO_HIT;
    f.p = camera_direction(F, at, F.size_out);
    f.t = -1.0f;
    if (id != 0u) {
        f.p = raster_point(F, pixel);
        f.t = distance(f.p, F.camera_position);
        float3 x = raster_point(F, min(pixel + uint2(1,0),uint2(F.size)-1u)) - f.p;
        float3 y = raster_point(F, min(pixel + uint2(0,1),uint2(F.size)-1u)) - f.p;
        f.normal = pack_direction(normalize(cross(y,x)));
    }
    F.found[px.y * FOUND_ACROSS + px.x] = f;
}
