import unittest
from io import BytesIO
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db_session
from app.core.security import get_current_user
from app.models.team import Team
from app.models.user import User
from app.models.user_team import UserTeam
from app.routers import team, team_member


class TeamsApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        ).execution_options(schema_translate_map={"public": None})
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine, tables=[User.__table__, Team.__table__, UserTeam.__table__])
        migration = run_path(str(Path(__file__).resolve().parents[1] / "alembic" / "versions" / "20261215_team_data_views.py"))
        sql = migration["TEAM_SUMMARY_SQL"].replace("CREATE OR REPLACE VIEW", "CREATE VIEW").replace("public.", "")
        with self.engine.begin() as connection:
            connection.exec_driver_sql(sql)
        with Session(self.engine) as session:
            session.add_all([
                User(id=1, display_name="Owner", email="owner@example.test"),
                User(id=2, display_name="Member", email="member@example.test"),
                User(id=3, display_name="Outsider", email="outsider@example.test"),
                Team(tid=10, team_name="First", description="Description", invite_code="ABCDEF12"),
                Team(tid=20, team_name="Other", invite_code="12345678"),
                UserTeam(uid=1, tid=10, is_owner=True),
                UserTeam(uid=2, tid=10, can_download=True),
                UserTeam(uid=3, tid=20, is_owner=True),
            ])
            session.commit()
        self.user_id = 1
        app = FastAPI()
        app.include_router(team.router)
        app.include_router(team_member.router)
        app.dependency_overrides[get_current_user] = lambda: {"id": self.user_id}

        def db_session():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_db_session] = db_session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_team_list_has_complete_fields_and_preserves_invite_privacy(self):
        response = self.client.get("/api/teams")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        self.assertEqual(len(response.json()), 1)
        item = response.json()[0]
        self.assertTrue({
            "tid", "team_name", "description", "invite_code", "created_at",
            "member_count", "can_upload", "is_owner", "is_sub_admin", "avatar_url",
        } <= item.keys())
        self.assertEqual((item["tid"], item["member_count"], item["invite_code"]), (10, 2, "ABCDEF12"))
        self.assertTrue(item["is_owner"])
        self.assertTrue(item["can_upload"])
        self.user_id = 2
        item = self.client.get("/api/teams").json()[0]
        self.assertIsNone(item["invite_code"])
        self.assertFalse(item["is_owner"])
        self.assertFalse(item["can_upload"])

    def test_summary_includes_empty_teams(self):
        with Session(self.engine) as session:
            session.add(Team(tid=30, team_name="Empty", invite_code="EMPTY"))
            session.commit()
            from app.repositories.team import team_summary
            from sqlalchemy import select

            count = session.scalar(select(team_summary.c.member_count).where(team_summary.c.tid == 30))
            self.assertEqual(count, 0)
        self.assertNotIn(30, [item["tid"] for item in self.client.get("/api/teams").json()])

    def test_member_permissions_in_list_and_put_still_enforced(self):
        response = self.client.get("/api/teams/10/members")
        self.assertEqual(response.status_code, 200)
        member = next(item for item in response.json() if item["uid"] == 2)
        self.assertEqual(
            [member[field] for field in ("can_download", "can_upload", "can_delete", "is_sub_admin")],
            [True, False, False, False],
        )
        permissions = {"can_download": False, "can_upload": True, "can_delete": False, "is_sub_admin": False}
        self.user_id = 2
        self.assertEqual(self.client.put("/api/teams/10/members/1/permissions", json=permissions).status_code, 403)
        self.user_id = 3
        self.assertEqual(self.client.get("/api/teams/10/members").status_code, 403)
        self.assertEqual(self.client.put("/api/teams/10/members/2/permissions", json=permissions).status_code, 403)
        self.user_id = 1
        self.assertEqual(self.client.put("/api/teams/10/members/2/permissions", json=permissions).json(), permissions)
        updated = next(item for item in self.client.get("/api/teams/10/members").json() if item["uid"] == 2)
        self.assertEqual({key: updated[key] for key in permissions}, permissions)

    def test_redundant_get_routes_are_removed(self):
        self.assertEqual(self.client.get("/api/teams/10").status_code, 405)
        self.assertEqual(self.client.get("/api/teams/10/members/2/permissions").status_code, 405)
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertNotIn("get", paths["/api/teams/{tid}"])
        self.assertNotIn("get", paths["/api/teams/{tid}/members/{target_uid}/permissions"])
        self.assertIn("put", paths["/api/teams/{tid}/members/{target_uid}/permissions"])

    def test_create_team_with_optional_avatar(self):
        uploaded = []
        with (
            patch("app.services.avatar.upload_file_to_s3", side_effect=lambda *args: uploaded.append(args)),
            patch("app.services.avatar.generate_presigned_preview_url", side_effect=lambda key, **_: f"https://example.test/{key}"),
        ):
            plain = self.client.post("/api/teams", data={"team_name": "Plain"})
            created = self.client.post("/api/teams", data={"team_name": "Picture", "description": "Hello"}, files={
                "avatar": ("avatar.png", self.avatar_png(), "image/png"),
            })
        self.assertEqual(plain.status_code, 201)
        self.assertIsNone(plain.json()["avatar_url"])
        self.assertEqual(created.status_code, 201)
        tid = created.json()["tid"]
        data, key, content_type = uploaded[0]
        self.assertRegex(key, rf"^avatars/teams/{tid}/[0-9a-f]{{32}}\.webp$")
        self.assertEqual(content_type, "image/webp")
        with Image.open(BytesIO(data)) as image:
            self.assertEqual((image.format, image.size), ("WEBP", (256, 256)))
        self.assertEqual(created.json()["avatar_url"], f"https://example.test/{key}")
        with Session(self.engine) as session:
            self.assertEqual(session.get(Team, tid).avatar_object_key, key)
            self.assertTrue(session.get(UserTeam, (1, tid)).is_owner)

    def test_patch_partial_update_permissions_and_avatar_replacement(self):
        with Session(self.engine) as session:
            session.get(Team, 10).avatar_object_key = "avatars/teams/10/old.webp"
            session.commit()
        with (
            patch("app.services.avatar.upload_file_to_s3") as upload,
            patch("app.services.avatar.delete_file_from_s3") as delete,
            patch("app.services.avatar.generate_presigned_preview_url", side_effect=lambda key, **_: f"https://example.test/{key}"),
        ):
            self.user_id = 2
            denied = self.client.patch("/api/teams/10", data={"team_name": "Denied"}, files={
                "avatar": ("avatar.png", self.avatar_png(), "image/png"),
            })
            self.assertEqual(denied.status_code, 403)
            upload.assert_not_called()
            self.user_id = 3
            self.assertEqual(self.client.patch("/api/teams/10", data={"team_name": "Denied"}).status_code, 403)
            self.user_id = 2
            with Session(self.engine) as session:
                session.get(UserTeam, (2, 10)).is_sub_admin = True
                session.commit()
            updated = self.client.patch("/api/teams/10", files={
                "avatar": ("avatar.png", self.avatar_png(), "image/png"),
            })
            self.assertEqual(updated.status_code, 200)
            self.assertEqual((updated.json()["team_name"], updated.json()["description"]), ("First", "Description"))
            key = upload.call_args.args[1]
            self.assertEqual(updated.json()["avatar_url"], f"https://example.test/{key}")
            delete.assert_called_once_with("avatars/teams/10/old.webp")
            changed = self.client.patch("/api/teams/10", files={
                "team_name": (None, "Renamed"), "description": (None, ""),
            })
            self.assertEqual(changed.status_code, 200)
            self.assertEqual((changed.json()["team_name"], changed.json()["description"]), ("Renamed", None))
            self.assertEqual(changed.json()["avatar_url"], f"https://example.test/{key}")
            self.assertEqual(upload.call_count, 1)
            self.assertEqual(delete.call_count, 1)

    def test_invalid_images_and_upload_failure_do_not_create_or_modify_team(self):
        with patch("app.services.avatar.upload_file_to_s3") as upload:
            for name, image in (("bad.png", b"not an image"), ("big.png", b"x" * (5 * 1024 * 1024 + 1))):
                result = self.client.post("/api/teams", data={"team_name": "Invalid"}, files={"avatar": (name, image, "image/png")})
                self.assertEqual(result.status_code, 422)
            result = self.client.patch("/api/teams/10", data={"team_name": "Changed"}, files={
                "avatar": ("bad.png", b"bad", "image/png"),
            })
            self.assertEqual(result.status_code, 422)
            upload.assert_not_called()
        with Session(self.engine) as session:
            self.assertEqual(session.get(Team, 10).team_name, "First")
            self.assertEqual(len(session.query(Team).all()), 2)
        with (
            patch("app.services.avatar.upload_file_to_s3", side_effect=RuntimeError("storage failure")),
            patch("app.services.avatar.delete_file_from_s3") as delete,
        ):
            with self.assertRaisesRegex(RuntimeError, "storage failure"):
                self.client.post("/api/teams", data={"team_name": "Failure"}, files={
                    "avatar": ("avatar.png", self.avatar_png(), "image/png"),
                })
            delete.assert_called_once()
        with Session(self.engine) as session:
            self.assertEqual(len(session.query(Team).all()), 2)
        with (
            patch("app.services.avatar.upload_file_to_s3"),
            patch("app.services.avatar.generate_presigned_preview_url", return_value="https://example.test/avatar"),
            patch("app.services.avatar.delete_file_from_s3") as delete,
            patch.object(Session, "commit", side_effect=RuntimeError("database failure")),
        ):
            with self.assertRaisesRegex(RuntimeError, "database failure"):
                self.client.post("/api/teams", data={"team_name": "Failure"}, files={
                    "avatar": ("avatar.png", self.avatar_png(), "image/png"),
                })
            delete.assert_called_once()
        with Session(self.engine) as session:
            self.assertEqual(len(session.query(Team).all()), 2)

    def test_exact_five_megabyte_avatar_is_accepted(self):
        image = self.avatar_png()
        image += b"\0" * (5 * 1024 * 1024 - len(image))
        with (
            patch("app.services.avatar.upload_file_to_s3"),
            patch("app.services.avatar.generate_presigned_preview_url", return_value="https://example.test/avatar"),
        ):
            result = self.client.post("/api/teams", data={"team_name": "Limit"}, files={
                "avatar": ("avatar.png", image, "image/png"),
            })
        self.assertEqual(result.status_code, 201)

    def test_avatar_update_failure_rolls_back_and_cleanup_failure_is_reported(self):
        with Session(self.engine) as session:
            session.get(Team, 10).avatar_object_key = "avatars/teams/10/old.webp"
            session.commit()
        with (
            patch("app.services.avatar.upload_file_to_s3", side_effect=RuntimeError("storage failure")),
            patch("app.services.avatar.delete_file_from_s3") as delete,
        ):
            with self.assertRaisesRegex(RuntimeError, "storage failure"):
                self.client.patch("/api/teams/10", data={"team_name": "Changed"}, files={
                    "avatar": ("avatar.png", self.avatar_png(), "image/png"),
                })
            self.assertNotEqual(delete.call_args.args[0], "avatars/teams/10/old.webp")
        with Session(self.engine) as session:
            saved = session.get(Team, 10)
            self.assertEqual((saved.team_name, saved.avatar_object_key), ("First", "avatars/teams/10/old.webp"))
        with (
            patch("app.services.avatar.upload_file_to_s3"),
            patch("app.services.avatar.delete_file_from_s3", side_effect=RuntimeError("cleanup failure")),
            patch("app.services.avatar.generate_presigned_preview_url", return_value="https://example.test/avatar"),
            self.assertLogs("app.services.avatar", level="ERROR"),
        ):
            result = self.client.patch("/api/teams/10", data={"team_name": "Changed"}, files={
                "avatar": ("avatar.png", self.avatar_png(), "image/png"),
            })
        self.assertEqual(result.status_code, 500)
        self.assertIn("已儲存", result.json()["detail"])
        with Session(self.engine) as session:
            saved = session.get(Team, 10)
            self.assertEqual(saved.team_name, "Changed")
            self.assertNotEqual(saved.avatar_object_key, "avatars/teams/10/old.webp")

    def test_old_avatar_endpoint_removed_and_json_patch_rejected(self):
        self.assertEqual(self.client.post("/api/teams/10/avatar", files={
            "file": ("avatar.png", self.avatar_png(), "image/png"),
        }).status_code, 404)
        self.assertEqual(self.client.patch("/api/teams/10", json={"team_name": "No"}).status_code, 415)
        self.assertEqual(self.client.post("/api/teams", json={"team_name": "No"}).status_code, 422)
        self.assertEqual(self.client.patch("/api/teams/10", files={"team_name": (None, "")}).status_code, 422)
        self.assertEqual(self.client.patch("/api/teams/10", data={"team_name": "x" * 101}).status_code, 422)

    @staticmethod
    def avatar_png():
        buffer = BytesIO()
        Image.new("RGB", (30, 20), "red").save(buffer, format="PNG")
        return buffer.getvalue()


if __name__ == "__main__":
    unittest.main()
