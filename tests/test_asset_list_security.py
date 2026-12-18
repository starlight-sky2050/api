import unittest
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db_session
from app.core.security import get_current_user
from app.models.asset import Asset
from app.models.asset_tag import AssetTag
from app.models.tag import Tag
from app.models.team import Team
from app.models.team_asset import TeamAsset
from app.models.user import User
from app.models.user_team import UserTeam
from app.routers import asset, team, team_asset


class AssetListSecurityTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        ).execution_options(schema_translate_map={"public": None})
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine, tables=[
            User.__table__, Team.__table__, Asset.__table__, Tag.__table__,
            UserTeam.__table__, TeamAsset.__table__, AssetTag.__table__,
        ])
        migration = run_path(str(Path(__file__).resolve().parents[1] / "alembic" / "versions" / "20261215_team_data_views.py"))
        alignment = run_path(str(Path(__file__).resolve().parents[1] / "alembic" / "versions" / "20261218_align_integrity.py"))
        with self.engine.begin() as connection:
            for name in ("TEAM_ASSET_DETAILS_SQL", "TEAM_SUMMARY_SQL"):
                source = alignment[name] if name == "TEAM_ASSET_DETAILS_SQL" else migration[name]
                sql = source.replace("CREATE OR REPLACE VIEW", "CREATE VIEW").replace("public.", "")
                connection.exec_driver_sql(sql)
        with Session(self.engine) as session:
            session.add_all([
                User(id=uid, display_name=f"User {uid}", email=f"user{uid}@example.test")
                for uid in range(1, 6)
            ])
            session.add_all([
                Team(tid=10, team_name="First", invite_code="first"),
                Team(tid=20, team_name="Second", invite_code="second"),
                UserTeam(uid=1, tid=10, is_owner=True),
                UserTeam(uid=2, tid=10),
                UserTeam(uid=2, tid=20, can_download=True),
                UserTeam(uid=3, tid=20),
                UserTeam(uid=4, tid=10, is_sub_admin=True),
            ])
            for aid, owner_id in ((100, 1), (200, 2), (300, 3)):
                session.add(Asset(
                    aid=aid, owner_id=owner_id, asset_name=f"Asset {aid}",
                    path=f"private/{aid}", object_key=f"private/{aid}",
                    thumbnail_object_key=f"private/{aid}.png", preview_object_key=f"private/{aid}.glb",
                    file_name=f"{aid}.glb", file_size_bytes=10,
                ))
            session.add_all([
                TeamAsset(tid=10, aid=100), TeamAsset(tid=20, aid=100),
                TeamAsset(tid=10, aid=200), Tag(tgid=1, tag_name="System", tag_type="system"),
                AssetTag(aid=100, tgid=1),
            ])
            session.commit()

        self.user_id = 2
        app = FastAPI()
        for router in (asset.router, team.router, team_asset.router):
            app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: {"id": self.user_id}

        def db_session():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_db_session] = db_session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        for target in (
            "app.routers.asset.generate_presigned_thumbnail_url",
            "app.repositories.team_views.generate_presigned_thumbnail_url",
            "app.routers.asset.generate_presigned_download_url",
            "app.routers.asset.generate_presigned_preview_url",
        ):
            mocked = patch(target, return_value="https://example.test/signed")
            mocked.start()
            self.addCleanup(mocked.stop)

    def assert_safe(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        for item in response.json():
            self.assertTrue({"path", "object_key", "thumbnail_object_key", "preview_object_key"}.isdisjoint(item))
            self.assertEqual(item["thumbnail_url"], "https://example.test/signed")
            self.assertTrue({"aid", "asset_name", "file_name", "tags", "owner_id"} <= item.keys())

    def test_lists_are_scoped_and_exclude_storage_fields(self):
        personal = self.client.get("/api/assets")
        pool = self.client.get("/api/assets/team-pool")
        team_list = self.client.get("/api/assets/team-pool", params={"tid": 10})
        for response in (personal, pool, team_list):
            self.assert_safe(response)
        self.assertEqual({item["aid"] for item in personal.json()}, {100, 200})
        self.assertEqual({item["aid"] for item in pool.json()}, {100})
        self.assertEqual({item["aid"] for item in team_list.json()}, {100, 200})
        self.assertEqual({item["aid"] for item in self.client.get(
            "/api/assets/team-pool", params={"tid": 20},
        ).json()}, {100})
        self.assertTrue(all(item["tid"] == 10 and "teams" not in item for item in team_list.json()))
        self.assertEqual(team_list.json()[0]["tags"][0]["tag_name"], "System")
        for response in (
            self.client.get("/api/assets/100"),
            self.client.patch("/api/assets/200", json={"asset_name": "Updated"}),
        ):
            self.assertEqual(response.status_code, 200)
            self.assertTrue({"path", "object_key", "thumbnail_object_key", "preview_object_key"}.isdisjoint(response.json()))

    def test_membership_and_effective_permissions_match_enforcement(self):
        self.user_id = 5
        self.assertEqual(self.client.get("/api/assets/team-pool", params={"tid": 10}).status_code, 403)
        self.user_id = 3
        self.assertEqual(self.client.get("/api/assets/team-pool", params={"tid": 10}).status_code, 403)
        item = self.client.get("/api/assets/team-pool", params={"tid": 20}).json()[0]
        self.assertEqual([item[key] for key in ("can_download", "can_edit", "can_remove")], [False, False, False])
        self.assertEqual(self.client.get("/api/assets/100/download").status_code, 403)
        with Session(self.engine) as session:
            session.get(UserTeam, (3, 20)).can_delete = True
            session.commit()
        item = self.client.get("/api/assets/team-pool", params={"tid": 20}).json()[0]
        self.assertEqual([item[key] for key in ("can_download", "can_edit", "can_remove")], [False, False, True])
        self.assertEqual(self.client.delete("/api/team-assets/10/100").status_code, 403)

        self.user_id = 2
        items = {item["aid"]: item for item in self.client.get("/api/assets/team-pool", params={"tid": 10}).json()}
        self.assertEqual(
            [items[100][key] for key in ("can_download", "can_edit", "can_remove")],
            [True, False, False],
        )
        self.assertEqual(
            [items[200][key] for key in ("can_download", "can_edit", "can_remove")],
            [True, True, False],
        )
        self.assertEqual(self.client.get("/api/assets/100/download").status_code, 200)
        self.assertEqual(self.client.patch("/api/assets/100", json={"asset_name": "No"}).status_code, 403)
        self.assertEqual(self.client.delete("/api/team-assets/10/100").status_code, 403)

        self.user_id = 4
        item = self.client.get("/api/assets/team-pool", params={"tid": 10}).json()[0]
        self.assertEqual([item[key] for key in ("can_download", "can_edit", "can_remove")], [True, False, True])
        self.assertEqual(self.client.patch("/api/assets/100", json={"asset_name": "No"}).status_code, 403)
        self.assertEqual(self.client.delete("/api/team-assets/10/100").status_code, 204)

    def test_ownerless_shared_asset_is_readable_without_owner_privileges(self):
        with Session(self.engine) as session:
            session.add(Asset(
                aid=400, owner_id=None, asset_name="Ownerless", path="private/400",
                object_key="private/400", file_name="400.glb",
            ))
            session.add(TeamAsset(tid=20, aid=400))
            session.commit()
        listing = self.client.get("/api/assets")
        self.assertEqual(listing.status_code, 200)
        item = next(item for item in listing.json() if item["aid"] == 400)
        self.assertIsNone(item["owner_id"])
        self.assertIsNone(item["owner_avatar_url"])
        detail = self.client.get("/api/assets/400")
        self.assertEqual(detail.status_code, 200)
        self.assertIsNone(detail.json()["owner_id"])
        self.assertTrue(detail.json()["can_download"])
        for params in ({}, {"tid": 20}):
            pool = self.client.get("/api/assets/team-pool", params=params)
            self.assertEqual(pool.status_code, 200)
            shared = next(item for item in pool.json() if item["aid"] == 400)
            self.assertIsNone(shared["owner_id"])
            self.assertIsNone(shared["owner_name"])
            self.assertTrue(shared["can_download"])
        self.assertEqual(self.client.patch("/api/assets/400", json={"asset_name": "No"}).status_code, 403)
        self.assertEqual(self.client.delete("/api/assets/400").status_code, 403)
        self.user_id = 5
        self.assertEqual(self.client.get("/api/assets/400").status_code, 403)

    def test_pool_deduplicates_visible_teams_and_preserves_filters_and_avatars(self):
        with Session(self.engine) as session:
            session.get(User, 1).avatar_url = "https://example.test/legacy-avatar"
            session.commit()
        item = self.client.get("/api/assets/team-pool").json()[0]
        self.assertEqual([team["tid"] for team in item["teams"]], [10, 20])
        self.assertTrue(item["can_download"])
        self.assertEqual(item["owner_avatar_url"], "https://example.test/legacy-avatar")
        self.assertEqual(item["tags"][0]["tag_name"], "System")
        self.assertEqual(len(self.client.get("/api/assets/team-pool", params={"q": "second"}).json()), 1)
        self.assertEqual(len(self.client.get("/api/assets/team-pool", params={"tid": 10, "q": "first"}).json()), 2)
        self.assertEqual(self.client.get("/api/assets/team-pool", params={"tid": 10, "q": "second"}).json(), [])
        self.assertEqual(self.client.get("/api/assets/team-pool", params={"tid": 99}).status_code, 403)
        self.assertEqual(self.client.get("/api/teams/10/assets").status_code, 404)
        self.assertNotIn("/api/teams/{tid}/assets", self.client.get("/openapi.json").json()["paths"])
        self.user_id = 5
        self.assertEqual(self.client.get("/api/assets/team-pool").json(), [])

    def test_empty_team_and_invalid_team_query(self):
        with Session(self.engine) as session:
            session.add(Team(tid=30, team_name="Empty", invite_code="empty"))
            session.add(UserTeam(uid=2, tid=30))
            session.commit()
        response = self.client.get("/api/assets/team-pool", params={"tid": 30})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        self.assertEqual(self.client.get("/api/assets/team-pool", params={"tid": "invalid"}).status_code, 422)

    def test_association_get_removed_but_share_and_remove_still_work(self):
        self.assertEqual(self.client.get("/api/team-assets/10").status_code, 404)
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertNotIn("/api/team-assets/{tid}", paths)
        self.assertEqual(set(paths["/api/team-assets/{tid}/{aid}"]), {"post", "delete"})
        self.user_id = 1
        with Session(self.engine) as session:
            session.add(Asset(aid=400, owner_id=1, asset_name="New", path="private/400"))
            session.commit()
        self.assertEqual(self.client.post("/api/team-assets/10/400").status_code, 201)
        self.assertIn(400, [item["aid"] for item in self.client.get(
            "/api/assets/team-pool", params={"tid": 10},
        ).json()])
        self.assertEqual(self.client.post("/api/team-assets/10/400").status_code, 409)
        self.assertEqual(self.client.delete("/api/team-assets/10/400").status_code, 204)
        self.assertNotIn(400, [item["aid"] for item in self.client.get(
            "/api/assets/team-pool", params={"tid": 10},
        ).json()])

    def test_signed_owner_avatar_is_shared_by_both_asset_lists(self):
        with Session(self.engine) as session:
            owner = session.get(User, 1)
            owner.avatar_object_key = "private/avatar.webp"
            owner.avatar_url = "https://example.test/legacy-avatar"
            session.commit()
        with patch("app.services.avatar.generate_presigned_preview_url", return_value="https://example.test/avatar") as sign:
            pool = self.client.get("/api/assets/team-pool")
            self.assertEqual(pool.json()[0]["owner_avatar_url"], "https://example.test/avatar")
            sign.assert_called_once_with("private/avatar.webp", expires_in=3600)
            detail = self.client.get("/api/assets/team-pool", params={"tid": 10})
            self.assertEqual(detail.json()[0]["owner_avatar_url"], "https://example.test/avatar")
            for response in (pool, detail):
                self.assert_safe(response)
                self.assertNotIn("owner_avatar_object_key", response.json()[0])


if __name__ == "__main__":
    unittest.main()
