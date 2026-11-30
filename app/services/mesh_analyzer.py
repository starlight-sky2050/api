import io
import logging
import re
from pathlib import PurePath
from typing import TypedDict

import trimesh
from PIL import Image

logger = logging.getLogger(__name__)

MODEL_FORMATS = {".glb", ".gltf", ".obj", ".stl", ".ply"}
IMAGE_FORMATS = {".png", ".jpg", ".jpeg", ".webp", ".tga"}


class AssetAnalysis(TypedDict):
    vert_count: int
    tri_count: int
    poly_count: int
    texture_resolution: str | None
    is_pot: bool


def resolution_is_pot(resolution: str) -> bool:
    match = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", resolution)
    if not match:
        return False
    width, height = (int(value) for value in match.groups())
    return all(value > 0 and value & (value - 1) == 0 for value in (width, height))


def _texture_size(mesh: trimesh.Trimesh) -> tuple[int, int] | None:
    material = getattr(mesh.visual, "material", None)
    materials = getattr(material, "materials", None) or [material]
    for item in materials:
        for attribute in ("baseColorTexture", "image"):
            image = getattr(item, attribute, None)
            if isinstance(image, Image.Image):
                return image.size
    return None


def analyze_asset(file_bytes: bytes, filename: str) -> AssetAnalysis:
    result: AssetAnalysis = {
        "vert_count": 0,
        "tri_count": 0,
        "poly_count": 0,
        "texture_resolution": None,
        "is_pot": False,
    }
    extension = PurePath(filename).suffix.lower()
    if extension not in MODEL_FORMATS | IMAGE_FORMATS:
        logger.info("Skipping analysis of unsupported asset format: %s", extension)
        return result
    try:
        if extension in IMAGE_FORMATS:
            with Image.open(io.BytesIO(file_bytes)) as image:
                width, height = image.size
        else:
            mesh = trimesh.load(io.BytesIO(file_bytes), file_type=extension[1:], force="mesh")
            result["vert_count"] = len(mesh.vertices)
            result["tri_count"] = len(mesh.faces)
            quad_count = 0
            if extension == ".obj":
                for line in file_bytes.decode("utf-8-sig", errors="replace").splitlines():
                    fields = line.partition("#")[0].split()
                    if fields and fields[0] == "f" and len(fields) == 5:
                        quad_count += 1
            result["poly_count"] = quad_count or result["tri_count"] // 2
            size = _texture_size(mesh)
            if size is None:
                return result
            width, height = size
        result["texture_resolution"] = f"{width}x{height}"
        result["is_pot"] = resolution_is_pot(result["texture_resolution"])
        return result
    except Exception:
        logger.warning("Could not analyze uploaded %s asset", extension, exc_info=True)
        return {
            "vert_count": 0,
            "tri_count": 0,
            "poly_count": 0,
            "texture_resolution": None,
            "is_pot": False,
        }
