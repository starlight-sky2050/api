import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from botocore.exceptions import ClientError
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.models.asset import Asset
from app.models.team import Team
from app.models.team_asset import TeamAsset
from app.models.user import User
from app.models.user_team import UserTeam
from app.routers import asset, team, team_asset, team_member, user, views
from app.services import storage


class StoragePermissionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        for model in (User, Team, Asset, UserTeam, TeamAsset):
            model.__table__.create(self.engine)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        with self.sessions() as session:
            session.add_all([User(id=i, display_name=str(i)) for i in range(1, 5)])
            session.add(Team(tid=1, team_name="Team", invite_code="12345678"))
            session.add_all([
                UserTeam(uid=1, tid=1, is_owner=True),
                UserTeam(uid=2, tid=1, is_sub_admin=True),
                UserTeam(uid=3, tid=1),
            ])
            session.commit()
        self.user_id = 1
        app = FastAPI()
        for router in (asset.router, team.router, team_asset.router, team_member.router, user.router, views.router):
            app.include_router(router)

        def db():
            with self.sessions() as session:
                yield session

        app.dependency_overrides[get_db_session] = db
        app.dependency_overrides[get_current_user] = lambda: {
            "id": self.user_id, "name": None, "email": None, "picture": None
        }
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def test_upload_download_delete_and_storage(self):
        with patch.object(asset, "upload_file_to_s3") as upload:
            response = self.client.post("/api/assets", data={"asset_name": "Model"},
                                        files={"file": ("model.obj", b"v 0 0 0\n", "model/obj")})
        self.assertEqual(response.status_code, 201, response.text)
        item = response.json()
        self.assertTrue(item["object_key"].startswith("users/1/"))
        upload.assert_called_once_with(b"v 0 0 0\n", item["object_key"], "model/obj")
        self.assertEqual(self.client.get("/api/users/me/storage").json()["used_bytes"], 8)
        self.assertEqual(self.client.get("/api/users/me/storage").json()["total_gb"], 10.0)
        with self.sessions() as session:
            session.add(TeamAsset(tid=1, aid=item["aid"]))
            session.commit()
        self.user_id = 3
        with patch.object(asset, "generate_presigned_download_url", return_value="https://example.test/signed") as sign:
            self.assertEqual(self.client.get(f"/api/assets/{item['aid']}/download").status_code, 403)
            sign.assert_not_called()
            with self.sessions() as session:
                session.get(UserTeam, (3, 1)).can_download = True
                session.commit()
            response = self.client.get(f"/api/assets/{item['aid']}/download")
            self.assertEqual(response.json(), {"download_url": "https://example.test/signed"})
            sign.assert_called_once_with(item["object_key"], "model.obj")
        with patch.object(asset, "delete_file_from_s3") as delete:
            self.assertEqual(self.client.delete(f"/api/assets/{item['aid']}").status_code, 403)
            delete.assert_not_called()
            self.user_id = 1
            self.assertEqual(self.client.delete(f"/api/assets/{item['aid']}").status_code, 200)
            delete.assert_called_once_with(item["object_key"])

    def test_team_permissions_and_member_count(self):
        permissions = {"can_download": False, "can_upload": False, "can_delete": False, "is_sub_admin": True}
        self.assertEqual(self.client.get("/api/teams").json()[0]["member_count"], 3)
        response = self.client.put("/api/teams/1/members/3/permissions", json=permissions)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), dict.fromkeys(permissions, True))
        self.assertEqual(self.client.put("/api/teams/1/members/1/permissions", json=permissions).status_code, 403)
        self.user_id = 2
        permissions["is_sub_admin"] = False
        self.assertEqual(self.client.put("/api/teams/1/members/3/permissions", json=permissions).status_code, 403)
        self.assertEqual(self.client.delete("/api/teams/1/members/3").status_code, 403)
        self.assertEqual(self.client.delete("/api/teams/1").status_code, 403)
        self.user_id = 4
        self.assertEqual(self.client.get("/api/teams/1/members/3/permissions").status_code, 403)

    def test_sub_admin_inherits_permissions_and_manages_regular_member(self):
        with self.sessions() as session:
            session.add(Asset(aid=1, owner_id=1, asset_name="Shared", path="key", object_key="key"))
            session.add(TeamAsset(tid=1, aid=1))
            session.commit()
        self.user_id = 2
        with patch.object(asset, "generate_presigned_download_url", return_value="https://example.test/signed"):
            self.assertEqual(self.client.get("/api/assets/1/download").status_code, 200)
        permissions = {"can_download": True, "can_upload": False, "can_delete": False, "is_sub_admin": False}
        self.assertEqual(self.client.put("/api/teams/1/members/3/permissions", json=permissions).json(), permissions)
        permissions["is_sub_admin"] = True
        self.assertEqual(self.client.put("/api/teams/1/members/3/permissions", json=permissions).status_code, 403)

    def test_upload_database_failure_cleans_up_object(self):
        from sqlalchemy.exc import SQLAlchemyError

        with patch.object(asset, "upload_file_to_s3"), \
             patch.object(asset, "delete_file_from_s3") as delete, \
             patch("sqlalchemy.orm.Session.commit", side_effect=SQLAlchemyError("failure")):
            with self.assertRaises(SQLAlchemyError):
                self.client.post("/api/assets", data={"asset_name": "Model"},
                                 files={"file": ("model.obj", b"v 0 0 0\n", "model/obj")})
        delete.assert_called_once()

    def test_view_endpoints_use_tables_and_keep_legacy_fields(self):
        now = datetime.now(timezone.utc)
        with self.sessions() as session:
            owner = session.get(User, 1)
            owner.email = "owner@example.test"
            owner.avatar_url = "https://example.test/avatar"
            session.get(UserTeam, (3, 1)).can_download = True
            session.add(Team(tid=2, team_name="Other", invite_code="87654321"))
            session.add_all([
                Asset(aid=1, owner_id=1, asset_name="Old", path="old", object_key="old",
                      file_name="old.obj", tri_count=9, poly_count=4, vert_count=8,
                      texture_resolution="512x512", is_pot=True, created_at=now - timedelta(days=1)),
                Asset(aid=2, owner_id=1, asset_name="New", path="new", object_key="new", created_at=now),
                Asset(aid=3, owner_id=2, asset_name="Other", path="other", created_at=now),
            ])
            session.add_all([TeamAsset(tid=1, aid=1), TeamAsset(tid=2, aid=3)])
            session.commit()

        members = self.client.get("/api/views/teams/1/members")
        self.assertEqual(members.status_code, 200, members.text)
        self.assertEqual([member["uid"] for member in members.json()], [1, 2, 3])
        self.assertEqual(members.json()[0]["username"], "1")
        self.assertEqual(members.json()[0]["avatar_url"], "https://example.test/avatar")
        self.assertTrue(members.json()[0]["is_owner"])
        self.assertTrue(members.json()[1]["is_sub_admin"])
        self.assertTrue(members.json()[2]["can_download"])
        self.assertFalse(members.json()[2]["can_upload"])
        self.assertIsNotNone(members.json()[0]["joined_at"])

        shared = self.client.get("/api/views/teams/1/assets")
        self.assertEqual(shared.status_code, 200, shared.text)
        self.assertEqual(len(shared.json()), 1)
        item = shared.json()[0]
        self.assertEqual((item["team_name"], item["owner_name"], item["object_key"]), ("Team", "1", "old"))
        self.assertEqual((item["tri_count"], item["poly_count"], item["vert_count"]), (9, 4, 8))
        self.assertEqual((item["texture_resolution"], item["is_pot"]), ("512x512", True))
        self.assertIn("asset_created_at", item)
        self.assertIn("shared_at", item)

        personal = self.client.get("/api/views/users/1/assets")
        self.assertEqual(personal.status_code, 200, personal.text)
        self.assertEqual([item["aid"] for item in personal.json()], [2, 1])
        self.assertEqual(personal.json()[1]["owner_name"], "1")
        self.assertEqual(len(self.client.get("/api/assets").json()), 3)
        self.user_id = 4
        self.assertEqual(self.client.get("/api/views/teams/1/members").status_code, 403)
        self.assertEqual(self.client.get("/api/views/teams/1/assets").status_code, 403)


class S3ServiceTests(unittest.TestCase):
    def test_presigned_url_expiry_and_encoded_disposition(self):
        with patch.object(storage.settings, "S3_ACCESS_KEY", "test"), patch.object(storage.settings, "S3_SECRET_KEY", "test"):
            storage._client.cache_clear()
            try:
                url = storage.generate_presigned_download_url("users/1/file", "模型.obj")
            finally:
                storage._client.cache_clear()
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query["X-Amz-Expires"], ["300"])
        self.assertEqual(query["response-content-disposition"], ["attachment; filename*=UTF-8''%E6%A8%A1%E5%9E%8B.obj"])

    def test_bucket_creation_only_on_missing(self):
        from unittest.mock import Mock

        client = Mock()
        client.head_bucket.side_effect = ClientError({"Error": {"Code": "404"}}, "HeadBucket")
        with patch.object(storage, "_client", return_value=client), patch.object(storage.settings, "S3_REGION", "us-east-1"):
            storage.ensure_bucket_exists()
        client.create_bucket.assert_called_once_with(Bucket=storage.settings.S3_BUCKET_NAME)
        client.reset_mock()
        client.head_bucket.side_effect = ClientError({"Error": {"Code": "403"}}, "HeadBucket")
        with patch.object(storage, "_client", return_value=client):
            with self.assertRaises(ClientError):
                storage.ensure_bucket_exists()
        client.create_bucket.assert_not_called()


if __name__ == "__main__":
    unittest.main()
