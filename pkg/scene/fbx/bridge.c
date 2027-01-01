/* Reads an FBX file that is in memory with ufbx, and gives it back as glTF: the text, and the one buffer that this names. What glTF has
 * no words for is in the text under "fbx": what each material says in the words of its own program, and the paths of its pictures.
 */
#include "ufbx.h"

#include <float.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* What reading one file may take of the memory. */
#define MOST_MEMORY ((size_t)4 << 30)
#define DEEPEST 256
/* Moments a second that are kept of a movement, as many as the engine keeps. */
#define MOMENTS 30.0
/* The longest movement in seconds. */
#define LONGEST 600.0
/* Bones that move one corner. */
#define SHARES 4

typedef struct { char *at; size_t size, room; } Text;

typedef struct {
    Text accessors, views, meshes, skins, clips, data, whole;
    uint32_t accessor_count, mesh_count, skin_count, clip_count;
    /* For each mesh of the scene without bones the node that it was written for, and the number that it got. */
    const ufbx_node **first_node;
    int64_t *number;
    ufbx_transform *rest;
    int full;
} File;

static int make_room(File *f, Text *t, size_t more) {
    if (f->full) return 0;
    if (more > MOST_MEMORY - t->size) { f->full = 1; return 0; }
    if (t->size + more <= t->room) return 1;
    size_t room = t->room * 2 + more + 256;
    if (room > MOST_MEMORY) room = MOST_MEMORY;
    char *at = realloc(t->at, room);
    if (!at) { f->full = 1; return 0; }
    t->at = at;
    t->room = room;
    return 1;
}

static void put(File *f, Text *t, const void *bytes, size_t size) {
    if (size == 0 || !make_room(f, t, size)) return;
    memcpy(t->at + t->size, bytes, size);
    t->size += size;
}

static void say(File *f, Text *t, const char *words) { put(f, t, words, strlen(words)); }

static void say_whole(File *f, Text *t, uint64_t n) {
    char b[24];
    snprintf(b, sizeof b, "%llu", (unsigned long long)n);
    say(f, t, b);
}

static double sane(double x) { return isfinite(x) && fabs(x) < 1e30 ? x : 0.0; }

static void say_number(File *f, Text *t, double x) {
    char b[40];
    snprintf(b, sizeof b, "%.9g", sane(x));
    /* Some languages write a comma. */
    for (char *c = b; *c; c++) if (*c == ',') *c = '.';
    say(f, t, b);
}

static void say_numbers(File *f, Text *t, const double *x, int n) {
    say(f, t, "[");
    for (int i = 0; i < n; i++) {
        if (i) say(f, t, ",");
        say_number(f, t, x[i]);
    }
    say(f, t, "]");
}

/* Text in quotes. ufbx has made sure that it is valid UTF-8. */
static void say_text(File *f, Text *t, ufbx_string s) {
    say(f, t, "\"");
    for (size_t i = 0; i < s.length; i++) {
        unsigned char c = (unsigned char)s.data[i];
        char b[8];
        if (c == '"' || c == '\\') { b[0] = '\\'; b[1] = (char)c; put(f, t, b, 2); }
        else if (c < 32) { snprintf(b, sizeof b, "\\u%04x", c); say(f, t, b); }
        else put(f, t, &s.data[i], 1);
    }
    say(f, t, "\"");
}

/* Puts numbers into the buffer. Returns their accessor. */
static uint32_t add_numbers(File *f, const void *numbers, size_t count, size_t size, int kind, const char *shape) {
    while (f->data.size % 4 && !f->full) put(f, &f->data, "", 1);
    size_t at = f->data.size;
    put(f, &f->data, numbers, count * size);
    uint32_t n = f->accessor_count++;
    if (n) { say(f, &f->views, ","); say(f, &f->accessors, ","); }
    say(f, &f->views, "{\"buffer\":0,\"byteOffset\":");
    say_whole(f, &f->views, at);
    say(f, &f->views, ",\"byteLength\":");
    say_whole(f, &f->views, count * size);
    say(f, &f->views, "}");
    say(f, &f->accessors, "{\"bufferView\":");
    say_whole(f, &f->accessors, n);
    say(f, &f->accessors, ",\"componentType\":");
    say_whole(f, &f->accessors, (uint64_t)kind);
    say(f, &f->accessors, ",\"type\":\"");
    say(f, &f->accessors, shape);
    say(f, &f->accessors, "\",\"count\":");
    say_whole(f, &f->accessors, count);
    say(f, &f->accessors, "}");
    return n;
}

#define FLOATS 5126
#define SHORTS 5123
#define WORDS 5125

static void say_attribute(File *f, const char *name, uint32_t accessor) {
    say(f, &f->meshes, name);
    say_whole(f, &f->meshes, accessor);
}

/* A share of light for a color as it is on a screen. */
static float light_of(double x) { return (float)(x <= 0.04045 ? sane(x) / 12.92 : pow((fmin(x, 1e3) + 0.055) / 1.055, 2.4)); }

/* The picture that a material takes its color from, whose coordinates count for all. */
static const ufbx_texture *main_picture(const ufbx_material *m) {
    if (!m) return NULL;
    const ufbx_material_map *maps[] = { &m->pbr.base_color, &m->fbx.diffuse_color, &m->pbr.opacity, &m->pbr.normal_map, &m->pbr.roughness, &m->pbr.emission_color };
    for (size_t i = 0; i < sizeof maps / sizeof *maps; i++) if (maps[i]->texture && maps[i]->texture_enabled) return maps[i]->texture;
    return NULL;
}

static const ufbx_vertex_vec2 *coordinates(const ufbx_mesh *mesh, const ufbx_texture *t) {
    if (t && t->uv_set.length) for (size_t i = 0; i < mesh->uv_sets.count; i++) {
        const ufbx_uv_set *s = &mesh->uv_sets.data[i];
        if (s->name.length == t->uv_set.length && !memcmp(s->name.data, t->uv_set.data, s->name.length) && s->vertex_uv.exists) return &s->vertex_uv;
    }
    return mesh->vertex_uv.exists ? &mesh->vertex_uv : NULL;
}

/* What each corner of a part has. */
typedef struct { float *at, *normal, *uv, *color, *share; uint16_t *bone; uint32_t *corner; } Corners;

static void free_corners(Corners *c) { free(c->at); free(c->normal); free(c->uv); free(c->color); free(c->share); free(c->bone); free(c->corner); }

/* The largest shares of the bones of a vertex, which are one together. What hangs on no bone hangs on the last one, that of the mesh. */
static void shares_of(const ufbx_skin_deformer *skin, uint32_t vertex, uint16_t *bone, float *share) {
    memset(bone, 0, SHARES * sizeof *bone);
    memset(share, 0, SHARES * sizeof *share);
    double sum = 0.0;
    if (vertex < skin->vertices.count) {
        ufbx_skin_vertex v = skin->vertices.data[vertex];
        for (uint32_t k = 0; k < v.num_weights && k < SHARES; k++) {
            ufbx_skin_weight w = skin->weights.data[v.weight_begin + k];
            if (!(w.weight > 0.0) || !isfinite(w.weight)) continue;
            bone[k] = (uint16_t)w.cluster_index;
            share[k] = (float)w.weight;
            sum += w.weight;
        }
    }
    if (sum > 0.0) for (int k = 0; k < SHARES; k++) share[k] = (float)(share[k] / sum);
    else { bone[0] = (uint16_t)skin->clusters.count; share[0] = 1.0f; }
}

/* Writes the triangles of a mesh with one material. `at` has where its vertices are. */
static void add_part(File *f, const ufbx_mesh *mesh, const ufbx_mesh_part *part, const ufbx_vec3 *at, const ufbx_material *material, const ufbx_skin_deformer *skin, int *first) {
    size_t most = part->num_triangles * 3;
    if (most == 0 || most > UINT32_MAX / 2) return;
    const ufbx_texture *picture = main_picture(material);
    const ufbx_vertex_vec2 *uv = coordinates(mesh, picture);
    const ufbx_vertex_vec4 *color = mesh->vertex_color.exists ? &mesh->vertex_color : NULL;
    size_t room = mesh->max_face_triangles * 3;
    Corners c = { malloc(most * 12), malloc(most * 12), uv ? malloc(most * 8) : NULL, color ? malloc(most * 16) : NULL, skin ? malloc(most * SHARES * 4) : NULL, skin ? malloc(most * SHARES * 2) : NULL, malloc((most + room) * 4) };
    if (!c.at || !c.normal || !c.corner || (uv && !c.uv) || (color && !c.color) || (skin && (!c.share || !c.bone))) { f->full = 1; free_corners(&c); return; }

    size_t n = 0;
    for (size_t i = 0; i < part->face_indices.count; i++) {
        uint32_t k = part->face_indices.data[i];
        if (k < mesh->face_hole.count && mesh->face_hole.data[k]) continue;
        ufbx_face face = mesh->faces.data[k];
        if (face.num_indices < 3 || n + (face.num_indices - 2) * 3 > most) continue;
        n += (size_t)ufbx_triangulate_face(c.corner + n, room, mesh, face) * 3;
    }
    if (n == 0) { free_corners(&c); return; }
    for (size_t i = 0; i < n; i++) {
        uint32_t k = c.corner[i], vertex = mesh->vertex_indices.data[k];
        ufbx_vec3 p = at[vertex], d = mesh->vertex_normal.exists ? ufbx_get_vertex_vec3(&mesh->vertex_normal, k) : ufbx_zero_vec3;
        for (int x = 0; x < 3; x++) { c.at[i * 3 + x] = (float)sane(p.v[x]); c.normal[i * 3 + x] = (float)sane(d.v[x]); }
        if (uv) {
            ufbx_vec2 q = ufbx_get_vertex_vec2(uv, k);
            if (picture && picture->has_uv_transform) {
                ufbx_vec3 moved = ufbx_transform_position(&picture->uv_to_texture, (ufbx_vec3){ { { q.x, q.y, 0.0 } } });
                q.x = moved.x;
                q.y = moved.y;
            }
            c.uv[i * 2] = (float)sane(q.x);
            c.uv[i * 2 + 1] = (float)sane(1.0 - q.y);
        }
        if (color) {
            ufbx_vec4 q = ufbx_get_vertex_vec4(color, k);
            for (int x = 0; x < 3; x++) c.color[i * 4 + x] = light_of(fmax(q.v[x], 0.0));
            c.color[i * 4 + 3] = (float)sane(q.w);
        }
        if (skin) shares_of(skin, vertex, c.bone + i * SHARES, c.share + i * SHARES);
    }

    ufbx_vertex_stream streams[6];
    size_t kinds = 0;
    streams[kinds++] = (ufbx_vertex_stream){ c.at, n, 12 };
    streams[kinds++] = (ufbx_vertex_stream){ c.normal, n, 12 };
    if (uv) streams[kinds++] = (ufbx_vertex_stream){ c.uv, n, 8 };
    if (color) streams[kinds++] = (ufbx_vertex_stream){ c.color, n, 16 };
    if (skin) { streams[kinds++] = (ufbx_vertex_stream){ c.share, n, SHARES * 4 }; streams[kinds++] = (ufbx_vertex_stream){ c.bone, n, SHARES * 2 }; }
    ufbx_error error;
    size_t vertices = ufbx_generate_indices(streams, kinds, c.corner, n, NULL, &error);
    if (vertices == 0) { f->full = 1; free_corners(&c); return; }

    say(f, &f->meshes, *first ? "{\"attributes\":{" : ",{\"attributes\":{");
    *first = 0;
    say_attribute(f, "\"POSITION\":", add_numbers(f, c.at, vertices, 12, FLOATS, "VEC3"));
    if (mesh->vertex_normal.exists) say_attribute(f, ",\"NORMAL\":", add_numbers(f, c.normal, vertices, 12, FLOATS, "VEC3"));
    if (uv) say_attribute(f, ",\"TEXCOORD_0\":", add_numbers(f, c.uv, vertices, 8, FLOATS, "VEC2"));
    if (color) say_attribute(f, ",\"COLOR_0\":", add_numbers(f, c.color, vertices, 16, FLOATS, "VEC4"));
    if (skin) {
        say_attribute(f, ",\"JOINTS_0\":", add_numbers(f, c.bone, vertices, SHARES * 2, SHORTS, "VEC4"));
        say_attribute(f, ",\"WEIGHTS_0\":", add_numbers(f, c.share, vertices, SHARES * 4, FLOATS, "VEC4"));
    }
    say_attribute(f, "},\"indices\":", add_numbers(f, c.corner, n, 4, WORDS, "SCALAR"));
    if (material) say_attribute(f, ",\"material\":", material->typed_id);
    say(f, &f->meshes, "}");
    free_corners(&c);
}

/* Writes the mesh of a node with the materials that it has there. Returns its number, or -1 when there is nothing to draw. */
static int64_t add_mesh(File *f, const ufbx_node *node, const ufbx_mesh *mesh, const ufbx_skin_deformer *skin) {
    size_t before = f->meshes.size;
    ufbx_vec3 *at = malloc((mesh->num_vertices + 1) * sizeof *at);
    if (!at) { f->full = 1; return -1; }
    memcpy(at, mesh->vertices.data, mesh->num_vertices * sizeof *at);
    /* Blend shapes stand as the file leaves them. */
    for (size_t i = 0; i < mesh->blend_deformers.count; i++) ufbx_add_blend_vertex_offsets(mesh->blend_deformers.data[i], at, mesh->num_vertices, 1.0);
    say(f, &f->meshes, f->mesh_count ? ",{\"name\":" : "{\"name\":");
    say_text(f, &f->meshes, mesh->name.length ? mesh->name : node->name);
    say(f, &f->meshes, ",\"primitives\":[");
    int first = 1;
    for (size_t i = 0; i < mesh->material_parts.count; i++) {
        const ufbx_material_list *materials = node->materials.count ? &node->materials : &mesh->materials;
        add_part(f, mesh, &mesh->material_parts.data[i], at, i < materials->count ? materials->data[i] : NULL, skin, &first);
    }
    free(at);
    if (first) { f->meshes.size = before; return -1; }
    say(f, &f->meshes, "]}");
    return f->mesh_count++;
}

static int same_materials(const ufbx_node *a, const ufbx_node *b) {
    if (a->materials.count != b->materials.count) return 0;
    for (size_t i = 0; i < a->materials.count; i++) if (a->materials.data[i] != b->materials.data[i]) return 0;
    return 1;
}

/* The number of the mesh of a node. Nodes that show the same one share it. */
static int64_t mesh_of(File *f, const ufbx_node *node, const ufbx_skin_deformer *skin) {
    uint32_t i = node->mesh->typed_id;
    if (skin) return add_mesh(f, node, node->mesh, skin);
    if (f->first_node[i] && same_materials(f->first_node[i], node)) return f->number[i];
    int64_t n = add_mesh(f, node, node->mesh, NULL);
    if (!f->first_node[i]) { f->first_node[i] = node; f->number[i] = n; }
    return n;
}

/* The numbers of a matrix, column by column. */
static void columns(const ufbx_matrix *m, float *to) {
    for (int c = 0; c < 4; c++) {
        for (int r = 0; r < 3; r++) to[c * 4 + r] = (float)sane(m->cols[c].v[r]);
        to[c * 4 + 3] = c == 3 ? 1.0f : 0.0f;
    }
}

/* Writes the bones of a mesh, and after them the mesh itself for what hangs on none. */
static uint32_t add_skin(File *f, const ufbx_node *node, const ufbx_skin_deformer *skin) {
    size_t n = skin->clusters.count + 1;
    float *inverse = malloc(n * 64);
    if (!inverse) { f->full = 1; return 0; }
    say(f, &f->skins, f->skin_count ? ",{\"joints\":[" : "{\"joints\":[");
    for (size_t i = 0; i < skin->clusters.count; i++) {
        say_whole(f, &f->skins, skin->clusters.data[i]->bone_node->typed_id);
        say(f, &f->skins, ",");
        columns(&skin->clusters.data[i]->geometry_to_bone, inverse + i * 16);
    }
    say_whole(f, &f->skins, node->typed_id);
    columns(&node->geometry_to_node, inverse + (n - 1) * 16);
    say(f, &f->skins, "],\"inverseBindMatrices\":");
    say_whole(f, &f->skins, add_numbers(f, inverse, n, 64, FLOATS, "MAT4"));
    say(f, &f->skins, "}");
    free(inverse);
    return f->skin_count++;
}

/* Whether a node is a copy with less detail of the first one below the same group. */
static int is_lesser(const ufbx_node *n) {
    const ufbx_node *p = n->parent;
    return p && p->attrib_type == UFBX_ELEMENT_LOD_GROUP && p->children.count > 0 && p->children.data[0] != n;
}

static int is_shown(const ufbx_node *n) {
    int inherit = 1;
    for (; n; n = n->parent) {
        if (is_lesser(n) || (inherit && !n->visible)) return 0;
        if (inherit && !ufbx_find_int(&n->props, "Visibility Inheritance", 1)) inherit = 0;
    }
    return 1;
}

/* A saved scene can be posed. Fit a character and its clothes in the
 * coordinates of the skin instead. TransformLink also carries the world
 * bind matrix in files without an explicit BindPose object. */
static void bind_nodes(File *f, const ufbx_scene *s) {
    size_t count = s->nodes.count;
    const ufbx_matrix **world = calloc(count, sizeof *world);
    f->rest = malloc(count * sizeof *f->rest);
    if (!world || !f->rest) { free(world); f->full = 1; return; }
    for (size_t i = 0; i < s->skin_clusters.count; i++) {
        const ufbx_skin_cluster *c = s->skin_clusters.data[i];
        if (c->bone_node && ufbx_matrix_determinant(&c->bind_to_world) != 0.0) world[c->bone_node->typed_id] = &c->bind_to_world;
    }
    for (size_t i = 0; i < count; i++) {
        const ufbx_node *n = s->nodes.data[i];
        const ufbx_bone_pose *p = n->bind_pose ? ufbx_get_bone_pose(n->bind_pose, n) : NULL;
        if (p) world[i] = &p->bone_to_world;
    }
    for (size_t i = 0; i < count; i++) {
        const ufbx_node *n = s->nodes.data[i];
        f->rest[i] = n->local_transform;
        if (!world[i] || !n->parent) continue;
        const ufbx_matrix *up = world[n->parent->typed_id];
        ufbx_matrix inverse = ufbx_matrix_invert(up ? up : &n->parent->node_to_world);
        ufbx_matrix local = ufbx_matrix_mul(&inverse, world[i]);
        f->rest[i] = ufbx_matrix_to_transform(&local);
    }
    free(world);
}

static void add_nodes(File *f, const ufbx_scene *s) {
    Text *t = &f->whole;
    say(f, t, "\"nodes\":[");
    for (size_t i = 0; i < s->nodes.count; i++) {
        const ufbx_node *n = s->nodes.data[i];
        const ufbx_transform *rest = f->rest ? &f->rest[i] : &n->local_transform;
        if (i) say(f, t, ",");
        say(f, t, "{\"name\":");
        say_text(f, t, n->name);
        say(f, t, ",\"translation\":");
        say_numbers(f, t, rest->translation.v, 3);
        say(f, t, ",\"rotation\":");
        say_numbers(f, t, rest->rotation.v, 4);
        say(f, t, ",\"scale\":");
        say_numbers(f, t, rest->scale.v, 3);
        if (n->children.count) {
            say(f, t, ",\"children\":[");
            for (size_t k = 0; k < n->children.count; k++) {
                if (k) say(f, t, ",");
                say_whole(f, t, n->children.data[k]->typed_id);
            }
            say(f, t, "]");
        }
        if (!s->metadata.geometry_ignored && n->mesh && n->mesh->num_triangles > 0 && is_shown(n)) {
            const ufbx_skin_deformer *skin = n->mesh->skin_deformers.count ? n->mesh->skin_deformers.data[0] : NULL;
            if (skin && (skin->clusters.count == 0 || skin->clusters.count >= UINT16_MAX)) skin = NULL;
            int64_t mesh = mesh_of(f, n, skin);
            if (mesh >= 0) {
                say(f, t, ",\"mesh\":");
                say_whole(f, t, (uint64_t)mesh);
                if (skin) { say(f, t, ",\"skin\":"); say_whole(f, t, add_skin(f, n, skin)); }
            }
        }
        if (n->camera && n->camera->projection_mode == UFBX_PROJECTION_MODE_PERSPECTIVE) { say(f, t, ",\"camera\":"); say_whole(f, t, n->camera->typed_id); }
        say(f, t, "}");
    }
    say(f, t, "],\"scene\":0,\"scenes\":[{\"nodes\":[");
    say_whole(f, t, s->root_node->typed_id);
    say(f, t, "]}],\"cameras\":[");
    for (size_t i = 0; i < s->cameras.count; i++) {
        if (i) say(f, t, ",");
        say(f, t, "{\"perspective\":{\"yfov\":");
        say_number(f, t, s->cameras.data[i]->field_of_view_deg.y * 3.14159265358979 / 180.0);
        say(f, t, "}}");
    }
    say(f, t, "]");
}

/* Writes one of the three things that a node does over time, if it does. */
static void add_track(File *f, Text *samplers, Text *channels, uint32_t *count, uint32_t node, uint32_t times, const float *values, size_t moments, int width, const double *rest, const char *path) {
    int moves = 0;
    for (size_t i = 0; i < moments && !moves; i++) for (int k = 0; k < width; k++) if (fabs(values[i * width + k] - rest[k]) > 1e-5 * fmax(1.0, fabs(rest[k]))) moves = 1;
    if (!moves) return;
    if (*count) { say(f, samplers, ","); say(f, channels, ","); }
    say(f, samplers, "{\"input\":");
    say_whole(f, samplers, times);
    say(f, samplers, ",\"output\":");
    say_whole(f, samplers, add_numbers(f, values, moments, (size_t)width * 4, FLOATS, width == 4 ? "VEC4" : "VEC3"));
    say(f, samplers, "}");
    say(f, channels, "{\"sampler\":");
    say_whole(f, channels, (*count)++);
    say(f, channels, ",\"target\":{\"node\":");
    say_whole(f, channels, node);
    say(f, channels, ",\"path\":\"");
    say(f, channels, path);
    say(f, channels, "\"}}");
}

/* Writes a movement, if anything moves in it. */
static void add_clip(File *f, const ufbx_scene *s, const ufbx_anim_stack *stack) {
    double seconds = fmin(stack->time_end - stack->time_begin, LONGEST);
    if (!(seconds > 1e-3)) return;
    size_t moments = (size_t)ceil(seconds * MOMENTS - 0.01) + 1;
    if (moments < 2) moments = 2;
    if ((double)moments * (double)s->nodes.count > 1e8) return;
    float *times = malloc(moments * 4), *values = malloc(moments * 40);
    if (!times || !values) { free(times); free(values); f->full = 1; return; }
    for (size_t i = 0; i < moments; i++) times[i] = (float)(seconds * (double)i / (double)(moments - 1));
    Text samplers = { 0 }, channels = { 0 };
    uint32_t count = 0, input = UINT32_MAX;
    float *at = values, *turn = values + moments * 3, *size = values + moments * 7;
    for (size_t i = 0; i < s->nodes.count; i++) {
        const ufbx_node *n = s->nodes.data[i];
        if (n->is_root) continue;
        const ufbx_transform *rest = f->rest ? &f->rest[i] : &n->local_transform;
        ufbx_quat last = rest->rotation;
        for (size_t k = 0; k < moments; k++) {
            ufbx_transform p = ufbx_evaluate_transform(stack->anim, n, stack->time_begin + times[k]);
            /* The same turn has two signs, and the nearer one goes on from the last. */
            p.rotation = ufbx_quat_fix_antipodal(p.rotation, last);
            last = p.rotation;
            for (int x = 0; x < 3; x++) { at[k * 3 + x] = (float)sane(p.translation.v[x]); size[k * 3 + x] = (float)sane(p.scale.v[x]); }
            for (int x = 0; x < 4; x++) turn[k * 4 + x] = (float)sane(p.rotation.v[x]);
        }
        if (input == UINT32_MAX) input = add_numbers(f, times, moments, 4, FLOATS, "SCALAR");
        add_track(f, &samplers, &channels, &count, n->typed_id, input, at, moments, 3, rest->translation.v, "translation");
        add_track(f, &samplers, &channels, &count, n->typed_id, input, turn, moments, 4, rest->rotation.v, "rotation");
        add_track(f, &samplers, &channels, &count, n->typed_id, input, size, moments, 3, rest->scale.v, "scale");
    }
    if (count) {
        say(f, &f->clips, f->clip_count++ ? ",{\"name\":" : "{\"name\":");
        say_text(f, &f->clips, stack->name);
        say(f, &f->clips, ",\"samplers\":[");
        put(f, &f->clips, samplers.at, samplers.size);
        say(f, &f->clips, "],\"channels\":[");
        put(f, &f->clips, channels.at, channels.size);
        say(f, &f->clips, "]}");
    }
    free(samplers.at);
    free(channels.at);
    free(times);
    free(values);
}

/* The file that a picture is in, below what mixes several or works something out. */
static const ufbx_texture *file_of(const ufbx_texture *t) {
    if (!t) return NULL;
    if (t->type == UFBX_TEXTURE_FILE) return t;
    return t->file_textures.count ? t->file_textures.data[0] : NULL;
}

/* What a material says about one thing: its value when it has one, and its picture. */
static void say_map(File *f, const char *name, const ufbx_material_map *m) {
    Text *t = &f->whole;
    const ufbx_texture *picture = m->texture_enabled ? file_of(m->texture) : NULL;
    if (m->feature_disabled || (!m->has_value && !picture)) return;
    say(f, t, ",\"");
    say(f, t, name);
    say(f, t, "\":{");
    if (m->has_value) { say(f, t, "\"value\":"); say_numbers(f, t, m->value_vec4.v, 4); }
    if (picture) {
        say(f, t, m->has_value ? ",\"picture\":" : "\"picture\":");
        say_whole(f, t, picture->typed_id);
    }
    say(f, t, "}");
}

static void add_materials(File *f, const ufbx_scene *s) {
    Text *t = &f->whole;
    say(f, t, "\"materials\":[");
    for (size_t i = 0; i < s->materials.count; i++) {
        const ufbx_material *m = s->materials.data[i];
        const ufbx_material_pbr_maps *p = &m->pbr;
        say(f, t, i ? ",{\"name\":" : "{\"name\":");
        say_text(f, t, m->name);
        say(f, t, ",\"two_sided\":");
        say(f, t, m->features.double_sided.enabled ? "true" : "false");
        struct { const char *name; const ufbx_material_map *map; } maps[] = {
            { "base", &p->base_color }, { "base_factor", &p->base_factor }, { "rough", &p->roughness }, { "gloss", &p->glossiness }, { "metal", &p->metalness },
            { "opacity", &p->opacity }, { "glow", &p->emission_color }, { "glow_factor", &p->emission_factor }, { "normal", &p->normal_map },
        };
        for (size_t k = 0; k < sizeof maps / sizeof *maps; k++) say_map(f, maps[k].name, maps[k].map);
        say(f, t, "}");
    }
    say(f, t, "]");
}

/* Where the bytes of a picture are in the file, or `length` when the file has them in another form. */
static size_t place_in(const uint8_t *file, size_t length, const ufbx_blob *b) {
    const uint8_t *want = b->data, *at = file;
    while (b->size <= (size_t)(file + length - at)) {
        at = memchr(at, want[0], (size_t)(file + length - at) - b->size + 1);
        if (!at) break;
        if (!memcmp(at, want, b->size)) return (size_t)(at - file);
        at++;
    }
    return length;
}

static void add_pictures(File *f, const ufbx_scene *s, const uint8_t *file, size_t length) {
    Text *t = &f->whole;
    say(f, t, ",\"pictures\":[");
    for (size_t i = 0; i < s->textures.count; i++) {
        const ufbx_texture *p = s->textures.data[i];
        say(f, t, i ? ",{\"near\":" : "{\"near\":");
        say_text(f, t, p->relative_filename);
        if (p->content.size) {
            size_t at = place_in(file, length, &p->content);
            if (at == length) {
                say(f, t, ",\"view\":");
                say_whole(f, t, add_numbers(f, p->content.data, p->content.size, 1, 5121, "SCALAR"));
            } else {
                say(f, t, ",\"at\":");
                say_whole(f, t, at);
            }
            say(f, t, ",\"size\":");
            say_whole(f, t, p->content.size);
        }
        say(f, t, "}");
    }
    say(f, t, "]");
}

static void free_text(Text *t) { free(t->at); memset(t, 0, sizeof *t); }

static void write_file(File *f, const ufbx_scene *s, const uint8_t *file, size_t length, const ufbx_anim_stack *take) {
    Text *t = &f->whole;
    say(f, t, "{\"asset\":{\"version\":\"2.0\"},");
    add_nodes(f, s);
    if (!s->metadata.animation_ignored) {
        for (size_t i = 0; i < s->anim_stacks.count; i++) {
            const ufbx_anim_stack *stack = s->anim_stacks.data[i];
            /* Keep duplicate names so the importer can report ambiguous takes. */
            if (take && (stack->name.length != take->name.length ||
                         memcmp(stack->name.data, take->name.data, take->name.length))) continue;
            add_clip(f, s, stack);
        }
    }
    if (!s->metadata.geometry_ignored) {
        say(f, t, ",\"fbx\":{");
        add_materials(f, s);
        add_pictures(f, s, file, length);
        say(f, t, "}");
    }
    struct { const char *name; const Text *text; } lists[] = { { "meshes", &f->meshes }, { "skins", &f->skins }, { "animations", &f->clips }, { "accessors", &f->accessors }, { "bufferViews", &f->views } };
    for (size_t i = 0; i < sizeof lists / sizeof *lists; i++) {
        say(f, t, ",\"");
        say(f, t, lists[i].name);
        say(f, t, "\":[");
        put(f, t, lists[i].text->at, lists[i].text->size);
        say(f, t, "]");
    }
    say(f, t, ",\"buffers\":[{\"byteLength\":");
    say_whole(f, t, f->data.size);
    say(f, t, "}]}");
}

/* Says why a file can't be read. */
static void say_why(const ufbx_error *e, char *why, size_t room) {
    if (e->type == UFBX_ERROR_EMPTY_FILE || e->type == UFBX_ERROR_TRUNCATED_FILE) snprintf(why, room, "the end of it is missing. Copy or download it again");
    else if (e->type == UFBX_ERROR_UNRECOGNIZED_FILE_FORMAT) snprintf(why, room, "it is not an FBX file");
    else if (e->type == UFBX_ERROR_UNSUPPORTED_VERSION) snprintf(why, room, "version %s of FBX can't be read. Export it as FBX 2014 or newer", e->info);
    else if (e->type == UFBX_ERROR_OUT_OF_MEMORY || e->type == UFBX_ERROR_MEMORY_LIMIT) snprintf(why, room, "it is damaged, or too large to read");
    else snprintf(why, room, "it is damaged: %s", e->description.data);
}

/* Reads a file. Returns 0 and writes why into `why` when it can't be read. */
uint64_t ichor_fbx_open(const uint8_t *bytes, size_t length, uint8_t *why, size_t room, int32_t bind, int32_t meshes, int32_t clips,
                        const uint8_t *name, size_t name_size) {
    ufbx_load_opts o = { 0 };
    o.ignore_geometry = !meshes;
    o.ignore_embedded = !meshes;
    o.ignore_animation = !clips;
    o.temp_allocator.memory_limit = MOST_MEMORY;
    o.result_allocator.memory_limit = MOST_MEMORY;
    o.node_depth_limit = DEEPEST;
    o.file_format = UFBX_FILE_FORMAT_FBX;
    o.target_axes = ufbx_axes_right_handed_y_up;
    o.target_camera_axes = ufbx_axes_right_handed_y_up;
    o.target_unit_meters = 1.0;
    o.space_conversion = UFBX_SPACE_CONVERSION_MODIFY_GEOMETRY;
    o.geometry_transform_handling = UFBX_GEOMETRY_TRANSFORM_HANDLING_MODIFY_GEOMETRY;
    o.inherit_mode_handling = UFBX_INHERIT_MODE_HANDLING_COMPENSATE;
    o.handedness_conversion_axis = UFBX_MIRROR_AXIS_X;
    o.generate_missing_normals = true;
    o.normalize_normals = true;
    o.clean_skin_weights = true;
    o.use_blender_pbr_material = true;
    memset(why, 0, room);
    ufbx_error error;
    ufbx_scene *s = ufbx_load_memory(bytes, length, &o, &error);
    if (!s) {
        say_why(&error, (char *)why, room);
        return 0;
    }
    File *f = calloc(1, sizeof *f);
    if (f) {
        if (meshes) {
            f->first_node = calloc(s->meshes.count + 1, sizeof *f->first_node);
            f->number = calloc(s->meshes.count + 1, sizeof *f->number);
            if (!f->first_node || !f->number) f->full = 1;
        }
        if (bind) bind_nodes(f, s);
        const ufbx_anim_stack *take = name_size ? ufbx_find_anim_stack_len(s, (const char *)name, name_size) : NULL;
        if (!f->full) write_file(f, s, bytes, length, take);
        free(f->rest);
        free(f->first_node);
        free(f->number);
        free_text(&f->accessors);
        free_text(&f->views);
        free_text(&f->meshes);
        free_text(&f->skins);
        free_text(&f->clips);
    }
    ufbx_free_scene(s);
    if (f && !f->full) return (uint64_t)(uintptr_t)f;
    if (f) { free(f->whole.at); free(f->data.at); free(f); }
    snprintf((char *)why, room, "it is too large");
    return 0;
}

/* The bytes of the text with `of` 0, and of the buffer with 1. */
uint64_t ichor_fbx_size(uint64_t file, int32_t of) {
    const File *f = (const File *)(uintptr_t)file;
    return of ? f->data.size : f->whole.size;
}

void ichor_fbx_copy(uint64_t file, int32_t of, uint8_t *to) {
    const File *f = (const File *)(uintptr_t)file;
    const Text *t = of ? &f->data : &f->whole;
    if (t->size) memcpy(to, t->at, t->size);
}

void ichor_fbx_drop(uint64_t file) {
    File *f = (File *)(uintptr_t)file;
    free(f->whole.at);
    free(f->data.at);
    free(f);
}
