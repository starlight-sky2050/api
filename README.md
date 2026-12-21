# FORM 後端 API

FORM 是 3D 資產管理與團隊協作平台。本專案提供帳號認證、個人與團隊資產管理、跨團隊資產池、成員細粒度權限，以及模型分析、低模預覽和物件儲存預簽章網址。

前端為獨立的 [`webui-lab`](../webui-lab/README.md) 專案；此相對路徑適用於兩個目錄並列的本機工作區。

## 技術棧

| 類別 | 技術 |
| --- | --- |
| API 與驗證 | Python、FastAPI、Pydantic、Uvicorn、Authlib、PyJWT、Google OpenID Connect |
| 資料庫 | PostgreSQL、SQLAlchemy、psycopg、Alembic |
| 物件儲存 | RustFS／S3 相容 API、boto3、預簽章網址 |
| 模型與圖片 | trimesh、fast-simplification、NumPy、SciPy、Pillow |
| 部署與測試 | Docker Compose、Python `unittest`、HTTPX |

## 專案結構

```text
Dbs/
├── app/
│   ├── core/          # 設定、資料庫連線、認證與權限
│   ├── models/        # SQLAlchemy 資料模型
│   ├── schemas/       # API 請求與回應模型
│   ├── repositories/  # 資料庫查詢與資料存取
│   ├── services/      # 模型分析、物件儲存與頭像處理
│   ├── routers/       # API 路由
│   └── main.py        # 應用程式、路由與前端靜態檔掛載
├── alembic/           # 遷移環境與 versions/
├── psql/              # 舊版 SQL 與歷史遷移
├── tests/             # 後端自動化測試
├── scripts/           # 獨立 HTTP smoke test
├── .env.example       # 本機環境變數範本
├── .env.docker.example
├── Dockerfile
├── compose.yaml
├── requirements.txt
└── run.bat
```

## 環境需求與設定

- 建議使用 Python 3.10；Docker 基礎映像為 `python:3.10-slim`。專案沒有另外宣告完整的 Python 版本支援範圍。
- 可連線的 PostgreSQL，以及可供應用程式與瀏覽器存取的 RustFS／S3 相容服務。
- Google OpenID Connect 用戶端及正確註冊的 callback 網址，才能使用 Google 登入。
- Docker 方式需要 Docker Desktop 與 Compose 2.30 以上，以支援 `env_file.format: raw`。

從 `.env.example` 複製 `.env` 後，在本機填入設定；勿將 `.env`、`.env.docker` 或真實憑證加入版本控制。以下只列變數名稱與示意值：

| 變數名稱 | 用途 | 範例／備註 |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL 連線 | `postgresql://YOUR_USER:YOUR_PASSWORD@localhost:5432/YOUR_DATABASE`；帳密特殊字元需 URL 編碼 |
| `GOOGLE_CLIENT_ID`、`GOOGLE_CLIENT_SECRET` | Google 登入憑證 | `YOUR_CLIENT_ID`、`YOUR_CLIENT_SECRET` |
| `JWT_SECRET_KEY`、`SESSION_SECRET_KEY` | JWT 與 OAuth session 簽章 | 使用兩組不同、各至少 32 字元的隨機值 |
| `ACCESS_TOKEN_EXPIRE_SECONDS` | 登入憑證有效秒數 | `28800` |
| `AUTH_SUCCESS_REDIRECT_URL` | 登入成功後導向 | `/` |
| `PUBLIC_DIRECTORY` | 前端靜態檔目錄 | 本機未設定時使用同層 `webui-lab`；Docker 為 `/srv/webui` |
| `ROOT_PATH` | 反向代理使用的路徑前綴 | 直接透過根路徑存取時留空 |
| `S3_ENDPOINT_URL` | API 存取物件儲存的內部端點 | 本機範例 `http://127.0.0.1:9000`；Docker 範例 `http://rustfs:9000` |
| `S3_PUBLIC_ENDPOINT_URL` | 瀏覽器使用的預簽章網址端點 | 例如 `http://localhost:9000`；需從使用者瀏覽器可達 |
| `S3_ACCESS_KEY`、`S3_SECRET_KEY` | 物件儲存憑證 | `YOUR_ACCESS_KEY`、`YOUR_SECRET_KEY` |
| `S3_BUCKET_NAME`、`S3_REGION` | 儲存桶與區域 | 例如 `form-3d-assets`、`us-east-1` |

Google Cloud Console 必須登記實際使用的完整 callback，例如 `http://127.0.0.1:7777/api/auth/google/callback`。Cookie 認證的寫入請求要求同來源 `Origin`；Bearer 認證則不受此項限制。

## 本機啟動

以下 PowerShell 指令從後端根目錄執行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

編輯 `.env`，並先確認 PostgreSQL、RustFS 及 Google 設定。對**已確認版本且已備份的既有資料庫**執行：

```powershell
python -m alembic current
python -m alembic heads
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 7777
```

也可使用 `run.bat` 啟動相同的開發伺服器。預設網址為 `http://127.0.0.1:7777`，API 文件為 `http://127.0.0.1:7777/docs`。

> **資料庫遷移注意事項：**第一個 Alembic revision 會修改既有 `users`、`assets` 表，並非完整的空資料庫初始化流程。舊資料庫可能還需要 `psql/migrations/` 的歷史遷移；請依實際資料庫版本確認，不要盲目重複執行。升級前備份，並確認執行者具有必要的資料表／檢視表權限；歷史 RustFS 遷移不會搬移原 Google Drive 檔案。應用程式啟動會建立缺少的 ORM 資料表並寫入系統標籤，但**不會**自動執行 Alembic。

## Docker 部署

目前 Compose 只管理 `api`，不建立 PostgreSQL 或 RustFS。API 使用非 root 帳號執行，將同層 `webui-lab` 唯讀掛載至 `/srv/webui`，預設綁定 `127.0.0.1:7777`，設定 `restart: unless-stopped`，並輪替容器日誌。PostgreSQL 在 Windows 主機時，Docker 範本使用 `host.docker.internal`；仍須確認資料庫允許該來源連線。

1. 若 `.env.docker` 不存在，從 `.env.docker.example` 複製並於本機填入值：

   ```powershell
   if (-not (Test-Path .env.docker)) { Copy-Item .env.docker.example .env.docker }
   ```

   `format: raw` 會保留引號與 `$`，不要替值加上引號；直接使用預設掛載時設定 `PUBLIC_DIRECTORY=/srv/webui`，並以 `ROOT_PATH=` 留空。
2. 準備外部 Docker 網路 `form-api-network`，並將現有 RustFS 容器連入該網路、使用 `rustfs` 別名。例如容器名稱為 `form-rustfs` 時：

   ```powershell
   docker network inspect form-api-network
   # 僅在網路不存在時執行：
   docker network create form-api-network
   # 僅在容器尚未連入時執行：
   docker network connect --alias rustfs form-api-network form-rustfs
   ```

3. 確認內部 `S3_ENDPOINT_URL` 與瀏覽器可達的 `S3_PUBLIC_ENDPOINT_URL` 分別正確；不要修改已簽署網址的主機名稱。遠端瀏覽器不能使用伺服器的 `localhost`。

   ```powershell
   docker compose config --quiet
   docker compose up -d --build api
   docker compose ps
   curl.exe http://127.0.0.1:7777/health
   docker compose exec -T api alembic current
   docker compose exec -T api alembic heads
   ```

若主機 7777 已被占用，可在啟動前設定 `$env:API_PORT = "7778"`，並相應修改瀏覽器網址與 Google callback。修改 `.env.docker` 後執行 `docker compose up -d --force-recreate api`；修改 API 程式或映像依賴後需重新建置。前端 bind mount 的內容修改通常不需重建映像，但瀏覽器可能需要清除快取。

停止 Compose 管理的 API：

```powershell
docker compose down
```

此命令不管理外部 RustFS 容器或外部網路。若設定非空 `ROOT_PATH`，目前前端的根路徑 API 與靜態資源網址也需配合代理及前端調整。反向代理應驗證並正確轉送 Host／scheme、覆寫不可信的 forwarded headers，且限制 API 僅能由可信代理直接存取。

## 主要 API

除健康檢查及 Google 登入流程外，以下端點需要登入；資源與團隊操作仍會在伺服器端檢查權限。

| Method | Path | 說明 | 權限需求 |
| --- | --- | --- | --- |
| GET | `/health`、`/api/health` | 健康檢查 | 公開 |
| GET | `/api/auth/google/login`、`/api/auth/google/callback` | Google 登入及 callback | 公開；需有效 OAuth 設定 |
| GET、POST | `/api/auth/me`、`/api/auth/logout` | 查詢登入身分、登出 | 登入 |
| GET、PATCH | `/api/users/me` | 查詢、修改個人資料 | 登入 |
| POST | `/api/users/me/avatar` | 上傳個人頭像 | 登入 |
| GET | `/api/users/me/storage` | 查詢個人儲存使用量 | 登入 |
| GET、POST | `/api/assets` | 列出可見資產、上傳個人資產 | 登入 |
| GET | `/api/assets/team-pool` | 跨團隊資產池；可帶 `tid`、`q` | 登入；指定 `tid` 須為該團隊成員 |
| GET | `/api/assets/{aid}` | 資產詳情與可用預覽 | 擁有者或共享團隊成員 |
| GET | `/api/assets/{aid}/download` | 取得原檔下載網址 | 擁有者或有下載權限的成員 |
| PATCH、DELETE | `/api/assets/{aid}` | 修改資訊或刪除資產 | 資產擁有者 |
| GET、POST | `/api/teams` | 列出自己的團隊、建立團隊 | 登入 |
| POST | `/api/teams/join` | 使用邀請碼加入團隊 | 登入 |
| PATCH、DELETE | `/api/teams/{tid}` | 更新團隊或解散團隊 | 更新：擁有者或副管理員；刪除：擁有者 |
| GET、DELETE | `/api/teams/{tid}/members`、`/api/teams/{tid}/members/{uid}` | 列出或移除成員 | 查詢須為成員；移除依本人、管理員及擁有者規則 |
| PUT | `/api/teams/{tid}/members/{target_uid}/permissions` | 更新成員權限 | 擁有者或副管理員；副管理員權限變更僅限擁有者 |
| POST、DELETE | `/api/team-assets/{tid}/{aid}` | 分享資產至團隊、移除團隊關聯 | 分享須為資產擁有者且有上傳權限；移除須有團隊刪除權限 |
| GET、POST、DELETE | `/api/tags`、`/api/tags/custom`、`/api/tags/custom/{tgid}` | 列出、新增或刪除自訂標籤 | 登入；刪除須擁有該自訂標籤 |
| POST、DELETE | `/api/asset-tags/{aid}/{tgid}` | 新增或移除資產標籤 | 資產擁有者或共享團隊管理者 |

上傳接受 `.glb`、`.obj`、`.stl`、`.ply`；單檔 `.gltf` 不接受上傳。分析失敗時仍可能上傳，數值以零或未提供呈現。前端會嘗試為 GLB 提供解碼後的統計；多邊形數可能是估算。低模預覽可能因模型處理失敗而無法產生；預覽及短效網址只能降低暴露，不能防止接收者複製內容。

## 測試與前後端協作

```powershell
python -m unittest discover -s tests
# 先啟動本機服務；此腳本只送出 HTTP GET：
python scripts\smoke_test.py
```

Smoke test 固定檢查 `http://127.0.0.1:7777` 的 `/health`、未登入 `/api/assets` 及 `/.git/HEAD`；它不會建立測試資料。前端透過同源 `/api/...` 與後端互動，並由 FastAPI 在 `/` 提供靜態檔；請以專用前端發佈目錄部署，不要放入機密或其他不應公開的檔案。

授權條款請見 [LICENSE](LICENSE)。
