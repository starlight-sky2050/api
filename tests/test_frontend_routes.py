import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import RestrictedStaticFiles, app


class FrontendRouteTests(unittest.TestCase):
    def test_application_health_and_unauthenticated_assets(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        with patch("app.core.security.get_db_session", side_effect=AssertionError("Unexpected database access")):
            response = client.get("/health")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok"})
            self.assertEqual(client.get("/api/assets").status_code, 401)
            self.assertNotEqual(client.get("/.git/HEAD").status_code, 200)

    def test_environment_configures_static_directory_and_root_path(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "index.html").write_text("configured frontend", encoding="utf-8")
            env = os.environ.copy()
            env.update(PUBLIC_DIRECTORY=directory, ROOT_PATH="/form")
            code = (
                "from fastapi.testclient import TestClient; "
                "from app.main import app; "
                "assert app.root_path == '/form'; "
                "response = TestClient(app).get('/form/'); "
                "assert response.status_code == 200, response.status_code; "
                "assert 'configured frontend' in response.text"
            )
            result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_explicit_static_directory_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            env = os.environ.copy()
            env["PUBLIC_DIRECTORY"] = str(Path(directory) / "missing")
            result = subprocess.run(
                [sys.executable, "-c", "import app.main"], env=env, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("PUBLIC_DIRECTORY is not a directory", result.stderr)

    def test_team_routes_serve_spa_without_weakening_static_restrictions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text("<html>frontend</html>", encoding="utf-8")
            os.mkdir(root / "js")
            (root / "js" / "app.js").write_text("export {};", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "HEAD").write_text("ref: refs/heads/main", encoding="utf-8")
            (root / "js" / ".hidden.js").write_text("secret", encoding="utf-8")
            app = FastAPI()
            app.mount("/", RestrictedStaticFiles(directory=directory, html=True), name="static")
            with TestClient(app) as client:
                for path in ("/teams", "/teams/", "/teams/6", "/teams/invalid"):
                    with self.subTest(path=path):
                        response = client.get(path)
                        self.assertEqual(response.status_code, 200)
                        self.assertTrue(response.headers["content-type"].startswith("text/html"))
                        self.assertIn("frontend", response.text)
                self.assertEqual(client.get("/js/app.js").text, "export {};")
                self.assertEqual(client.get("/teams/6/nested").status_code, 404)
                self.assertEqual(client.get("/teams/secret.txt").status_code, 403)
                self.assertEqual(client.get("/api/not-real").status_code, 404)
                self.assertEqual(client.get("/.git/HEAD").status_code, 403)
                self.assertEqual(client.get("/js/.hidden.js").status_code, 403)


if __name__ == "__main__":
    unittest.main()
