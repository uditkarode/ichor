# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["pillow", "numpy"]
# ///
"""Downloads the models, materials and paintings of games/after_hours into its folder assets, 58 MB.

Run it with: uv run tools/after_hours.py
It needs bin/ichor, whose `make` downloads the models and materials from Poly Haven. The paintings are from the open collection of the
Metropolitan Museum of Art, and hang in frames from Poly Haven. All of it is CC0. What was downloaded stays in assets/cache/after_hours, 430 MB.
"""
import concurrent.futures as cf
import json
import pathlib
import shutil
import struct
import subprocess
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/after_hours"
ASSETS = ROOT / "games/after_hours/assets"

# What comes from Poly Haven, with what most of it is made of, in the words that `like` of `ichor make` takes.
MODELS = {
    "marble_bust_01": "stone", "gothic_statue": "stone", "horse_statue_01": "ceramic", "bronze_whale_statue": "metal", "bronze_ray_statue": "metal",
    "antique_estoc": "metal", "wooden_handle_saber": "metal", "kite_shield": "wood", "antique_katana_01": "metal", "ornate_medieval_dagger": "metal",
    "ornate_medieval_mace": "metal", "ornate_war_hammer": "metal", "antique_ceramic_vase_01": "ceramic", "brass_vase_02": "metal", "ceramic_vase_01": "ceramic",
    "mantel_clock_01": "wood", "Chandelier_01": "metal", "sofa_02": "fabric", "metal_office_desk": "metal", "security_camera_01": "metal",
}
FLOORS = {"herringbone_parquet": "wood", "marble_01": "stone", "floor_tiles_06": "stone"}
ONLY_PARTS = {
    "fancy_picture_frame_01": "wood", "fancy_picture_frame_02": "wood", "quatrefoil_jacquard_fabric": "fabric", "painted_plaster_wall": "plaster",
    "diagonal_parquet": "wood", "grey_cartago_03": "stone",
}
FILES = MODELS | FLOORS | ONLY_PARTS

# Name: number in the collection, meters that the canvas is wide, frame, size of the frame, and percent cut off left, top, right and bottom.
PAINTINGS = {
    "washington": (11417, 2.9, 1, 3.2, (0.6, 0.8, 0.6, 1)), "andes": (10481, 2.3, 1, 3.0, (0.8, 1, 0.8, 1)), "oxbow": (10497, 1.6, 1, 2.8, (1, 1.5, 1, 1.5)),
    "gulf_stream": (11122, 1.5, 1, 2.8, (3, 3.5, 2.5, 4)), "moonlight": (441769, 1.25, 2, 1.1, (1, 1.5, 1, 1.5)), "pareja": (437869, 0.78, 2, 1.0, (1, 1, 1, 1)),
    "aristotle": (437394, 1.1, 2, 1.2, (1, 1, 1, 1)), "rembrandt": (437397, 0.72, 2, 1.0, (3, 3, 3, 3)), "fortune_teller": (436838, 1.3, 2, 1.2, (1, 1, 1, 1)),
    "wheat_field": (436535, 1.1, 2, 1.0, (4.5, 5.5, 5, 5)), "harvesters": (435809, 1.6, 1, 2.8, (1, 1.2, 1, 1.2)), "apples": (435882, 1.0, 2, 1.0, (1.5, 1.5, 1.5, 1.5)),
    "straw_hat": (436532, 0.46, 2, 0.8, (3, 2, 3, 3.5)), "madame_x": (12127, 0.98, 1, 2.8, (10, 4.5, 10, 5)), "musicians": (435844, 1.25, 2, 1.1, (1.5, 1.5, 1.5, 1.8)),
    "vermeer": (437881, 0.5, 2, 0.75, (3, 2.5, 3, 3)),
}
# Name: what it is made from, the color that its average gets, how much of its own colors stays, pixels, and how much rougher it is.
RECOLORED = {
    "wall_green": ("quatrefoil_jacquard_fabric", "#23473b", 0, 1024, 1), "wall_red": ("quatrefoil_jacquard_fabric", "#5e131c", 0, 1024, 1),
    "wall_blue": ("quatrefoil_jacquard_fabric", "#1c2d50", 0, 1024, 1), "wall_cream": ("painted_plaster_wall", "#cdbf9f", 0.3, 2048, 1),
    "dark_parquet": ("diagonal_parquet", "#583a26", 0.55, 2048, 1.25), "vault_floor": ("grey_cartago_03", "#4a4d50", 0.15, 2048, 1),
}


def read(url: str) -> bytes:
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()


def from_poly_haven(name: str) -> pathlib.Path:
    """The folder of a model or a material, which `ichor make` puts into a game."""
    if name not in FILES:
        raise SystemExit(f"nothing says what {name} is made of. Add it to ONLY_PARTS in tools/after_hours.py, which has {', '.join(ONLY_PARTS)}")
    folder = CACHE / "game/assets" / name.lower()
    if not folder.exists():
        told = subprocess.run([ROOT / "bin/ichor", "make", f"polyhaven:{name}", f"like={FILES[name]}", f"game={CACHE / 'game'}"], cwd=ROOT, capture_output=True, text=True)
        if not folder.exists():
            raise SystemExit(f"{name} could not be downloaded: {told.stdout}{told.stderr}")
    return folder


def painting(number: int) -> Image.Image:
    file = CACHE / f"{number}.jpg"
    if not file.exists():
        about = json.loads(read(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{number}"))
        if not about["isPublicDomain"]:
            raise SystemExit(f"painting {number} is not in the public domain")
        file.write_bytes(read(urllib.parse.quote(about["primaryImage"], safe=":/%")))
    return Image.open(file).convert("RGB")


def save(picture: Image.Image, to: pathlib.Path, most: int, quality: int = 88) -> None:
    picture = picture.convert("RGB")
    picture.thumbnail((most, most), Image.LANCZOS)
    picture.save(to, quality=quality)


def copy(name: str, most: int) -> None:
    """A model or a material with pictures that are no wider than the game needs."""
    to = ASSETS / name.lower()
    shutil.rmtree(to, ignore_errors=True)
    shutil.copytree(from_poly_haven(name), to)
    for file in to.rglob("*.jpg"):
        if max(Image.open(file).size) > most:
            save(Image.open(file), file, most)


def frame_parts(gltf: dict, name: str) -> tuple:
    """The numbers of the meshes of a frame and of its canvas, and that of the picture on the canvas."""
    meshes = {n["name"]: n["mesh"] for n in gltf["nodes"] if "mesh" in n}
    for part in (name, f"{name}_canvas"):
        if part not in meshes:
            raise SystemExit(f"the model {name} has no node {part}, only {', '.join(meshes)}")
    material = gltf["materials"][gltf["meshes"][meshes[f"{name}_canvas"]]["primitives"][0]["material"]]
    if "baseColorTexture" not in material["pbrMetallicRoughness"]:
        raise SystemExit(f"the canvas of {name} has no picture that the painting could take the place of")
    return meshes[name], meshes[f"{name}_canvas"], gltf["textures"][material["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]


def pictures_on(gltf: dict, mesh: int) -> set:
    """The numbers of the pictures that the materials of a mesh have."""
    out = set()
    for p in gltf["meshes"][mesh]["primitives"]:
        m = gltf["materials"][p["material"]]
        for x in (*m["pbrMetallicRoughness"].values(), *m.values()):
            if isinstance(x, dict) and "index" in x:
                out.add(gltf["textures"][x["index"]]["source"])
    return out


def hang(name: str) -> None:
    """A painting in a frame. The middle of the frame gets as long as the painting needs it, and its corners keep their shape."""
    number, wide, frame, scale, cut = PAINTINGS[name]
    model = f"fancy_picture_frame_0{frame}"
    of = from_poly_haven(model)
    gltf = json.loads((of / "model.gltf").read_text())
    wood, cloth, shown = frame_parts(gltf, model)
    data = bytearray((of / gltf["buffers"][0]["uri"]).read_bytes())
    picture = painting(number)
    w, h = picture.size
    picture = picture.crop((round(w * cut[0] / 100), round(h * cut[1] / 100), round(w * (1 - cut[2] / 100)), round(h * (1 - cut[3] / 100))))
    high = wide * picture.height / picture.width

    def places(mesh: int, kind: str):
        a = gltf["accessors"][gltf["meshes"][mesh]["primitives"][0]["attributes"][kind]]
        view = gltf["bufferViews"][a["bufferView"]]
        step = view.get("byteStride", {"VEC2": 8, "VEC3": 12}[a["type"]])
        return a, [view.get("byteOffset", 0) + a.get("byteOffset", 0) + k * step for k in range(a["count"])]

    canvas = [struct.unpack_from("<3f", data, at) for at in places(cloth, "POSITION")[1]]
    low, top = [min(p[k] for p in canvas) for k in (0, 1)], [max(p[k] for p in canvas) for k in (0, 1)]

    def fit(v: float, axis: int, size: float) -> float:
        if v < low[axis]:
            return -size / 2 + (v - low[axis]) * scale
        if v > top[axis]:
            return size / 2 + (v - top[axis]) * scale
        return ((v - low[axis]) / (top[axis] - low[axis]) - 0.5) * size

    for mesh in (wood, cloth):
        a, all_places = places(mesh, "POSITION")
        points = []
        for at in all_places:
            x, y, z = struct.unpack_from("<3f", data, at)
            points.append((fit(x, 0, wide), fit(y, 1, high), z * scale))
            struct.pack_into("<3f", data, at, *points[-1])
        a["min"], a["max"] = [min(p[k] for p in points) for k in range(3)], [max(p[k] for p in points) for k in range(3)]
    a, corners = places(cloth, "TEXCOORD_0")
    for at, to_at in zip(places(cloth, "POSITION")[1], corners):
        x, y, _ = struct.unpack_from("<3f", data, at)
        struct.pack_into("<2f", data, to_at, x / wide + 0.5, 0.5 - y / high)
    a["min"], a["max"] = [0, 0], [1, 1]

    to = ASSETS / name
    shutil.rmtree(to, ignore_errors=True)
    (to / "textures").mkdir(parents=True)
    save(picture, to / "textures/painting.jpg", 1280, 90)
    for mesh, like in ((wood, "wood"), (cloth, "fabric")):
        for p in gltf["meshes"][mesh]["primitives"]:
            gltf["materials"][p["material"]]["extras"] = {"is": "plain", "like": like}
    on_canvas = pictures_on(gltf, cloth)
    for number, image in enumerate(gltf["images"]):
        if number == shown:
            image["uri"] = "textures/painting.jpg"
            continue
        file = of / image["uri"]
        image["uri"] = f"textures/{image['name']}.jpg"
        save(Image.open(file), to / image["uri"], 512 if number in on_canvas else 1024)
    gltf["buffers"][0]["uri"] = "model.bin"
    (to / "model.bin").write_bytes(data)
    (to / "model.gltf").write_text(json.dumps(gltf))


def recolor(name: str) -> None:
    source, color, keeps, size, rougher = RECOLORED[name]
    of, to = from_poly_haven(source), ASSETS / name
    to.mkdir(parents=True, exist_ok=True)

    def picture(kind: str) -> np.ndarray:
        return np.asarray(Image.open(of / f"{kind}.jpg").convert("RGB").resize((size, size), Image.LANCZOS), float).copy()

    own = picture("color")
    light = own @ np.array([0.2126, 0.7152, 0.0722])
    light /= light.mean()
    mean = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], float)
    out = mean * (light[..., None] * (1 - keeps) + own / own.reshape(-1, 3).mean(0) * keeps)
    shine = picture("shine")
    shine[..., 1] *= rougher
    for kind, pixels in (("color", out), ("normal", picture("normal")), ("shine", shine)):
        Image.fromarray(np.clip(pixels, 0, 255).astype("uint8")).save(to / f"{kind}.jpg", quality=90)


def main() -> None:
    (CACHE / "game/assets").mkdir(parents=True, exist_ok=True)
    (CACHE / "game/game.ts").write_text('import { game } from "ichor"\n\nexport default game({ title: "Parts", first: "none" })\n')
    # The first one alone, since it also fetches the list of all models.
    from_poly_haven(next(iter(MODELS)))
    with cf.ThreadPoolExecutor(5) as pool:
        list(pool.map(from_poly_haven, FILES))
        list(pool.map(lambda x: painting(x[0]), PAINTINGS.values()))
        list(pool.map(lambda x: copy(x, 1024), MODELS))
        list(pool.map(lambda x: copy(x, 2048), FLOORS))
        list(pool.map(hang, PAINTINGS))
        list(pool.map(recolor, RECOLORED))
    print("games/after_hours is ready: bin/ichor play game=games/after_hours")


if __name__ == "__main__":
    main()
