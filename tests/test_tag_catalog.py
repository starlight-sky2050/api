import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.db import get_db_session
from app.core.security import get_current_user
from app.routers.tag import router


class TagCatalogTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        )
        with self.engine.begin() as connection:
            for statement in (
                "CREATE TABLE tags (tgid INTEGER PRIMARY KEY, tag_name TEXT, tag_type TEXT)",
                "CREATE TABLE user_tags (uid INTEGER, tgid INTEGER)",
                "CREATE TABLE asset_tags (aid INTEGER, tgid INTEGER)",
                "CREATE TABLE team_assets (tid INTEGER, aid INTEGER)",
                "CREATE TABLE user_team (uid INTEGER, tid INTEGER)",
                "INSERT INTO tags VALUES (1, 'System', 'system'), (2, 'Personal', 'custom'), "
                "(3, 'Shared', 'custom'), (4, 'Private', 'custom')",
                "INSERT INTO user_tags VALUES (7, 2), (8, 3), (8, 4)",
                "INSERT INTO asset_tags VALUES (10, 3), (11, 4)",
                "INSERT INTO team_assets VALUES (20, 10), (21, 11)",
                "INSERT INTO user_team VALUES (7, 20)",
            ):
                connection.execute(text(statement))
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: {"id": 7}

        def session():
            with Session(self.engine) as db:
                yield db

        app.dependency_overrides[get_db_session] = session
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(self.engine.dispose)

    def test_personal_and_team_catalogs(self):
        personal = self.client.get("/api/tags?scope=personal")
        self.assertEqual(personal.status_code, 200)
        self.assertEqual(personal.json(), {
            "system_tags": [{"tgid": 1, "tag_name": "System", "tag_type": "system"}],
            "custom_tags": [{"tgid": 2, "tag_name": "Personal", "tag_type": "custom", "is_personal": True}],
        })
        self.assertEqual(self.client.get("/api/tags").json(), personal.json())

        team = self.client.get("/api/tags?scope=team")
        self.assertEqual(team.status_code, 200)
        self.assertEqual(team.json(), {
            "system_tags": personal.json()["system_tags"],
            "custom_tags": [
                {"tgid": 2, "tag_name": "Personal", "tag_type": "custom", "is_personal": True},
                {"tgid": 3, "tag_name": "Shared", "tag_type": "custom", "is_personal": False},
            ],
        })
        self.assertEqual(self.client.get("/api/tags?scope=invalid").status_code, 422)


if __name__ == "__main__":
    unittest.main()
