import unittest
from unittest.mock import patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import _get_authenticated_db_session, _get_user_id, create_access_token
from app.routers.auth import router as auth_router


class CookieOriginTests(unittest.TestCase):
    def setUp(self):
        secret = patch.object(settings, "JWT_SECRET_KEY", "x" * 32)
        secret.start()
        self.addCleanup(secret.stop)
        self.token = create_access_token({"sub": 1})
        app = FastAPI()
        app.include_router(auth_router)
        app.dependency_overrides[_get_authenticated_db_session] = lambda: None
        member_repository = patch("app.core.security.MemberRepository")
        member_repository.start().return_value.get_user_profile_by_id.return_value = {"id": 1}
        self.addCleanup(member_repository.stop)

        @app.post("/protected")
        def protected(user_id: int = Depends(_get_user_id)):
            return {"id": user_id}

        @app.get("/protected")
        def read_protected(user_id: int = Depends(_get_user_id)):
            return {"id": user_id}

        self.client = TestClient(app, base_url="https://app.example.test")
        self.client.cookies.set("access_token", self.token)
        self.addCleanup(self.client.close)

    def test_cookie_mutations_require_same_origin(self):
        for origin in (
            None,
            "null",
            "https://attacker.example.test",
            "http://app.example.test",
            "https://app.example.test:444",
            "https://app.example.test/path",
            "https://app.example.test:invalid",
        ):
            with self.subTest(origin=origin):
                headers = {"Origin": origin} if origin is not None else {}
                response = self.client.post("/protected", data={"value": "test"}, headers=headers)
                self.assertEqual(response.status_code, 403)

        response = self.client.post(
            "/protected", data={"value": "test"}, headers={"Origin": "https://app.example.test"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.post(
            "/protected", headers={"Origin": "https://app.example.test:443"},
        ).status_code, 200)
        self.assertEqual(self.client.post(
            "/protected", headers=[
                ("Origin", "https://app.example.test"),
                ("Origin", "https://attacker.example.test"),
            ],
        ).status_code, 403)
        self.assertEqual(self.client.get("/protected").status_code, 200)

    def test_bearer_authentication_does_not_require_origin(self):
        response = self.client.post(
            "/protected", headers={"Authorization": f"Bearer {self.token}"},
        )
        self.assertEqual(response.status_code, 200)

    def test_real_logout_dependency_checks_cookie_origin(self):
        response = self.client.post(
            "/api/auth/logout", headers={"Origin": "https://attacker.example.test"},
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            "/api/auth/logout", headers={"Origin": "https://app.example.test"},
        )
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
