import base64
import io
import json
import unittest

import trimesh
from PIL import Image

from app.services.mesh_analyzer import analyze_asset

OBJ = (
    b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 2 0 0\n"
    b"f 1 2 3 4\nf 2 5 3\n"
)


class MeshAnalyzerTests(unittest.TestCase):
    def test_obj_quad_and_triangle_counts(self):
        result = analyze_asset(OBJ, "model.OBJ")
        self.assertEqual((result["vert_count"], result["tri_count"], result["poly_count"]), (5, 3, 1))
        triangles = OBJ.replace(b"f 1 2 3 4", b"f 1 2 3\nf 1 3 4")
        self.assertEqual(analyze_asset(triangles, "model.obj")["poly_count"], 1)

    def test_model_formats_and_embedded_texture(self):
        mesh = trimesh.Trimesh(
            vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
            faces=[[0, 1, 2]],
            process=False,
        )
        for extension in ("stl", "ply"):
            result = analyze_asset(mesh.export(file_type=extension), f"model.{extension}")
            self.assertEqual((result["vert_count"], result["tri_count"]), (3, 1))
            self.assertIsNone(result["texture_resolution"])
        mesh.visual = trimesh.visual.texture.TextureVisuals(
            uv=[[0, 0], [1, 0], [0, 1]],
            material=trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (16, 8))),
        )
        result = analyze_asset(mesh.export(file_type="glb"), "model.glb")
        self.assertEqual((result["vert_count"], result["tri_count"]), (3, 1))
        self.assertEqual((result["texture_resolution"], result["is_pot"]), ("16x8", True))

        parts = trimesh.exchange.gltf.export_gltf(trimesh.Scene(mesh))
        document = json.loads(parts["model.gltf"])
        for entry in document.get("buffers", []) + document.get("images", []):
            uri = entry.get("uri")
            if uri:
                entry["uri"] = "data:application/octet-stream;base64," + base64.b64encode(parts[uri]).decode()
        result = analyze_asset(json.dumps(document).encode(), "model.gltf")
        self.assertEqual((result["vert_count"], result["tri_count"]), (3, 1))
        self.assertEqual((result["texture_resolution"], result["is_pot"]), ("16x8", True))

    def test_images_and_invalid_input(self):
        for extension, image_format, size, expected in (
            ("png", "PNG", (16, 8), True),
            ("jpg", "JPEG", (12, 8), False),
            ("jpeg", "JPEG", (16, 8), True),
            ("webp", "WEBP", (16, 8), True),
            ("tga", "TGA", (16, 8), True),
        ):
            image = io.BytesIO()
            Image.new("RGB", size).save(image, format=image_format)
            result = analyze_asset(image.getvalue(), f"texture.{extension}")
            self.assertEqual(result["texture_resolution"], f"{size[0]}x{size[1]}")
            self.assertEqual(result["is_pot"], expected)
            self.assertEqual((result["vert_count"], result["tri_count"], result["poly_count"]), (0, 0, 0))
        with self.assertLogs("app.services.mesh_analyzer", level="WARNING"):
            corrupt = analyze_asset(b"not an image", "bad.png")
        self.assertIsNone(corrupt["texture_resolution"])
        self.assertEqual(corrupt["tri_count"], 0)
        with self.assertLogs("app.services.mesh_analyzer", level="INFO"):
            unsupported = analyze_asset(b"not supported", "model.fbx")
        self.assertEqual(unsupported, corrupt)


if __name__ == "__main__":
    unittest.main()
