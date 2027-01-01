"""Render a small scene without game assets and compare two builds on Mesa lavapipe.

Run from each checkout with its own build/ichor and shaders, and slangc on PATH.
    python3 tools/check_tracing.py /tmp/before
    python3 tools/check_tracing.py /tmp/after --compare /tmp/before

Use --rays for per-pass ray counts, or --bench 12 to time 12 warmed-up frames.
Use --memory to measure peak Vulkan allocations, including host-visible
buffers. It needs a C++17 compiler and the Vulkan development headers.
Use --poison on the second run to fill fresh allocations with nonzero bytes.
Use --validate to run with the Khronos validation layer and synchronization
checks. Use --case to check other scenes, --clear to start without fog and
--day to keep sunlight during the benchmark and ray counts.
Use --case indices with --memory for mixed 16-bit and 32-bit mesh indices.
Use --case ground to sample the ground distance map around walls and posts.
Use --case textures with Pillow for odd and single-row mips and BC7 packing.
Use --case cutouts with Pillow for masked and blended triangles in front of mirrors.
Use --case wind with Pillow for moving leaves, cloth and a breathing body.
After tools/people.py, use --case figures to test changing poses and levels
of detail or --case portrait for close views of skin and hair in changing light.
Use --case cutout-figures with the same assets to include large masked
triangles whose solid stand-ins have to share a scene with animated figures.
With --case fabric, use the same assets/fabrics in both checkouts. Optional
thread maps for wool, leather and denim affect the comparison.
The cases of VEILS have cloth between a light and a white wall in a black
tunnel. tools/check_cloth.py knows how bright that wall has to be.
Use --extended for long histories, rain and changes of scale, --changes for
abrupt and small lamp changes, --views for the renderer's debug
views and --restart to check that replaying the same commands is deterministic.
Use --photo to take a three-sample photo and resume tracing, also at a
coarser scale with --extended. Use --runs 3 to repeat each test in three
separate renderer processes.
On a supported card, pass its Vulkan ICD with --driver and select
--denoiser dlss or --denoiser oidn. OIDN cleans paths and photos, while
steady light only uses it for photos.
With Pillow installed, --tolerance PIXELS LEVELS reports differences and
allows up to PIXELS changed pixels per image, each by at most LEVELS on
an 8-bit channel. Replays and repeated runs must still match exactly.
For the steady-light regression, use the same script from both checkouts.
    check=/path/to/tools/check_tracing.py
    opts="--mode steady --denoiser both --extended --changes --views --memory"
    python3 "$check" /tmp/original $opts
    python3 "$check" /tmp/candidate $opts --compare /tmp/original --restart --runs 3

Use the same scene, frames, size, driver and denoisers on both runs. Cold
shader compilation takes several minutes. CPU timings here do not predict
frame rates on graphics cards.
"""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import struct
import subprocess


PEOPLE = ("figures", "portrait", "cutout-figures")
CUTOUTS = ("cutouts", "cutout-figures")

# Cloth in a black tunnel, in meters: a round lamp at LAMP, up to three sheets across the whole tunnel, and the wall at its end. Nothing
# else gives light back, so the light on the wall can be worked out.
TUNNEL = dict(wide=3., high=3., back=1., wall=-2.5)
LAMP, LAMP_RADIUS = (.15, 1.6, 0.), .1
SHEETS = [(-1., (.8, .3, .25)), (-1.05, (.8, .7, .2)), (-1.1, (.3, .5, .8))]
# The sheet that lies on the lamp, so far from its glass.
SHROUD_GAP = .001
WALL_COLOR, WALL_ROUGH = (.5, .5, .5), .3
# The share of light that sheets of no fabric pass on to all sides of their other side.
SHEET_PASSES = .45
# Sheets of a tunnel, or None where the scene is another one.
VEILS = {"open": 0, "veil": 1, "veils": 2, "veils3": 3, "shroud": 0, "gauze": 1, "gauze2": 2, "gauze3": 3, "cocoon": 0, "cotton": 1, "silks": 3, "billow": 0,
         "furnace": None, "bleached": None, "shade": None, "sunny": None, "card": None}
# What sheets are woven of. Black linen only lets light through between its threads.
WOVEN = {"gauze": "linen", "gauze2": "linen", "gauze3": "linen", "cocoon": "linen", "cotton": "cotton", "silks": "silk", "bleached": "cotton", "billow": "cotton"}
BLACK = ("gauze", "gauze2", "gauze3", "cocoon")


def ball(center, radius, steps=3):
    """The corners and triangles of a round thing, from the 20 sides of an icosahedron."""
    g = (1 + 5 ** .5) / 2
    points = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
    sides = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]

    def unit(p):
        far = sum(v * v for v in p) ** .5
        return tuple(v / far for v in p)

    points = [unit(p) for p in points]
    for _ in range(steps):
        middles, finer = {}, []

        def middle(a, b):
            key = min(a, b), max(a, b)
            if key not in middles:
                middles[key] = len(points)
                points.append(unit([u + v for u, v in zip(points[a], points[b])]))
            return middles[key]

        for a, b, c in sides:
            d, e, f = middle(a, b), middle(b, c), middle(c, a)
            finer += [(a, d, f), (b, e, d), (c, f, e), (d, e, f)]
        sides = finer
    return [tuple(c + radius * v for c, v in zip(center, p)) for p in points], points, sides


def veil(case, shape):
    """Scenes whose light can be worked out by hand: see `tools/check_cloth.py`."""
    wide, high, back, wall = TUNNEL["wide"], TUNNEL["high"], TUNNEL["back"], TUNNEL["wall"]

    def black(center, size, emission=None):
        shape(*box_shape(center, size), (0, 0, 0), .9, emission=emission, specular=0)

    def sheet(corners, color, matter=None):
        normal = (0, 1, 0) if case == "shade" else (0, 0, 1)
        shape(corners, [normal] * 4, [(0, 1, 2), (0, 2, 3)], (0, 0, 0) if case in BLACK else color, .9, specular=0, cloth=True, matter=matter, fabric=WOVEN.get(case))

    if case in ("shade", "sunny", "card"):
        # A well that the sun shines into, one meter deep. Its lid is cloth, or open, or white.
        for x, z, w, d in [(-1.55, 0, .1, 3.2), (1.55, 0, .1, 3.2), (0, -1.55, 3.2, .1), (0, 1.55, 3.2, .1)]:
            black((x, .5, z), (w, 1, d))
        lid = [(-1.5, 1, 1.5), (1.5, 1, 1.5), (1.5, 1, -1.5), (-1.5, 1, -1.5)]
        if case == "shade":
            sheet(lid, SHEETS[0][1])
        floor = 1 if case == "card" else 0
        shape([(x, floor, z) for x, _, z in lid], [(0, 1, 0)] * 4, [(0, 1, 2), (0, 2, 3)], WALL_COLOR, WALL_ROUGH, specular=0)
        return
    glow = [1, 1, 1] if case in ("furnace", "bleached") else None
    x, y, long, middle = wide / 2, high / 2, back - wall, (back + wall) / 2
    for center, size in [((-x - .05, y, middle), (.1, high, long)), ((x + .05, y, middle), (.1, high, long)), ((0, -.05, middle), (wide, .1, long)),
                         ((0, high + .05, middle), (wide, .1, long)), ((0, y, back + .05), (wide, high, .1))]:
        black(center, size, glow)
    across = [(-x, 0), (x, 0), (x, high), (-x, high)]
    if case in ("furnace", "bleached"):
        # Light of the same strength from all sides. A sheet in it may never look brighter than that.
        black((0, y, wall - .05), (wide, high, .1), glow)
        sheet([(u / 3, 1 + v / 3, SHEETS[0][0]) for u, v in across], (.9, .9, .9))
        return
    shape([(u, v, wall) for u, v in across], [(0, 0, 1)] * 4, [(0, 1, 2), (0, 2, 3)], WALL_COLOR, WALL_ROUGH, specular=0)
    shape(*ball(LAMP, LAMP_RADIUS), (0, 0, 0), .9, emission=[1, 1, 1], specular=0)
    if case in ("shroud", "cocoon"):
        shape(*ball(LAMP, LAMP_RADIUS + SHROUD_GAP), (0, 0, 0) if case in BLACK else SHEETS[0][1], .9, specular=0, cloth=True, fabric=WOVEN.get(case))
    if case == "billow":
        # A hem that wind swings, whose shadow moves over the wall.
        corners, normals, sides = box_shape((0, 1.6, SHEETS[0][0]), (2.4, .5, .004))
        shape([p for p in corners], normals, sides, SHEETS[0][1], .9, specular=0, cloth=True, matter="awning", fabric=WOVEN[case])
    for z, color in SHEETS[:VEILS[case]]:
        sheet([(u, v, z) for u, v in across], color)


def box_shape(center, size):
    vertices, normals, sides = [], [], []
    for axis in range(3):
        for sign in (-1, 1):
            normal = [0, 0, 0]
            normal[axis] = sign
            i = len(vertices)
            sides += [(i, i + 1, i + 2), (i + 2, i + 3, i)]
            for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                v = normal.copy()
                v[(axis + 1) % 3] = x
                v[(axis + 2) % 3] = y * sign
                vertices.append([p + c * r / 2 for p, c, r in zip(center, v, size)])
                normals.append(normal)
    return vertices, normals, sides


def scene(folder, case):
    """Matte surfaces, a metal box and mirror, and an area light."""
    data = bytearray()
    views, accessors, materials, nodes, meshes = [], [], [], [], []

    def add(values, fmt, kind):
        start = len(data)
        for value in values:
            data.extend(struct.pack("<" + fmt, *value))
        views.append(dict(buffer=0, byteOffset=start, byteLength=len(data) - start))
        accessors.append(dict(bufferView=len(views) - 1, componentType=5125 if fmt == "I" else 5126,
                              count=len(values), type=kind, min=list(map(min, zip(*values))),
                              max=list(map(max, zip(*values)))))
        return len(accessors) - 1

    def box(center, size, color, rough=.6, metal=0, emission=None):
        material = dict(pbrMetallicRoughness=dict(baseColorFactor=[*color, 1], metallicFactor=metal,
                                                 roughnessFactor=rough))
        if emission:
            material.update(emissiveFactor=emission, extensions=dict(KHR_materials_emissive_strength=dict(emissiveStrength=10.)))
        materials.append(material)
        vertices, normals, sides = box_shape(center, size)
        place(vertices, normals, sides, f"box{len(nodes)}")
        return vertices

    def place(vertices, normals, sides, name):
        attributes = dict(POSITION=add(vertices, "fff", "VEC3"), NORMAL=add(normals, "fff", "VEC3"))
        meshes.append(dict(primitives=[dict(attributes=attributes, indices=add([(i,) for side in sides for i in side], "I", "SCALAR"),
                                            material=len(materials) - 1)]))
        nodes.append(dict(mesh=len(meshes) - 1, name=name))

    def shape(vertices, normals, sides, color, rough, emission=None, specular=1, cloth=False, matter=None, fabric=None):
        """A mesh of its own, whose surface mirrors `specular` of what others do. Light shines through `cloth`, as much as the fabric lets it."""
        material = dict(doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[*color, 1], metallicFactor=0, roughnessFactor=rough),
                        extensions=dict(KHR_materials_specular=dict(specularFactor=specular)))
        if emission:
            material["emissiveFactor"] = emission
            material["extensions"]["KHR_materials_emissive_strength"] = dict(emissiveStrength=10.)
        if cloth:
            material["extensions"]["KHR_materials_diffuse_transmission"] = dict(diffuseTransmissionFactor=SHEET_PASSES)
        if matter or fabric:
            material["extras"] = {k: v for k, v in (("is", matter), ("fabric", fabric)) if v}
        materials.append(material)
        place(vertices, normals, sides, f"shape{len(nodes)}")

    def write():
        (folder / "scene.bin").write_bytes(data)
        model = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=list(range(len(nodes))))],
                     meshes=meshes, nodes=nodes, materials=materials, buffers=[dict(uri="scene.bin", byteLength=len(data))],
                     bufferViews=views, accessors=accessors)
        if case in ("wind", *CUTOUTS):
            model.update(images=[dict(uri="pattern.png")], textures=[dict(source=0)])
        if case == "textures":
            model.update(images=[dict(uri=f"texture-{i}.png") for i in range(len(pictures))],
                         textures=[dict(source=i) for i in range(len(pictures))])
        (folder / "scene.gltf").write_text(json.dumps(model))

    if case in VEILS:
        veil(case, shape)
        write()
        return
    box((0, -.1, 0), (12, .2, 12), (.45, .44, .4))
    box((0, 2, -3), (12, 4, .2), (.55, .53, .45))
    box((-3, 2, 0), (.2, 4, 6), (.6, .12, .1))
    box((3, 2, 0), (.2, 4, 6), (.1, .36, .15))
    box((-.85, .65, 0), (1.2, 1.3, 1.2), (.08, .15, .65), .37)
    box((1.05, 1, -1.2), (1, 2, 1), (.85, .76, .42), .07, 1)
    box((.4, 2.95, .4), (1.6, .18, .9), (1, 1, 1), .5, 0, None if case == "unlit" else [1, .83, .5])
    box((0, 1.4, -2.8), (.7, 1.6, .1), (.82, .83, .87), .04, 1)
    if case == "wind":
        # Different UVs at coincident positions, and two copies of the same plant.
        from PIL import Image

        pattern = Image.new("RGB", (4, 4))
        pattern.putdata([(60 + x * 65, 255 - y * 60, 160) for y in range(4) for x in range(4)])
        pattern.save(folder / "pattern.png")
        for center, size, matter in [
            ((-.67, 1.5, 1.2), (.26, .47, .03), "leaves"),
            ((.1, 2.06, .94), (2.4, .32, .02), "awning"),
            ((.68, .82, 1.15), (.45, 1.64, .42), "plain"),
        ]:
            corners = box(center, size, (.9, .9, .9))
            top, foot = center[1] + size[1] / 2, center[1] - size[1] / 2
            attributes = meshes[-1]["primitives"][0]["attributes"]
            attributes["TEXCOORD_0"] = add([(0, 0), (1, 0), (1, 1), (0, 1)] * 6, "ff", "VEC2")
            materials[-1]["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=0)
            materials[-1]["extras"] = {"is": matter}
            if matter == "leaves":
                # One leaf, held at the middle of its lower edge.
                attributes["_PIVOT"] = add([(center[0], foot, center[2])] * len(corners), "fff", "VEC3")
                nodes[-1]["extras"] = dict(wind=dict(moves="leans", root=[center[0], foot, center[2]], reach=size[1]))
                nodes.append(dict(mesh=len(meshes) - 1, name="copy", translation=[.45, -.1, .12], extras=nodes[-1]["extras"]))
            elif matter == "awning":
                # A hem that its upper edge holds, with the free side to the front.
                attributes["_PIVOT"] = add([(x, top, z) for x, _, z in corners], "fff", "VEC3")
                attributes["_ALONG"] = add([(-1, 0, 0) if y < center[1] else (0, 0, 0) for _, y, _ in corners], "fff", "VEC3")
            else:
                nodes[-1]["extras"] = dict(alive=dict(hips=[center[0], .87, center[2]], neck=[center[0], 1.4, center[2]]))
    if case == "textures":
        from PIL import Image

        # 33 texels need nine BC7 blocks in a single row. The normal
        # map also halves to a single row, and roughness loses its top mip.
        pictures = [(33, 1), (1, 65), (129, 3), (1031, 67), (1, 1)]
        uv = add([(0, 0), (1, 0), (1, 1), (0, 1)] * 6, "ff", "VEC2")
        for i, (w, h) in enumerate(pictures):
            image = Image.new("RGB", (w, h))
            image.putdata([((x * 37 + y * 7) % 256, (x * 11 + y * 41) % 256, 226)
                           for y in range(h) for x in range(w)])
            image.save(folder / f"texture-{i}.png")
            meshes[i]["primitives"][0]["attributes"]["TEXCOORD_0"] = uv
            if i == 2:
                materials[i]["normalTexture"] = dict(index=i)
            else:
                field = "metallicRoughnessTexture" if i == 3 else "baseColorTexture"
                materials[i]["pbrMetallicRoughness"][field] = dict(index=i)
    if case in CUTOUTS:
        from PIL import Image

        pattern = Image.new("RGBA", (64, 64))
        pattern.putdata([(100 + x * 2, 180, 215 - y * 2, (0, 96, 255, 255)[(x // 8 + y // 8) % 4])
                         for y in range(64) for x in range(64)])
        pattern.save(folder / "pattern.png")
        uv = add([(0, 0), (1, 0), (1, 1), (0, 1)] * 6, "ff", "VEC2")
        for x, mode in [(-.68, "MASK"), (.68, "BLEND")]:
            box((x, 1.45, 1.1), (1.14, 1.6, .02), (1, 1, 1))
            materials[-1]["alphaMode"] = mode
            materials[-1]["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=0)
            meshes[-1]["primitives"][0]["attributes"]["TEXCOORD_0"] = uv
    if case == "indices":
        # Three odd-length ranges. Truncating the wide index to 16 bits would
        # collapse the middle triangle. One index fits the short format exactly.
        for i, last in enumerate((65535, 65536, 2)):
            x = i - 1
            vertices = [(x - .43, .2, 1.25), (x + .43, .2, 1.25)] + [(x, 1.65, 1.25)] * (last - 1)
            positions = add(vertices, "fff", "VEC3")
            normals = add([(0, 0, 1)] * len(vertices), "fff", "VEC3")
            indices = add([(0,), (1,), (last,)], "I", "SCALAR")
            primitive = dict(attributes=dict(POSITION=positions, NORMAL=normals), indices=indices, material=2 + i)
            meshes.append(dict(primitives=[primitive]))
            nodes.append(dict(mesh=len(meshes) - 1, name=f"triangle{i}"))
    if case in PEOPLE:
        # Two different poses and distances, sharing the same rig.
        for i, (x, z) in enumerate([(.1, 2.2), (-1.35, 1.35)]):
            nodes.append(dict(name=f"figure{i}", translation=[x, 0, z], rotation=[0, 1, 0, 0],
                              extras=dict(person="Business_Female_02", clip="walk_neutral_01",
                                          time=.4 * i, pace=1.0)))
    if case == "ground":
        materials[0]["extras"] = {"is": "ground", "like": "stone"}
        box((.2, .25, 1.35), (.18, .5, .18), (.36, .38, .42))
    if case == "fabric":
        # Woven cloth, leather and untextured surfaces in the same frame.
        materials[1]["extras"] = dict(fabric="wool", threads="hang")
        materials[2]["extras"] = dict(fabric="leather", threads="hang")
        materials[4]["extras"] = dict(fabric="denim", threads="hang")
    if case in ("coat", "glass"):
        # Clearcoat can reflect twice even without glass or water.
        materials[-1]["extensions"] = dict(KHR_materials_clearcoat=dict(clearcoatFactor=1, clearcoatRoughnessFactor=.05))
    if case == "glass":
        # Solid glass with several small lights.
        box((.85, 1.2, .5), (1.25, 2.4, .02), (.9, .92, .99), .02)
        materials[-1]["extensions"] = dict(KHR_materials_transmission=dict(transmissionFactor=1))
        box((-.5, 1.1, 1), (.55, 1.2, .4), (.6, .95, .85), .04)
        materials[-1]["extensions"] = dict(KHR_materials_transmission=dict(transmissionFactor=1),
                                           KHR_materials_volume=dict(thicknessFactor=.25, attenuationDistance=2))
        for i in range(7):
            box((.75 * (i - 3), 2.35, -2.5), (.08, .08, .08), (1, 1, 1), .5, 0, [.4, .6, 1])
    if case in ("lamps", "many"):
        # Exercise an uneven search range and the 32-lamp limit per cell.
        for i in range(9 if case == "lamps" else 27):
            box((.6 * (i % 9 - 4), 2.35, -2.5 + i // 9), (.08, .08, .08),
                (1, 1, 1), .5, 0, [.4, .6, 1])
    if case == "vessels":
        # More solid glass objects than can have their caustics updated at once.
        for i in range(9):
            box((.54 * (i - 4), .34, 1.45), (.26, .68, .26), (.85, .95, 1), .03)
            materials[-1]["extensions"] = dict(KHR_materials_transmission=dict(transmissionFactor=1),
                                               KHR_materials_volume=dict(thicknessFactor=.2, attenuationDistance=2))
            nodes[-1]["extras"] = dict(vessel=True)
    write()


def build_layer(folder):
    layer = folder / "memory_layer"
    layer.mkdir()
    source = Path(__file__).with_name("trace_memory.cpp")
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-fPIC", "-shared", "-O2",
                    str(source), "-o", str(layer / "memory.so")], check=True)
    manifest = dict(file_format_version="1.1.2",
                    layer=dict(name="VK_LAYER_ICHOR_memory", type="GLOBAL", library_path="./memory.so",
                               api_version="1.3.0", implementation_version="1", description="Ichor allocation counts"))
    (layer / "memory.json").write_text(json.dumps(manifest))


def driver_env(args, out):
    driver = str(args.driver.resolve())
    env = dict(os.environ, VK_DRIVER_FILES=driver, VK_ICD_FILENAMES=driver, LP_NUM_THREADS="1")
    layers = []
    if args.memory:
        env.update(VK_ADD_LAYER_PATH=str(out.parent / "memory_layer"), ICHOR_TRACE_MEMORY=str(out / "memory.json"))
        layers.append("VK_LAYER_ICHOR_memory")
        if args.poison:
            env["ICHOR_TRACE_POISON"] = "1"
        else:
            env.pop("ICHOR_TRACE_POISON", None)
    if args.validate:
        layers.append("VK_LAYER_KHRONOS_validation")
        env.update(VK_LAYER_SETTINGS_PATH=str(out),
                   VK_LAYER_ENABLES="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT")
        (out / "vk_layer_settings.txt").write_text(
            f"khronos_validation.log_filename = {out / 'validation.log'}\n"
            "khronos_validation.debug_action = VK_DBG_LAYER_ACTION_LOG_MSG\n"
            "khronos_validation.report_flags = error\n")
    if layers:
        env["VK_INSTANCE_LAYERS"] = os.pathsep.join(layers)
    return env


def render(folder, mode, denoiser, args, run_number):
    label = f"{mode}-{denoiser}" if args.denoiser == "both" else mode
    original = label
    if run_number > 1:
        label += f"-run{run_number}"
    out = folder / label
    out.mkdir()
    settings = {k: getattr(args, k) for k in ("case", "size", "detail", "clear", "day", "extended", "changes", "weather", "motion", "photo")}
    settings.update(mode=mode, denoiser=denoiser)
    (out / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    if args.compare and run_number == 1:
        reference = args.compare / original
        saved = reference / "settings.json"
        if saved.exists():
            expected = json.loads(saved.read_text())
            expected.setdefault("weather", False)
            expected.setdefault("motion", False)
            expected.setdefault("photo", False)
            different = [key for key in settings if settings[key] != expected[key]]
            if different:
                raise SystemExit(f"{label} differs from reference settings in {', '.join(different)}")
        elif (reference / "run.txt").exists():
            first = (reference / "run.txt").read_text().splitlines()[0]
            if (first == "set fog=0") != args.clear:
                raise SystemExit(f"{label} and its reference need the same --clear setting")
    commands = []
    frames = [("start", 1, ""), ("still", 7, ""), ("moved", 2, "go right=0.3"), ("night", 2, "set look=night")]
    if args.clear:
        frames[0] = ("start", 1, "set fog=0")
    if args.day:
        frames[3] = ("day", 2, "set sun.height=65 sun.heading=140")
    if args.case == "wind":
        frames.extend([("gust", 3, "set wind=24"), ("calm", 6, "set wind=0"),
                       ("closer", 2, "go forward=1"), ("breeze", 3, "set wind=12")])
    elif args.case in ("figures", "cutout-figures"):
        frames.extend([("close", 2, "go forward=1"), ("distant", 3, "go forward=-8"),
                       ("back", 3, "go forward=7"), ("pose", 2, "person 0 clip=act_dance")])
    elif args.case == "portrait":
        # Bring the skin scattering profile above pixel size, then change
        # which side of the face is lit and whether the sun is behind it.
        frames = [("wide", 1, "set sun.height=55 sun.heading=140" + (" fog=0" if args.clear else "")),
                  ("closer", 1, "go forward=1 right=0.10"), ("face", 4, "set fov=14"), ("still", 6, ""),
                  ("ear", 2, "set sun.heading=235 sun.height=23"), ("side", 2, "go right=0.05"),
                  ("behind", 3, "set sun.height=35 sun.heading=320"),
                  ("shallow", 3, "set sun.heading=90 sun.height=7"),
                  ("eyes", 2, "set fov=10"), ("cloudy", 3, "set clouds=1"),
                  ("day", 4, "set clouds=0 sun.heading=210 sun.height=70") if args.day else ("night", 4, "set look=night"),
                  ("open", 3, "set fov=32")]
    if args.extended:
        frames.extend([("settled", 28, ""), ("small", 3, "set upscale=1.5 fog=0"),
                       ("rain", 4, "set upscale=2.5 rain=0.7 fog=0.01"),
                       ("full", 4, "set upscale=1 rain=0 fog=0.0003")])
    if args.changes:
        # Reproject across sharp light changes, including an unlit frame.
        frames.extend([("dim", 1, "set lamps=0.12 warmth=1"), ("off", 1, "set lamps=0"),
                       ("on", 1, "set lamps=3 warmth=0"), ("after", 5, "set lamps=1"),
                       # 6% triggers watch_lamps but stays below the full relight threshold.
                       ("flicker", 1, "set lamps=1.06"), ("restored", 3, "set lamps=1")])
    if args.weather:
        frames.extend([("overcast", 1, "set clouds=0.5 wind=0"), ("calm", 4, ""),
                       ("shift", 2, "go right=0.2"), ("breeze", 3, "set wind=10"),
                       ("less", 1, "set clouds=0.49"), ("clear", 2, "set clouds=0"),
                       ("overcast-again", 3, "set clouds=0.45 wind=0"),
                       # Move through the transition to a low sheet, let a whole
                       # map finish, then cross a shadow-map center in still air.
                       ("sheet", 1, "set clouds=0.82"), ("sheet-blend", 18, ""),
                       ("closed", 2, "set clouds=1"), ("far", 2, "go right=17"),
                       ("back", 2, "go right=-17")])
    if args.motion:
        # Check a moving reflection, pure rotation and the first frame back
        # after disabling both depth of field and motion blur.
        frames.extend([("near", 3, "set focus=0.45 aperture=1 shutter=0.015"),
                       ("throw", 2, "throw steel speed=5 up=1"), ("flight", 6, ""),
                       ("turn", 1, "look right=8 up=3"), ("zoom", 2, "set fov=48 roll=2"),
                       ("pinhole", 1, "set aperture=0 shutter=0"),
                       ("focus", 1, "set focus=1.5 aperture=2 shutter=0.008"),
                       ("track", 4, "go forward=0.2")])
        if args.extended:
            # Compare a newly visible wall with the same view after the lighting cells have accumulated samples.
            frames.extend([("wall", 2, "look right=52"), ("wall-settled", 32, ""), ("return", 2, "look right=-52")])
    shots = []

    def capture(name, command, prefix=""):
        image = Path(label) / f"{prefix}{name}.png"
        shots.append((image, Path(original) / f"{name}.png"))
        path = json.dumps(str(folder / image), ensure_ascii=False)
        commands.append(f"{command} out={path}")

    for repeat in range(3 if args.restart else 1):
        prefix = f"repeat{repeat}-" if repeat else ""
        if repeat:
            commands.append("restart")
        for i, (name, steps, change) in enumerate(frames):
            if change:
                commands.append(change)
            commands.append(f"step frames={steps}")
            capture(name, "shot", prefix)
            if args.photo and (name == "small" or i == len(frames) - 1):
                capture(f"{name}-photo", "photo samples=3", prefix)
                commands.append("step frames=2")
                capture(f"{name}-resumed", "shot", prefix)
    if args.views:
        for view in ["input", "depth", "normal", "diffuse", "specular", "roughness", "motion", "copies", "reach"]:
            capture(view, f"shot view={view}")
    if args.bench or args.rays:
        commands.append("step frames=12")
    if args.rays:
        commands.append("stats rays=1 out=" + json.dumps(str(out / "stats.json"), ensure_ascii=False))
    if args.bench:
        commands.append(f"bench frames={args.bench}")
    commands.append("quit")
    script = out / "run.txt"
    script.write_text("\n".join(commands) + "\n")
    env = driver_env(args, out)
    run = subprocess.run(["./build/ichor", "serve", f"name=trace{os.getpid()}", f"people={2 if args.case in PEOPLE else 0}",
                          f"scene={folder}/scene.gltf", f"light={mode}", f"size={args.size}", "upscale=1",
                          f"denoiser={denoiser}", f"detail={args.detail}", "without=window", "dlss5=0", f"run={script}"], env=env,
                         stdout=subprocess.PIPE, text=True)
    if run.returncode:
        (out / "responses.log").write_text(run.stdout)
        missing = next((p.name for p, _ in shots if not (folder / p).exists()), None)
        where = f"before {missing}" if missing else "after the last screenshot"
        print(f"{label} stopped {where}. See {script} and {out / 'responses.log'}", flush=True)
        run.check_returncode()
    if args.validate:
        log = out / "validation.log"
        if not log.exists():
            raise RuntimeError("Missing validation log. Check that VK_LAYER_KHRONOS_validation is installed")
        if log.stat().st_size:
            raise RuntimeError(f"Vulkan validation reported errors in {log}")
    if args.memory:
        memory = json.loads((out / "memory.json").read_text())
        if not memory["allocations"]:
            raise RuntimeError("No Vulkan allocations reported")
        print(f"{label} peak {memory['peak_bytes']:,} bytes, {memory['device_waits']} device waits, "
              f"{memory['image_clears']} image clears, {memory['buffer_fills']} buffer fills, "
              f"{memory['live_at_close']} allocations live at close")
        print(f"{label} {memory['frame_writes']} frame descriptor writes, {memory['pushes']} push constant updates")
        print(f"{label} {memory['pipelines']} compute pipelines, "
              f"{memory['scene_builds']} scene builds, {memory['scene_updates']} scene refits, "
              f"{memory['buffer_copies']} buffer copies totaling {memory['copied_bytes']:,} bytes")
        if args.case == "indices":
            print(f"{label} triangles built with 16-bit indices {memory['triangles16']}, 32-bit {memory['triangles32']}")
        if args.case in PEOPLE or args.case == "wind":
            print(f"{label} {memory['mesh_builds']} mesh builds, {memory['mesh_updates']} mesh refits")
            if not memory["mesh_updates"]:
                raise RuntimeError("The scene did not exercise any mesh refits")
        if args.poison:
            print(f"{memory['poisoned']} of {memory['allocations']} allocations filled with nonzero bytes")
            if not memory["poisoned"]:
                raise RuntimeError("No host-visible coherent memory could be filled")
        if args.validate and memory["live_at_close"]:
            raise RuntimeError("Vulkan device memory leaked at shutdown")
    for line in run.stdout.splitlines():
        response = json.loads(line)
        if not response.get("ok"):
            raise RuntimeError(line)
        if "median_ms" in response:
            (out / "bench.json").write_text(json.dumps(response, indent=2) + "\n")
            print(f"{label} on {args.driver.name}, {args.bench} frames at {args.size}, median {response['median_ms']} ms")
    if args.bench and not (out / "bench.json").exists():
        raise RuntimeError("No benchmark results returned")
    if args.rays:
        stats = json.loads((out / "stats.json").read_text())
        counts = {step["step"]: step["rays"] for step in stats["steps"] if "rays" in step}
        if not counts.get("see"):
            raise RuntimeError(f"No primary rays reported in {out}")
        print(f"{label} on {stats['card']} with {stats['lamps']} lamps, {sum(counts.values())} rays per frame", counts)
        if args.case in CUTOUTS:
            tested = sum(step.get("holes_looked_at", 0) for step in stats["steps"])
            print(f"{label} tested {tested:,} masked or blended triangles")
    return shots


def pixel_difference(before, after):
    """Count a changed pixel once even if all of its channels changed."""
    from functools import reduce
    from PIL import Image, ImageChops

    with Image.open(before) as a, Image.open(after) as b:
        if a.size != b.size or a.mode != b.mode or a.mode not in ("RGB", "RGBA", "L"):
            raise ValueError(f"Images differ in size or format, or use an unsupported format in {after}")
        channels = ImageChops.difference(a, b).split()
        largest = reduce(ImageChops.lighter, channels)
        return a.width * a.height - largest.histogram()[0], largest.getextrema()[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path, help="new output folder")
    parser.add_argument("--compare", type=Path, help="previous run on the same driver")
    parser.add_argument("--tolerance", nargs=2, type=int, metavar=("PIXELS", "LEVELS"),
                        help="limits per reference image for changed pixels and channel difference (requires Pillow)")
    drivers = sorted(Path("/usr/share/vulkan/icd.d").glob("lvp_icd*.json"))
    parser.add_argument("--driver", type=Path, default=drivers[0] if drivers else None)
    parser.add_argument("--case", choices=["room", "ground", "textures", "cutouts", "glass", "coat", "fabric", "wind", *PEOPLE, "indices", "unlit", "lamps", "many", "vessels", *VEILS], default="room")
    parser.add_argument("--mode", choices=["steady", "paths"], help="only run one lighting mode")
    parser.add_argument("--size", default="160x96", help="output and initial trace size (WIDTHxHEIGHT)")
    parser.add_argument("--denoiser", choices=["own", "learned", "both", "dlss", "oidn"], default="own")
    parser.add_argument("--detail", choices=["low", "high"], default="high")
    parser.add_argument("--runs", type=int, default=1, help="independent renderer processes per configuration")
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--changes", action="store_true", help="vary lamp brightness and warmth")
    parser.add_argument("--clear", action="store_true", help="start without fog")
    parser.add_argument("--day", action="store_true", help="rotate the sun instead of switching to night")
    parser.add_argument("--weather", action="store_true", help="vary cloud cover, wind and camera position")
    parser.add_argument("--motion", action="store_true", help="throw a steel ball, turn and change focus and zoom")
    parser.add_argument("--memory", action="store_true", help="measure Vulkan allocations and device waits")
    parser.add_argument("--poison", action="store_true", help="prefill fresh coherent memory (implies --memory)")
    parser.add_argument("--validate", action="store_true", help="enable Vulkan synchronization validation")
    parser.add_argument("--views", action="store_true")
    parser.add_argument("--photo", action="store_true", help="take a photo and check the return to tracing")
    parser.add_argument("--restart", action="store_true", help="replay the sequence twice and compare both to the first run")
    measure = parser.add_mutually_exclusive_group()
    measure.add_argument("--rays", action="store_true")
    measure.add_argument("--bench", type=int, metavar="FRAMES", help="time full frames and individual passes")
    args = parser.parse_args()
    if args.poison:
        args.memory = True
    if args.driver is None or not args.driver.is_file():
        parser.error("pass --driver with the path to a Vulkan ICD")
    if args.bench is not None and args.bench <= 0:
        parser.error("--bench needs a positive frame count")
    if args.runs < 1:
        parser.error("--runs needs a positive process count")
    if args.tolerance:
        if not args.compare or args.tolerance[0] < 0 or not 0 <= args.tolerance[1] <= 255:
            parser.error("--tolerance needs --compare, a nonnegative pixel limit and a channel limit in 0..255")
    if args.tolerance or args.case in ("wind", "textures", *CUTOUTS):
        try:
            import PIL
        except ImportError:
            parser.error("install Pillow or use uv run --with pillow for this case or --tolerance")
    folder = args.out.resolve()
    folder.mkdir(parents=True)
    if args.memory:
        build_layer(folder)
    scene(folder, args.case)
    count = accepted = 0
    different = []
    modes = [args.mode] if args.mode else ("paths", "steady")
    denoisers = ("own", "learned") if args.denoiser == "both" else [args.denoiser]
    for run_number, mode, denoiser in product(range(1, args.runs + 1), modes, denoisers):
        for path, original in render(folder, mode, denoiser, args, run_number):
            count += 1
            image = (folder / path).read_bytes()
            if not image.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError(path)
            if path != original:
                if image != (folder / original).read_bytes():
                    different.append(str(path))
            elif args.compare and image != (args.compare / path).read_bytes():
                if args.tolerance:
                    changed, largest = pixel_difference(args.compare / path, folder / path)
                    print(f"{path} changed pixels {changed}, largest channel difference {largest}/255")
                    if changed <= args.tolerance[0] and largest <= args.tolerance[1]:
                        accepted += 1
                        continue
                different.append(str(path))
    if different:
        raise SystemExit("PNG files differ: " + ", ".join(different))
    if accepted:
        print(f"{count - accepted} PNG files match exactly, {accepted} differ within tolerance.")
    else:
        print(f"All {count} PNG files match." if args.compare else f"Rendered {count} images in {folder}.")
    if args.restart:
        print("Replayed both restarts with identical images.")
    if args.runs > 1:
        print(f"Identical images across {args.runs} renderer processes per configuration.")


if __name__ == "__main__":
    main()
