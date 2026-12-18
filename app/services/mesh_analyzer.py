import io
import logging
import re
from pathlib import PurePath
from typing import TypedDict

import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree

logger = logging.getLogger(__name__)

MODEL_FORMATS = {".glb", ".gltf", ".obj", ".stl", ".ply"}
PREVIEW_MODEL_FORMATS = {".glb", ".obj", ".stl", ".ply"}
IMAGE_FORMATS = {".png", ".jpg", ".jpeg", ".webp", ".tga"}


class AssetAnalysis(TypedDict):
    vert_count: int
    tri_count: int
    poly_count: int
    texture_resolution: str | None
    is_pot: bool


def _bake_vertex_colors(mesh: trimesh.Trimesh, filename: str) -> None:
    if not hasattr(mesh.visual, "to_color"):
        return
    try:
        colors = np.asarray(mesh.visual.to_color().vertex_colors)
        if colors.ndim == 1 and colors.size in (3, 4):
            colors = np.tile(colors, (len(mesh.vertices), 1))
        if colors.ndim != 2 or colors.shape[0] != len(mesh.vertices) or colors.shape[1] not in (3, 4):
            raise ValueError("Material did not produce one color per vertex")
    except Exception:
        logger.warning("Could not sample texture colors for %s; using the material color", filename, exc_info=True)
        material = getattr(mesh.visual, "material", None)
        color = getattr(material, "baseColorFactor", None)
        if color is None:
            color = getattr(material, "diffuse", None)
        if color is None:
            image = getattr(material, "baseColorTexture", None) or getattr(material, "image", None)
            if isinstance(image, Image.Image):
                color = np.asarray(image.convert("RGBA").resize((1, 1))).reshape(4)
        if color is None:
            color = [128, 128, 128, 255]
        colors = np.tile(color, (len(mesh.vertices), 1))
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, vertex_colors=colors)


def generate_low_poly_preview(file_bytes: bytes, filename: str, target_faces: int = 1500) -> bytes | None:
    extension = PurePath(filename).suffix.lower()
    if extension not in PREVIEW_MODEL_FORMATS:
        return None
    if target_faces < 1:
        raise ValueError("target_faces must be positive")
    try:
        mesh = trimesh.load(io.BytesIO(file_bytes), file_type=extension[1:], force="mesh")
        if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
            logger.warning("Cannot generate preview from empty mesh: %s", filename)
            return None
        _bake_vertex_colors(mesh, filename)
        mesh.merge_vertices(merge_tex=True, merge_norm=True)
        mesh.update_faces(mesh.nondegenerate_faces())
        mesh.remove_unreferenced_vertices()
        if not len(mesh.faces):
            logger.warning("Cannot generate preview from degenerate mesh: %s", filename)
            return None

        target = max(60, min(target_faces, int(len(mesh.faces) * 0.35)))
        if len(mesh.faces) > target:
            original = mesh
            simplified = None
            for aggression in (None, 10):
                try:
                    candidate = original.simplify_quadric_decimation(face_count=target, aggression=aggression)
                    if 0 < len(candidate.faces) <= target:
                        simplified = candidate
                        break
                    logger.warning("Mesh simplification did not reach the face limit for %s", filename)
                except Exception:
                    logger.warning("Mesh simplification failed for %s (aggression=%s)", filename, aggression, exc_info=True)
            if simplified is None:
                return None
            indices = cKDTree(original.vertices).query(simplified.vertices)[1]
            simplified.visual = trimesh.visual.ColorVisuals(
                mesh=simplified, vertex_colors=original.visual.vertex_colors[indices]
            )
            mesh = simplified

        # Rebuild using geometry and vertex colors only, excluding source materials and UVs.
        clean = trimesh.Trimesh(
            vertices=mesh.vertices.copy(), faces=mesh.faces.copy(),
            vertex_colors=mesh.visual.vertex_colors.copy(), process=False,
        )
        clean.remove_unreferenced_vertices()
        return clean.export(file_type="glb")
    except Exception:
        logger.warning("Could not generate sanitized preview for %s", filename, exc_info=True)
        return None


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
