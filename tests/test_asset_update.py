import unittest
from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.routers import asset as asset_router


class AssetUpdateTests(unittest.TestCase):
    def setUp(self):
        self.asset = SimpleNamespace(
            aid=1, owner_id=7, asset_name="Original", description="Before",
            path="model.glb", object_key="model.glb", thumbnail_object_key="cover.png",
            file_name="model.glb", file_size_bytes=12, poly_count=3, tri_count=4,
            vert_count=5, texture_resolution="1024", is_pot=True,
            created_at=datetime.now(timezone.utc),
        )
        self.session = SimpleNamespace()
        self.user_id = 7
        self.app = FastAPI()
        self.app.include_router(asset_router.router)
        self.app.dependency_overrides[get_db_session] = lambda: self.session
        self.app.dependency_overrides[get_current_user] = lambda: {"id": self.user_id}
        self.client = TestClient(self.app)
        self.get_asset = patch.object(
            asset_router.AssetRepository, "get_by_id",
            side_effect=lambda aid: self.asset if aid == 1 else None,
        )
        self.update_asset = patch.object(asset_router.AssetRepository, "update", side_effect=self.update)
        self.get_asset.start()
        self.update_mock = self.update_asset.start()
        self.addCleanup(self.get_asset.stop)
        self.addCleanup(self.update_asset.stop)
        self.addCleanup(self.client.close)

    def update(self, aid, changes):
        for key, value in changes.items():
            setattr(self.asset, key, value)
        return self.asset

    def test_owner_updates_only_allowed_fields_and_trims_name(self):
        response = self.client.patch("/api/assets/1", json={
            "asset_name": "  Renamed  ", "description": "After",
            "path": "changed", "poly_count": 99, "tri_count": 99,
            "vert_count": 99, "texture_resolution": "changed", "is_pot": False,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["asset_name"], "Renamed")
        self.assertEqual(response.json()["description"], "After")
        self.assertEqual(self.asset.path, "model.glb")
        self.assertEqual((self.asset.poly_count, self.asset.tri_count, self.asset.vert_count), (3, 4, 5))
        self.assertEqual((self.asset.texture_resolution, self.asset.is_pot), ("1024", True))
        self.update_mock.assert_called_once_with(1, {"asset_name": "Renamed", "description": "After"})

    def test_partial_update_and_nullable_description(self):
        response = self.client.patch("/api/assets/1", json={"description": None})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["asset_name"], "Original")
        self.assertIsNone(response.json()["description"])
        self.update_mock.assert_called_once_with(1, {"description": None})

    def test_blank_or_null_name_is_rejected(self):
        for value in ("", " \t ", None):
            with self.subTest(value=value):
                response = self.client.patch("/api/assets/1", json={"asset_name": value})
                self.assertEqual(response.status_code, 422)
        self.update_mock.assert_not_called()

    def test_non_owner_and_missing_asset(self):
        self.user_id = 8
        self.assertEqual(self.client.patch("/api/assets/1", json={"asset_name": "No"}).status_code, 403)
        self.assertEqual(self.client.patch("/api/assets/2", json={"asset_name": "No"}).status_code, 404)
        self.update_mock.assert_not_called()

    def test_backfill_route_removed_but_creation_accepts_thumbnail(self):
        self.assertEqual(self.client.post("/api/assets/1/thumbnail").status_code, 404)
        thumbnail = BytesIO()
        Image.new("RGB", (2, 2)).save(thumbnail, format="PNG")
        uploaded = []

        def add(created):
            created.aid = 12
            created.created_at = datetime.now(timezone.utc)
            self.created = created

        self.session = SimpleNamespace(add=add, commit=lambda: None, refresh=lambda _: None)
        with (
            patch.object(asset_router.UserRepository, "get_by_id", return_value=SimpleNamespace(id=7)),
            patch.object(asset_router, "analyze_asset", return_value={
                "poly_count": 0, "tri_count": 0, "vert_count": 0,
                "texture_resolution": None, "is_pot": False,
            }),
            patch.object(asset_router, "generate_low_poly_preview", return_value=None),
            patch.object(asset_router, "upload_file_to_s3", side_effect=lambda *args: uploaded.append(args)),
        ):
            response = self.client.post("/api/assets", data={"asset_name": "New"}, files={
                "file": ("model.glb", b"model", "model/gltf-binary"),
                "thumbnail": ("thumbnail.png", thumbnail.getvalue(), "image/png"),
            })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(uploaded[1][0], thumbnail.getvalue())
        self.assertEqual(uploaded[1][1], self.created.thumbnail_object_key)
        self.assertTrue({"path", "object_key", "thumbnail_object_key", "preview_object_key"}.isdisjoint(response.json()))
        self.assertEqual(uploaded[1][2], "image/png")
        with patch.object(asset_router, "generate_presigned_thumbnail_url", return_value="https://example.test/cover"):
            self.assertEqual(asset_router.asset_with_tags(self.created, {}).thumbnail_url, "https://example.test/cover")

    def test_creation_uses_frontend_model_statistics(self):
        def add(created):
            created.aid = 12
            created.created_at = datetime.now(timezone.utc)
            self.created = created

        self.session = SimpleNamespace(add=add, commit=lambda: None, refresh=lambda _: None)
        with (
            patch.object(asset_router.UserRepository, "get_by_id", return_value=SimpleNamespace(id=7)),
            patch.object(asset_router, "analyze_asset", return_value={
                "poly_count": 0, "tri_count": 0, "vert_count": 0,
                "texture_resolution": None, "is_pot": False,
            }),
            patch.object(asset_router, "generate_low_poly_preview", return_value=None),
            patch.object(asset_router, "upload_file_to_s3"),
        ):
            response = self.client.post("/api/assets", data={
                "asset_name": "Meshopt",
                "poly_count": "4",
                "tri_count": "8",
                "vert_count": "22",
                "texture_resolution": "512x4096",
            }, files={"file": ("model.glb", b"model", "model/gltf-binary")})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            (self.created.poly_count, self.created.tri_count, self.created.vert_count),
            (4, 8, 22),
        )
        self.assertEqual(self.created.texture_resolution, "512x4096")
        self.assertTrue(self.created.is_pot)


if __name__ == "__main__":
    unittest.main()
