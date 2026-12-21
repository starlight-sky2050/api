import mimetypes
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from starlette.middleware.sessions import SessionMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.config import settings
from app.core.db import _get_session_factory, create_db_tables
from app.core.security import validate_auth_secrets
from app.repositories.tag import TagRepository
import app.models.team
import app.models.user
import app.models.tag

mimetypes.add_type("application/javascript", ".js", strict=True)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    validate_auth_secrets()
    create_db_tables()
    with _get_session_factory()() as session:
        TagRepository(session).seed_system_tags()
    yield


class SchemeSessionMiddleware:
    def __init__(self, app: ASGIApp, secret_key: str) -> None:
        self.http = SessionMiddleware(
            app, secret_key=secret_key, session_cookie="oauth_session",
            max_age=600, same_site="lax", https_only=False,
        )
        self.https = SessionMiddleware(
            app, secret_key=secret_key, session_cookie="oauth_session",
            max_age=600, same_site="lax", https_only=True,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        middleware = self.https if scope.get("scheme") == "https" else self.http
        await middleware(scope, receive, send)


app = FastAPI(lifespan=lifespan, root_path=os.getenv("ROOT_PATH", ""))
app.add_middleware(
    SchemeSessionMiddleware,
    secret_key=settings.SESSION_SECRET_KEY,
)
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

from app.routers import asset, asset_tag, auth, team, team_asset, team_member, user, tag  # 匯入路由模組
app.include_router(asset.router) # 註冊 assets 路由
app.include_router(asset_tag.router) # 註冊 asset-tags 路由
app.include_router(auth.router) # 註冊 authentication 路由
app.include_router(team.router) # 註冊 teams 路由
app.include_router(team_member.router) # 註冊 team-members 路由
app.include_router(team_asset.router) # 註冊 team-assets 路由
app.include_router(user.router) # 註冊 users 路由
app.include_router(tag.router) # 註冊 tags 路由


# api路徑

@app.get("/health", include_in_schema=False)
@app.get("/api/health", tags=["system"])
def health_check():
    return {"status": "ok"}

@app.get("/version", include_in_schema=False)
@app.get("/api/version", tags=["system"])
def version_check():
    return {"version": "0.1.0"}


# 安全限制：僅允許存取 .html 與 .css 檔案

class RestrictedStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope) -> Response:
        normalized_path = os.path.normpath(path)
        parts = normalized_path.split(os.sep)
        if any(part.startswith(".") and part != "." for part in parts):
            raise HTTPException(status_code=403, detail="Access denied")
        team_route = parts[0] == "teams" and (
            len(parts) == 1 or (len(parts) == 2 and not os.path.splitext(parts[1])[1])
        )
        asset_route = (
            parts[0] == "assets"
            and len(parts) == 2
            and parts[1].isdigit()
        )
        if normalized_path in {"repository", os.path.join("repository", "team")} or team_route or asset_route:
            path = "index.html"
        ext = os.path.splitext(path)[1].lower()
        # 定義允許的副檔名集合
        allowed_extensions = {".html", ".css", ".js", ".json", ".svg", ".png", ".jpg", ""}

        if ext not in allowed_extensions:
            raise HTTPException(
                status_code=403, 
                detail=f"Access denied: File type '{ext}' is not allowed."
            )
        return await super().get_response(path, scope)



# 3. 定義 WebUI 目錄並掛載至根目錄 /

# 指向 app/webui-lab 資料夾

APP_DIR = os.path.dirname(os.path.abspath(__file__))      
DBS_DIR = os.path.dirname(APP_DIR)                      
PARENT_DIR = os.path.dirname(DBS_DIR)

public_directory = os.getenv("PUBLIC_DIRECTORY") or os.path.join(PARENT_DIR, "webui-lab")

if os.path.isdir(public_directory):
    app.mount("/", RestrictedStaticFiles(directory=public_directory, html=True), name="static")
elif os.getenv("PUBLIC_DIRECTORY"):
    raise RuntimeError(f"PUBLIC_DIRECTORY is not a directory: {public_directory}")
else:
    print(f"Warning: Public directory '{public_directory}' not found.")
