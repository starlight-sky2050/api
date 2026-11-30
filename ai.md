Q : 我想討論一個問題，就是我的檔案為啥會多出一堆老師給的檔案，可能是哪個環節出錯了

A :

這通常是**解壓縮**或 **Git Clone** 時的層級重疊造成的，是新手在管理專案時非常容易踩到的雷。

主要有以下 3 種最常見的踩雷情境：

* **解壓縮包中包（最常見）**： 老師給的 zip 檔解開後裡面自帶了一個 `fastapi-backend` 資料夾，但你在解壓或建立 VS Code 專案時，直接把這個資料夾「拖進」了你原本就開好的 `Dbs` 專案目錄裡，導致出現 `Dbs/fastapi-backend/app` 與外層 `Dbs/app` 雙層並存的狀況。
* **在現有專案內執行 `git clone`**： 你原本已經在 `Dbs` 資料夾開好專案，後來又在 `Dbs` 裡面執行了 `git clone <老師的專案網址>`。Git 會自動在裡面再建一個同名資料夾，把程式碼整包下載進去。
* **手動複製貼上時選錯目標資料夾**： 想把老師給的範例 `app` 抓進來時，沒有把舊的覆蓋或取代，而是直接把整包 `fastapi-backend` 夾帶複製進了根目錄。

fastapi-backend是我自己創建的，所以是我在git clone出了錯誤

---

Q : `app` 資料夾為什麼長這樣？

A :

* **`routers/`（路由層）**：專門寫 API 網址的地方^^！例如 `users.py` 處理使用者 API，`items.py` 處理商品 API。
* **`schemas/`（資料型別定義層）**：定義 API 輸入與輸出的 JSON 格式（使用 Pydantic），做資料驗證。
* **`repositories/` 或 `crud/`（資料庫存取層）**：專門負責對資料庫做新增、讀取、更新、刪除（CRUD）操作。
* **`core/`（核心設定層）**：放置全域設定，例如讀取 `.env` 密碼的設定檔（`config.py`）、資料庫連線池設定（`database.py`）或安全性驗證（`security.py`）。

---

Q : main.py 到底可以寫些什麼？

A :

`main.py` 是整個後端程式的 **「總開關與進入點（Entrypoint）」**。

* **應該寫**：
  1. 建立 `app = FastAPI()` 實體。
  2. 載入並註冊各個路由：`app.include_router(users.router)`。
  3. 設定 CORS（跨域權限）、中間件（Middleware）與啟動事件。
  4. 掛載靜態檔案：`app.mount("/", ...)`。
* **不該寫**：不要把幾十個 API 的具體商業邏輯全部塞在這裡，API 應該拆去 `routers/` 裡面寫。

Q : 這次新增 Team、User、Permission、Tag 實體時，完整需求與分層規範是什麼？

A :

新增實體時，依照 Asset 模組的 Repository Pattern，分成 SQLAlchemy Model、Pydantic Schema、Repository、FastAPI Router，並在 `app/main.py` 註冊模型和路由。`app/core/db.py` 的 `create_db_tables()` 也要將新模型的資料表加入建表清單。

* **Team**：資料表 `teams`。欄位為 `tid`（Integer 主鍵、自動遞增）、`team_name`（String(100)、不可為空、唯一）、`description`（String(500)、可為空）、`invite_code`（String(50)、不可為空、唯一）、`created_at`（預設 `datetime.utcnow`）。Schema 包含 `TeamBase`、`TeamCreate`、`TeamUpdate`、`TeamResponse`；建立時可自行提供邀請碼，未提供時自動產生。Repository 提供 CRUD 與 `get_by_invite_code()`。
* **User**：資料表 `users`，避免使用 PostgreSQL 保留字 `user`。欄位為 `uid`（Integer 主鍵、自動遞增）、`username`（String(100)、不可為空、唯一）、`email`（String(255)、不可為空、唯一）、`password`（String(255)、不可為空，儲存雜湊值）、`created_at`（預設 `datetime.utcnow`）。Schema 包含 `UserBase`、`UserCreate`、`UserUpdate`、`UserResponse`；回應不得包含 password，建立和更新時需將密碼雜湊後儲存。Repository 除 CRUD 外提供 `get_by_email()`、`get_by_username()`。
* **Permission**：資料表 `permissions`。欄位為 `pid`（Integer 主鍵、自動遞增）、`pcode`（String(100)、不可為空、唯一）。Schema 包含 `PermissionBase`、`PermissionCreate`、`PermissionUpdate`、`PermissionResponse`。Repository 除 CRUD 外提供 `get_by_pcode()`。
* **Tag**：資料表 `tags`。欄位為 `tgid`（Integer 主鍵、自動遞增）、`tag_name`（String(100)、不可為空、唯一）、`tag_type`（String(50)、可為空）。Schema 包含 `TagBase`、`TagCreate`、`TagUpdate`、`TagResponse`。Repository 除 CRUD 外提供 `get_by_name()`。

四個 Router 分別使用 `/api/teams`、`/api/users`、`/api/permissions`、`/api/tags` 作為 prefix，透過 `Depends(get_db_session)` 注入 SQLAlchemy Session。每個 Router 都提供列表 GET、建立 POST、單筆 GET、PATCH 更新及 DELETE；POST 回傳 201 Created，DELETE 回傳 204 No Content，不存在的單筆資料回傳 404。各 Response Schema 均使用 `ConfigDict(from_attributes=True)`，並只暴露該實體允許回傳的欄位。

---

Q : 如何為資料庫 View `v_team_members` 與 `v_asset_details` 新增唯讀 API？

A :

新增 `app/schemas/views.py` 定義 `TeamMemberViewResponse` 和 `AssetDetailViewResponse`，依 View 欄位提供對應的回應型別。`app/repositories/views.py` 的 `ViewRepository` 使用 SQLAlchemy `text()` 和綁定參數查詢 View；`app/routers/views.py` 提供 `GET /api/views/teams/{tid}/members` 及 `GET /api/views/assets/{aid}`，並在 `app/main.py` 註冊 router。這些端點只執行讀取；找不到資產詳細資料時回傳 404。實際查詢需以資料庫已建立這兩個 View 為前提。

---

Q : 如何透過 PostgreSQL Stored Function `add_team_member` 新增團隊成員？

A :

在 `app/schemas/team.py` 定義 `AddTeamMemberRequest`，包含 `uid` 和預設為 `False` 的 `is_owner`。`TeamRepository.add_member_via_function()` 透過 SQLAlchemy 執行 `SELECT add_team_member(:tid, :uid, :is_owner)`，並在成功後提交交易。`app/routers/team.py` 新增 `POST /api/teams/{tid}/members`，成功時回傳 201；呼叫 Function 失敗時回傳 HTTP 400。

---

Q : 如何讓新增團隊成員端點回傳 Stored Function 的實際錯誤訊息，並確保失敗交易回滾？

A :

Repository 將 SQLAlchemy `text()` 查詢存入 `query` 變數後，以綁定參數呼叫 Function。Router 捕捉例外後呼叫注入的 `session.rollback()`，並將 `str(exc)` 設為 HTTP 400 的 `detail`，因此可在 Swagger UI 看到底層錯誤文字。這種做法可能暴露資料庫內部資訊，正式環境應限制錯誤細節的可見範圍。

---

Q : 如何新增 `team_assets` 團隊與 3D 資產的多對多關聯模組？之後的對話也要記錄在 `ai.md` 。

A :

依照專案的 Repository Pattern，新增 `TeamAsset` ORM 模型、Pydantic Schema、Repository 與 `/api/team-assets` Router。關聯表以 `tid`、`aid` 作為複合主鍵，分別透過 `ON DELETE CASCADE` 參照 `teams`、`assets`，並以資料庫目前時間作為 `shared_at` 預設值。Router 提供列出團隊資產關聯、分享資產與解除關聯端點；缺少團隊或資產時回傳 404，重複關聯回傳 409，成功新增回傳 201，成功解除回傳 204。新增模型也需加入 `create_db_tables()` 的建表清單，並在 `app/main.py` 註冊 Router。已使用 SQLite 驗證新增、查詢、刪除及錯誤情境，並確認 OpenAPI 路由與 Python 編譯正常。

使用者希望後續與助理的對話也持續追加到本檔案；每次對話以本檔既有的 Q/A 形式，簡要記錄需求與處理結果，並避免記錄密碼、金鑰等機密。

---

Q : 如何讀取 `v_user_assets` 與 `v_team_assets`，以及移除不再使用的 `AssetDetailViewResponse`？

A :

在 `app/schemas/views.py` 新增 `UserAssetViewResponse` 與 `TeamAssetViewResponse`，欄位分別對應使用者資產 View 和團隊資產 View。`ViewRepository` 新增以綁定參數查詢兩張 View 的方法，`app/routers/views.py` 提供 `GET /api/views/users/{uid}/assets` 與 `GET /api/views/teams/{tid}/assets`，回傳對應的 response schema 列表。依照需求移除 `AssetDetailViewResponse`、舊的 `get_asset_details()` Repository 方法，以及 `GET /api/views/assets/{aid}` 路由。

---

Q : 如何補上團隊成員刪除端點、資產刪除權限檢查，並確認 View 列表查詢？

A :

在 `TeamRepository` 新增以綁定參數執行 `DELETE FROM user_teams WHERE tid = :tid AND uid = :uid` 的 `remove_member()`，並在 `app/routers/team.py` 新增 `DELETE /api/teams/{tid}/members/{uid}`；成功時回傳 204，沒有關聯時回傳 404。`app/routers/views.py` 已有使用者資產、團隊資產和團隊成員三個 GET View 查詢端點。檢視目前程式後，未找到登入身份驗證依賴或 Asset owner 欄位；原本的 `DELETE /api/assets/{aid}` 沒有權限檢查。使用者選擇暫緩資產刪除，因此已移除該路由及 Repository 刪除方法，避免未授權刪除；待身份驗證與權限模型確定後再重新實作。

---

Q : 如何在建立 3D 資產時接收並儲存上傳者的 `owner_id`？

A :

在 `AssetCreate` 新增必填 `owner_id: int`，並在 `Asset` ORM 模型新增對應欄位及 `users.uid` 外鍵。Repository 的建立方法命名為 `create_asset()`，以 Schema 驗證後的資料建立 ORM 物件並提交，因此 `owner_id` 會一併寫入 `assets` 表；資產 Router 改為呼叫此方法。

---

Q : 如何新增 `asset_tags` 3D 資產與標籤的多對多關聯模組？

A :

新增 `AssetTag` ORM 模型、`AssetTagCreate`/`AssetTagResponse` Schema、`AssetTagRepository` 與 `/api/asset-tags` Router。關聯表以 `aid`、`tgid` 作為複合主鍵，外鍵設定 `ON DELETE CASCADE`，`created_at` 使用資料庫目前時間。Repository 提供新增關聯、移除關聯與 JOIN `tags` 查詢標籤資訊；Router 提供 GET 列表、POST 新增和 DELETE 移除端點，並處理缺少資產/標籤及重複關聯。新模型已加入 `create_db_tables()` 清單，Router 已在 `app/main.py` 註冊。

---

Q : 如何新增 `user_team_permissions` 團隊成員權限關聯模組？

A :

新增 `UserTeamPermission` ORM 模型、Grant/Response Schema、Repository 與 `/api/team-permissions` Router。新表以 `uid`、`tid`、`pid` 作為複合主鍵，對 `user_teams(uid, tid)` 設定複合 CASCADE 外鍵，對 `permissions.pid` 設定 CASCADE 外鍵，並以資料庫目前時間產生 `created_at`。新增 `UserTeam` 的既有表 ORM 映射供 SQLAlchemy 解析複合外鍵，但不將該表加入自動建表清單；只註冊並建立 `user_team_permissions`。Repository 支援 grant、revoke 和 JOIN permissions 查詢 pcode；Router 提供成員權限 GET、POST 授權、DELETE 撤銷，並在成員或權限不存在、重複授權或無此關聯時回傳適當 HTTP 錯誤。

---

Q : 如何將新增與移除團隊成員的 API 從 Team 模組拆到獨立模組？

A :

新增 `app/routers/team_member.py`、`app/repositories/team_member.py` 與 `app/schemas/team_member.py`，將 `POST /api/teams/{tid}/members`、`DELETE /api/teams/{tid}/members/{uid}` 及其 Repository 操作與 request schema 移入新模組，並在 `app/main.py` 註冊 Router。原本 `app/routers/team.py` 與 `app/repositories/team.py` 保留團隊本身的 CRUD；API 路徑及既有 HTTP 回應行為維持不變。

---

Q : 如何完成 Google OIDC 登入與 JWT Cookie 驗證？

A :

使用 Authlib 的 Google OpenID Connect discovery 與 `openid email profile` scope，透過 `/api/auth/google/login` 和 `/api/auth/google/callback` 完成登入；callback 只接受有 `sub`、email 且 `email_verified` 為 true 的 Google 使用者，並以 `google_sub` upsert 到 `public.member`。`app/core/security.py` 以固定 HS256、issuer `wke-api`、必要的 `sub/iss/iat/exp` claims 建立及驗證 JWT，支援 HttpOnly Cookie 或 Bearer Header，並在每個請求查詢資料庫確認 member 仍存在。新增 `/api/auth/me` 與 `/api/auth/logout`，在 `main.py` 加入 SessionMiddleware 與 auth router；依專案登入規格，也以 `get_current_member` 保護 Notes Router，匿名請求在連資料庫前回傳 401。JWT/Session secrets 必須不同且至少 32 字元，正式 HTTPS 環境須啟用 Secure Cookie。`public.member` ORM 隨既有建表流程建立，並更新依賴與 `.env.example`。****使用 Authlib 的 Google OpenID Connect discovery 與 `openid email profile` scope，透過 `/api/auth/google/login` 和 `/api/auth/google/callback` 完成登入；callback 只接受有 `sub`、email 且 `email_verified` 為 true 的 Google 使用者，並以 `google_sub` upsert 到 `public.member`。`app/core/security.py` 以固定 HS256、issuer `wke-api`、必要的 `sub/iss/iat/exp` claims 建立及驗證 JWT，支援 HttpOnly Cookie 或 Bearer Header，並在每個請求查詢資料庫確認 member 仍存在。新增 `/api/auth/me` 與 `/api/auth/logout`，在 `main.py` 加入 SessionMiddleware 與 auth router；依專案登入規格，也以 `get_current_member` 保護 Notes Router，匿名請求在連資料庫前回傳 401。JWT/Session secrets 必須不同且至少 32 字元，正式 HTTPS 環境須啟用 Secure Cookie。`public.member` ORM 隨既有建表流程建立，並更新依賴與 `.env.example`。****

---

Q : 如何將認證身份改為核心使用者 `users` 加 Google 第三方綁定 `member` 的雙表架構？

A :

Google callback 以 `google_sub` 查找或建立綁定，在單一 SQLAlchemy transaction 內建立/更新核心使用者和 `public.member`，Google 登入回傳 `users.id` 作為 JWT `sub`。`GET /api/auth/me` 驗證 JWT 簽章與期限後，以 `users.id` LEFT JOIN `member` 取得 `id/name/email/picture`；核心使用者不存在時回傳 401。為保留既有指向 `users.uid` 的外鍵，`users.id` 維持與 `uid` 同值，舊式 username/email/password 欄位改為可空；新增 `member.user_id` 唯一外鍵。舊資料庫需先執行 `psql/migrations/20261025_users_member_identity.sql`。JWT issuer 版本化，舊 member ID token 需要重新登入。驗證包括 Python 編譯、PostgreSQL ORM DDL 編譯、repository 新增/更新與 profile 查詢路徑、JWT 驗證和 `/api/auth/me` 缺少使用者時的 401；尚未連實際 PostgreSQL 執行 migration。

---

Q : 如何將 `POST /api/assets` 綁定 JWT 驗證並由後端自動設定資產擁有者？

A :

將建立資產時的 `owner_id` 從 `AssetCreate` 輸入移除，改由已驗證的 JWT 使用者注入。`app/routers/asset.py` 的 `POST /api/assets` 使用 `Depends(get_current_user)`取得 `current_user`，從 `current_user["id"]` 傳入 Repository 的 `create_asset()`。`app/repositories/asset.py` 的方法簽章改為接受 `asset_data: dict[str, Any]` 與 `owner_id: int`，建立 ORM `Asset` 時將 `owner_id` 一併寫入 `assets` 表。既有 `get_current_user`會驗證 Authorization Bearer Token 或 HttpOnly Cookie，缺少 Token、Token 無效、簽章或期限錯誤及使用者不存在時回傳 `401 Unauthorized`。已編譯驗證三個修改檔案並確認無診斷錯誤，且沒有其他程式呼叫舊的 Repository 建立簽章。
--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

Q : 前端對話中曾要求實作哪些功能？

A :

前端工作區位於 `webui-lab`，使用原生 HTML、CSS 與 `js/app.js`，沿用既有 `makeElement` DOM輔助函式，不引入外部 UI 框架。主要完成新增資產 Modal、建立與加入團隊 Modal、資產詳情 `/assets/:id`、團隊工作區 `/teams/:id`、團隊設定、邀請代碼複製、解散確認、成員權限與動態成員數量。前端路由使用 `history.pushState`、`popstate`與 `renderRoute()`。

---

Q : 如何清理舊 Notes、Psycopg連線與 Repository？

A :

刪除 `app/core/db_test.py`、`app/repositories/notes.py`、`app/routers/notes.py`、`app/schemas/notes.py`。修正 `app/core/db.py`移除直接 Psycopg connection 與 `get_db_connection()`，保留 SQLAlchemy Session；修正 `app/main.py`移除 Notes Router import與註冊。全域搜尋確認無殘留舊 Psycopg import、Connection dependency或 Notes引用。執行 `python -m compileall -q app`成功。

---

Q : 如何擴充 User模型與個人資料 API？

A :

在 `app/models/user.py`新增 nullable的 `avatar_url`與 `bio` Text欄位。在 `app/schemas/user.py`新增 `UserProfileResponse`與 `UserProfileUpdate`。在 `app/routers/user.py`新增 JWT保護的 `GET /api/users/me`與 `PATCH /api/users/me`。PATCH僅允許更新display_name、bio、avatar_url。`app/repositories/user.py`的單次查詢使用 scalar subquery計算asset_count與team_count，並加入member email與picture fallback。新增 `psql/migrations/20261108_user_profile_fields.sql`。

---

Q : `GET /api/users/me`出現 `column users.uid does not exist`時如何修正？

A :

修正Repository主查詢與所有子查詢，統一使用 `User.id`：主欄位改為 `User.id.label("id")`、WHERE改為 `User.id == user_id`、資產計數改為 `Asset.owner_id == User.id`、團隊計數改為 `UserTeam.uid == User.id`、Member關聯改為 `Member.user_id == User.id`。回傳中計算 `profile_id = row["id"]`及 `user_code = f"{profile_id:010d}"`，Router直接建立Response，不重複格式化。

資料庫套用migration後確認`avatar_url`、`bio`、`id`欄位存在。以使用者ID 8建立JWT呼叫API，回傳HTTP 200。結果包含`id=8`、`user_code="0000000008"`、email、display_name、頭像fallback、bio、asset_count與team_count。原本的 `users.uid does not exist`錯誤已消失。

---

Q : 如何將 `GET /api/users/me`串接至前端 Topbar、UserMenu與 ProfileView？

A :

前端位於 `webui-lab/js/app.js`，新增 `fetchUserProfile()`呼叫相對路徑 `GET /api/users/me`，使用現有 JWT 待在 localStorage的常見 Token鍵或 `access_token` Cookie建立 Bearer Authorization Header，並設定 `credentials: "include"`。取得資料後更新 Topbar名稱與頭像、UserMenu名稱與email、`/profile`頁面的名稱、專屬編號、email、bio、asset_count與team_count。新增原生編輯個人資料Modal，送出 `PATCH /api/users/me`更新display_name與bio，成功後重新呼叫GET並刷新介面。樣式只修改必要的index、CSS與app.js，沿用makeElement建立節點。前端語法已由 `node --check js/app.js`驗證通過。

---

Q : `PATCH /api/users/me`修正主鍵查詢後仍出現資料庫欄位錯誤，如何處理？

A :

檢查實際 PostgreSQL `users` 資料表欄位後確認沒有 `username`欄位，因此移除 `User` Model 中不存在的 `username`映射；主鍵維持為 `id`。`UserRepository.get_by_id()`與`update()`改用 `session.get(User, user_id)`及傳入的使用者ID查詢，不再引用`User.uid`或`users.uid`。一般使用者回應Schema同步改為`id`欄位。以user ID 8的JWT重新驗證：GET、PATCH、重新GET、還原四次API呼叫均回傳HTTP 200；PATCH成功更新並讀回`display_name`與`bio`，測試值已還原。

---

Q : Google登入時如何避免覆蓋使用者自訂的display_name與avatar_url？

A :

修正 `app/repositories/member.py` 的 Google OAuth upsert邏輯。已有 `member/google_sub` 的Existing User不再執行 `UPDATE users SET display_name = Google name`，因此保留資料庫中的自訂名稱；只有新建立 `users`紀錄時才使用Google回傳的name作為預設display_name，若name為空則fallback為email前綴。Existing User的 `avatar_url`使用 `COALESCE(avatar_url, :picture)`，僅在欄位為空時填入Google picture；已有自訂頭像不會被覆蓋。Member資料仍同步email、email_verified，並保留既有picture/name。實際資料庫驗證Existing User自訂名稱與自訂頭像均保留，空頭像則成功填入Google picture；Python編譯與`git diff --check`通過。

---

Q : 如何修正新增資產時引用不存在的 `users.uid`，並補上資產刪除 API？

A :

`app/models/asset.py` 將 `owner_id` 外鍵改為 `users.id`，並確認資產主鍵是自動遞增的 `aid`。`app/repositories/asset.py` 使用 `aid` 實作 `get_by_id()`、`create()`、`update()`與`delete()`，保留 `create_asset()`作為舊呼叫相容介面。`app/routers/asset.py`新增 JWT 驗證的 `DELETE /api/assets/{aid}`，先檢查資產存在，再比對 `asset.owner_id`與目前使用者 ID；非擁有者收到指定403，擁有者刪除成功回傳 `{"detail":"Asset deleted successfully"}`，不存在回傳404。Python編譯與diff檢查通過，實際API驗證POST 201、非擁有者DELETE 403、擁有者DELETE 200、刪後GET 404。

---

Q : 前端如何將資產 API 串接至倉庫、建立 Modal 與資產詳情？

A :

`webui-lab/js/app.js`改由 `GET /api/assets`載入並渲染 Dashboard與倉庫資產，新增 `POST /api/assets` Modal提交流程，並以`GET /api/assets/{aid}`載入詳情。新增資產Modal欄位對應`asset_name`、`description`、`path`、`poly_count`、`vert_count`與`texture_resolution`，名稱與路徑未填時禁止送出，成功後刷新清單。詳情頁顯示資產規格與檔案路徑；只有 API 回傳的`owner_id`等於登入者`id`才顯示刪除按鈕，確認後呼叫DELETE並返回`/assets`。由於原本 `AssetResponse`未包含owner_id，經確認後同步在`app/schemas/asset.py`加入該欄位。前端使用既有`makeElement()`與Bearer/Cookie認證，不引入框架。驗證包含瀏覽器 mock API測試卡片、詳情、建立後刷新及刪除流程；FastAPI實測清單與詳情含owner_id、POST 201、DELETE 200，新增測試資產已清除。`node --check`、`python -m compileall`及`git diff --check`通過。

---

Q :

請幫我將系統的資產儲存方式升級為「串接使用者個人 Google Drive (`drive.file` 權限)」，目前暫時不需實作 Three.js 預覽渲染，專注於檔案上傳、雲端儲存、容量讀取與下載/刪除：

⚠️ 請嚴格遵守以下開發限制規範：

1. 前端程式碼請依照現有 ES Modules 架構修改（`js/views/assetsView.js`、`js/views/dashboardView.js`、`js/core/api.js`），沿用 `makeElement` 輔助函式。
2. 資料庫欄位新增請同步更新 SQLAlchemy Model 與撰寫對應的 Alembic Migration 腳本。

### 一、 資料庫與 OAuth 登入權限升級：

1. `users` 資料表 (`app/models/user.py`)：

   - 新增 `google_refresh_token: Mapped[str | None] = mapped_column(String(500), nullable=True)` 欄位，用來保存離線存取憑證。
   - 產生並套用 Alembic Migration。
2. Google OAuth 登入流程 (`app/routers/auth.py` 或 OIDC 設定)：

   - 在授權請求的 `scope` 中加入 `https://www.googleapis.com/auth/drive.file`。
   - 在授權網址參數加上 `access_type="offline"` 與 `prompt="consent"`，確保登入回調時能取得 `refresh_token` 並寫入該使用者的 `users.google_refresh_token` 欄位。

### 二、 後端 Google Drive 服務與資產 API (`app/services/gdrive.py` & `app/routers/asset.py`)：

1. 建立 Google Drive 服務模組 (`app/services/gdrive.py`)：

   - 利用使用者的 `google_refresh_token` 初始化 Drive v3 Service。
   - 實作 `upload_to_drive(user, file: UploadFile)`：自動在該使用者的 Google 雲端根目錄尋找或建立名為 `FORM_3D_Assets` 的資料夾，將上傳的檔案存進去，回傳 `(drive_file_id, web_view_link, file_size_bytes)`。
   - 實作 `delete_from_drive(user, drive_file_id)`：當資產被刪除時同步刪除雲端檔案。
   - 實作 `get_drive_quota(user)`：呼叫 Drive API `about().get(fields="storageQuota")` 取得使用者真實的已用容量與總容量。
2. 改造資產端點 (`app/routers/asset.py`)：

   - 修改 `POST /api/assets` 為支援 `multipart/form-data` 接收真實檔案 (`file: UploadFile = File(...)`) 以及表單欄位 (`asset_name`, `description`, `poly_count`, `vert_count`, `texture_resolution`)。
   - 上傳至 Google Drive 後，將回傳的 `drive_file_id` 存入 `assets.path`（或新增 `drive_file_id` 欄位），並將檔案資訊寫入 PostgreSQL。
   - 修改 `DELETE /api/assets/{aid}`：在擁有者驗證通過後，同步呼叫 `delete_from_drive` 清理雲端檔案。
   - 新增 `GET /api/users/me/storage` 端點：回傳當前使用者的 Google Drive 真實容量資訊（若未綁定 Google 帳號則回傳預設本地計算值）。

### 三、 前端上傳表單與容量進度條串接 (`js/views/assetsView.js` & `js/views/dashboardView.js`)：

1. 「+ 新增資產 Modal」(`js/views/assetsView.js`)：

   - 將原本手動輸入「檔案路徑」的文字框，改為 `<input type="file">` 檔案選擇器（支援選取 `.glb`, `.gltf`, `.fbx`, `.obj`, `.zip` 等檔案）。
   - 點擊【建立】時使用 `FormData` 打包檔案與表單欄位，發送 `POST /api/assets`（注意：使用 `FormData` 時瀏覽器會自動帶入 `multipart/form-data` boundary，請勿手動寫死 `Content-Type: application/json`）。
   - 上傳期間顯示「正在上傳至 Google 雲端...」Loading 狀態，完成後關閉 Modal 並刷新倉庫清單。
2. 左下角儲存空間進度條 (`dashboardView.js` / 全域 Sidebar)：

   - 呼叫 `GET /api/users/me/storage` 取得真實的已用 GB 與總配額 GB，動態更新進度條寬度與文字顯示。

完成後請在輸出結果的最下方，使用 `[Event → Function → DOM Change]` 格式詳細向我說明改動內容。

A（進度）:

我會先確認現有登入、資產 API、前端與資料庫遷移流程，再依現有架構完成整合並驗證；實際套用遷移前也會確認可用的資料庫設定。

A（進度）:

目前前端位於另一個工作目錄，且兩邊都有既有未提交修改；我會保留並整合這些修改。既有資產只有路徑、沒有檔案大小，因此新舊資產會分別處理，避免誤刪舊資料。

A（進度）:

接下來會完成 Drive 上傳、下載與刪除的完整路徑，並讓容量查詢失敗時明確顯示錯誤，而不是冒充本地配額。舊版僅記錄路徑的資產不會被當成 Drive 檔案刪除。

A（進度）:

資料庫遷移已套用並確認欄位存在；目前後端整合測試已通過。接下來會檢查實際瀏覽器中的上傳表單、容量顯示與下載互動，並補上部署及舊資料限制說明。

A :

已完成 Drive 整合，並套用 Alembic 遷移。7 項後端測試與瀏覽器模擬測試通過；**尚未以真實 Google 帳號驗證**。請啟用 Drive API，並重新登入授權。舊版僅記錄路徑的資產無法下載。

[Google 登入 → `google_callback` → 重導頁面並載入使用者資料]
[選檔並建立 → `createAssetFromModal` → 顯示上傳中、完成後關閉視窗並刷新清單]
[載入容量 → `refreshStorage` → 更新側欄與總覽進度條]
[下載／刪除 → 資產 API → 下載原檔或刷新清單與容量]

---

Q :

在執行 `POST /api/assets` 上傳至 Google Drive 時，`app/services/gdrive.py` 第 46 行報錯：
`TypeError: Got an unexpected keyword argument page_size`

請幫我修復 `app/services/gdrive.py`：

1. 將 `service.files().list(...)` 中的參數 `page_size` 改為 Google Drive API v3 正確的駝峰式命名 `pageSize`（例如 `pageSize=1`）。
2. 順便檢查整支 `app/services/gdrive.py` 中所有呼叫 Google Drive API 的方法（如 `files().list`、`files().create`、`files().get`、`files().delete`、`about().get`），確保所有參數名稱皆符合 camelCase 規範（例如 `pageSize`、`fields`、`supportsAllDrives`、`media_body` 等），避免出現 Python snake_case 參數報錯。

修復完成後請列出修改的行數與內容。

A（進度）:

我會先以實際安裝的 Drive v3 client 檢查各方法可接受的參數，修正後加入能重現此錯誤的測試。

A :

已修復：

- `app/services/gdrive.py:50`：`page_size=1` 改為 `pageSize=1`。
- `tests/test_drive_assets.py:130`：新增 Drive client 參數回歸測試；另於第 7–8 行加入測試所需匯入。

其餘呼叫參數已確認可被 client 接受；`media_body` 是 Python client 的正確寫法。8 項測試通過，未連線真實 Drive。

---

## 團隊細粒度權限系統

Q：

依現有 `Permission`、`UserTeam` 與 `UserTeamPermission` 架構，建立團隊資產下載、上傳、移除及副管理員權限；後端需執行成員資格及權限檢查，前端依權限顯示操作與成員權限勾選框。

決策：

- 舊 `asset_download` 授權遷移至 `asset:download`；舊 `team_admin` 不自動升級為副管理員，避免增加權限，由管理員重新指派。
- 暫時保留可重複使用的邀請碼加入方式；未來再實作需要副管理員同意才能加入。邀請碼可被轉傳，隱藏邀請碼無法撤銷先前已分享的代碼。

A：

- `app/core/permissions.py`：定義 `asset:download`、`asset:upload`、`asset:delete`、`team:sub_admin`，新增 `check_team_permission`；團隊管理員具備全部權限，其他使用者必須是成員且具備對應權限。
- `alembic/versions/20261122_team_permissions.py`：以可重複執行方式新增權限代碼並複製舊下載授權；遷移已套用至 PostgreSQL，版本為 `20261122_team_permissions`。
- 資產下載：資產擁有者直接放行；其他使用者須在任一關聯團隊具有下載權限，或為該團隊管理員。下載使用資產擁有者的 Google Drive 憑證。
- 團隊資產：分享需具備上傳權限且只能分享自己擁有的資產；新舊移除端點均需刪除權限，且只移除團隊關聯，不刪除原始資產或 Drive 檔案。
- 團隊管理：管理員或副管理員可編輯團隊及管理非管理員成員；禁止移除管理員，只有管理員可解散團隊或指派、撤銷副管理員權限。
- `PUT /api/teams/{tid}/members/{target_uid}/permissions`：原子更新四種受管理權限，保留其他自訂權限；舊權限端點同樣禁止變更管理員權限及繞過授權規則。
- 團隊資產、成員及資產檢視端點加入成員驗證；一般成員的團隊回應不包含邀請碼。系統權限代碼受保護，不能透過一般權限 API 修改或刪除。
- `C:\webui-lab\js\views\teamsView.js` 及樣式：管理員顯示全權限徽章；其他成員顯示四個勾選框，依操作者權限停用。修改失敗時還原勾選；分享、移除、設定、邀請、解散及離開操作依角色顯示。
- 更新 `README.md` 說明權限、遷移及邀請碼限制。

驗證：23 項自動測試通過，包括權限防越權、舊端點、團隊資產操作及遷移冪等性；瀏覽器以模擬 API 驗證權限勾選、失敗還原與按鈕顯示。

[開啟團隊 → 載入成員與權限 → 顯示管理員徽章及可用操作]
[勾選權限 → 驗證並更新成員權限 → 顯示結果；失敗時還原勾選]
[分享、下載或移除 → 驗證團隊權限 → 更新資產清單或下載檔案]
[編輯、踢除或解散 → 驗證管理角色 → 顯示或執行允許的操作]

---

## RustFS 儲存與團隊權限重構

Q：

請從頭重構儲存與權限架構，徹底移除 Google Drive 雲端儲存及 `Permission`、`UserTeamPermission` 資料表，改用 RustFS（S3 相容物件儲存）與 5 分鐘限時預簽章網址，並將團隊權限扁平化為 `UserTeam` 上的 Boolean 欄位。前端沿用 ES Modules 與 `makeElement`；保留 `app/services/mesh_analyzer.py`。

具體需求：

1. 移除舊 Drive 服務、權限模型與 Drive 測試，清理相關匯入及路由。
2. 移除 `users.google_refresh_token`，以 `assets.object_key` 取代 `drive_file_id`；`user_team` 保留 `is_owner`，新增預設為 `False` 的 `is_sub_admin`、`can_download`、`can_upload`、`can_delete`。建立並套用 Alembic 遷移。
3. 建立 RustFS 服務，透過環境變數設定 S3 endpoint、存取金鑰、bucket 與 region；bucket 保持私有，支援建立 bucket、上傳、刪除及產生 300 秒有效且帶下載檔名的預簽章網址。
4. 管理員擁有全部團隊權限；副管理員繼承三項資產權限並可管理一般成員，但不可修改或踢除管理員、指派副管理員或解散團隊。權限更新端點接收四個布林欄位，副管理員啟用時強制儲存三項資產權限。團隊清單應正確顯示成員總數。
5. 資產上傳先分析再存入 RustFS；下載須驗證擁有權或團隊下載權限，並回傳預簽章網址；僅資產擁有者可徹底刪除。個人空間以資料庫檔案大小總和計算，預設配額 10 GB。
6. Google OAuth 僅要求 `openid email profile`，不強制 consent 或 offline access，登入後導向首頁。團隊成員權限以下拉選單與四個 checkbox 顯示；管理員顯示全權限徽章。資產下載由瀏覽器直連 RustFS。
7. 完成後以 `[Event → Function → DOM Change]` 格式說明。

決策：

- 原資料庫有 4 筆 Google Drive 資產。使用者選擇不搬移檔案，接受遷移後這些資產無法下載；保留資產紀錄。
- 實際資料庫的 `user_teams` 和 `user_team_permissions` 由其他 PostgreSQL 角色擁有；應用程式角色無權執行遷移。使用者目前無法以具備權限的角色套用遷移。

A：

- 移除 Drive 儲存、舊權限模型及相關路由，保留 mesh analyzer；Google OAuth 不再索取 Drive 權限或保存 refresh token。
- 新增 `app/services/storage.py`：私有 bucket 檢查及建立、S3 上傳與刪除，以及 300 秒 S3v4 預簽章下載網址。
- 新增 `alembic/versions/20261129_rustfs_flat_permissions.py`：將 `user_teams` 改名為 `user_team`、轉換既有受支援的權限、移除舊權限表和 Drive 欄位，新增 `object_key`。舊 `team_admin` 不自動提升為副管理員，自訂權限不保留；Drive 檔案不搬移，遷移不可逆。
- 團隊 API 使用布林權限及角色檢查；只有管理員可管理副管理員，副管理員可管理一般成員。資產上傳、下載、刪除及個人空間查詢改用 RustFS 與資料庫大小。
- 前端權限選單儲存四個布林值；副管理員勾選時自動勾選並鎖定三項資產權限。下載改為取得網址後直連 RustFS；儲存空間畫面移除 Drive 重新授權提示。
- 9 項自動測試通過；已實際驗證 RustFS 上傳及預簽章下載，也以 PostgreSQL 暫存資料表驗證遷移、權限轉換和相依 view。未驗證實際瀏覽器 UI。
- **尚未完成實際資料庫遷移**：`alembic upgrade head` 因資料表擁有權不足而失敗，交易已回滾；確認應用程式資料庫仍在 `20261122_team_permissions`。需由有權限的角色對應用程式資料庫執行遷移；遷移前 API 會拒絕啟動。

[點擊權限設定 → `teamsView` → 展開選單；副管理員勾選並鎖定三項資產權限]
[點擊下載資產 → `assetsView` → 取得預簽章網址，瀏覽器直連下載]
[登入成功 → `google_callback` → 導向首頁，不再要求 Drive 授權]
[載入儲存資訊 → `updateStorageUI` → 顯示已用空間與 10 GB 配額]

---
