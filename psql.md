[starlight-sky2050/api](https://github.com/starlight-sky2050/api)

# W01–W12

## W1：FastAPI 專案架構與基礎 API

### 本週核心觀念

學習以 FastAPI 建立路由、使用 Pydantic 驗證資料，並透過 OpenAPI／Swagger 觀察輸入與回應。Git 與依賴清單用來追蹤開發變更。

### 我的專案實際做法

- [app/main.py](app/main.py) 提供 `GET /health`、`GET /api/health`、`GET /version` 與 `GET /api/version`，並註冊各資源 router。
- 我以 [app/schemas/asset.py](app/schemas/asset.py) 的資產資料模型及 [app/routers/asset.py](app/routers/asset.py) 取代教材的 `Item`／`POST /items` 範例；不能把它寫成 FORM 現存路由。
- [requirements.txt](requirements.txt) 列出依賴；`git log` 可見早期 `e72c572` 的 `W1: FastAPI Test`。這是提交紀錄，不是現行服務成功的證明。

### 驗證方式

我已驗證健康檢查回傳 `"status": "ok"`，版本查詢回傳 `"version": "0.1.0"`。

在服務已啟動後開啟 `http://127.0.0.1:7777/docs`，並執行：

```powershell
curl.exe http://127.0.0.1:7777/api/health
curl.exe http://127.0.0.1:7777/api/version
git --no-pager log --oneline -10
```

### 心得

這週我透過健康檢查與版本端點，確認 FastAPI 能回傳預期的資料，不過只大概知道FastAPI與前端網頁的關係而已。由於我不想留下無用的 `Item` ，我將資料驗證對應到 FORM 的資產功能，讓練習與專案需求連結。接下來我想繼續熟悉 Swagger，並驗證輸入錯誤時的回應。

## W2：PostgreSQL 安裝與連線

### 本週核心觀念

區分 PostgreSQL 服務是否可達、登入角色是否有權限，以及應用程式連線設定是否正確；密碼不應寫進程式或筆記。

### 我的專案實際做法

- [app/core/db.py](app/core/db.py) 從環境設定取得 `DATABASE_URL`，以 SQLAlchemy `create_engine` 和同步 `Session` 操作 PostgreSQL；driver 為 `psycopg`，不是直接手寫 connection 的舊版 notes 範例。
- Git 有 `6d28e4f` PostgreSQL 連線歷史，`67c3f05` 則記錄移除舊 notes／直接 psycopg 寫法；目前不應把 `notes` 或 `/api/note` 當成現存 FORM 功能。

### 驗證方式

在 pgAdmin Query Tool 執行：

```sql
SELECT current_database(), current_schema(), current_user;
SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public' ORDER BY table_name;
```

用專案的虛擬環境透過 SQLAlchemy 連進去實測，連線正常。

### 心得

這週我開始了解 FastAPI 如何透過 SQLAlchemy 和 psycopg 連接 PostgreSQL，也知道連線成功不代表資料表和權限都符合程式的需求。透過查詢資料庫資訊，我能確認自己連到哪個資料庫，以及目前有哪些資料表。接下來我還需要更熟悉 SQLAlchemy 的 Session 和資料庫權限設定。

## W03：Run FastAPI as Web App and API

### 本週核心觀念

讓同一個 FastAPI 服務提供 API 與網頁，並區分瀏覽器快取、靜態檔案路徑及 API 回應。教材總覽的 ORM 與版本化 schema 也在此對照。

### 我的專案實際做法

- [run.bat](run.bat) 啟動 `app.main:app`，監聽 `0.0.0.0:7777` 並啟用 reload。[app/main.py](app/main.py) 僅在相鄰的 `webui-lab` 目錄存在時掛載靜態網站；目前工作區有該目錄，不代表其他部署環境也有。
- ORM model 位於 [app/models](app/models/)，版本化腳本位於 [alembic/versions](alembic/versions/)。
- [app/core/db.py](app/core/db.py) 使用 `metadata.create_all` 建立缺少的 ORM 表；這不會替既有表完成欄位遷移，也不會建立 Alembic 的升級紀錄或替代 View migration。

### 驗證方式

```powershell
.\.venv\Scripts\alembic.exe heads
.\.venv\Scripts\alembic.exe history
# 只有在確認連線到預期資料庫後，才查詢實際版本：
.\.venv\Scripts\alembic.exe current
```

* **本機服務與 API 文件**：啟動本機服務後，主控板首頁可正常渲染（側邊欄導覽、統計摘要、近期資產與團隊區塊皆正常載入），`/docs`（FastAPI Swagger UI）亦能正常顯示各功能群組與端點清單。
* **API 請求回應檢查**：依首頁載入時的後端請求日誌，主要初始化讀取端點皆正常回傳 `200 OK`，未出現明顯例外或找不到路由的情況。
* **資料庫版控狀態確認**：於本機開發環境補查 Alembic 狀態，`heads` 與 `current` 皆一致指向目前最新版本（`20261215_team_views (head)`），`history` 亦維持單線演進、無分岔；因本項屬後續迭代過程中補做的確認，版本紀錄已涵蓋儲存架構、權限、標籤、縮圖／頭像及 SQL View 等多輪調整。

### 遇到的問題與排查紀錄

* **早期驗證與專案現況的時間差**：本週次原需確認的項目是於後續補查，此時專案已完成多輪功能與資料結構調整，因此僅以現行版本確認服務、API 與版控狀態一致，不再回退至早期狀態比對。
* **版本紀錄與實際 Schema 差異**：`alembic_version` 與 `head` 一致僅代表 migration 紀錄已同步，並不直接證明所有資料表欄位型別與 ORM Model 完全相符；已知的結構差異已集中記錄於 W05。
* **起始腳本限制（非從零建表）**：Alembic 最早的 root 腳本（`20261120_drive`）為修改既有資料表，而非從空庫建表的完整腳本；未來若需重建資料庫，仍須先釐清既有 schema 與初始 SQL 再規劃遷移。
* **驗證範圍**：本次僅於本機開發環境確認，未額外涵蓋遠端部署或瀏覽器快取停用測試。

### 心得

這週我更了解 FastAPI 除了提供 API，也能讓使用者透過瀏覽器開啟網頁。檢查首頁和 API 文件後，我對前端畫面與後端請求之間的關係有了比較具體的認識。另外，確認 Alembic 版本時，我也發現版本一致不代表資料庫結構一定完全正確，之後還需要繼續注意 migration 和實際資料表的差異。

## W04：CRUD API 完整實作

### 本週核心觀念

將 HTTP 路由、資料驗證、持久化與授權分工；建立、讀取、修改、刪除不能只看成功路徑，也要確認無權限與資源不存在時的回應。

### 我的專案實際做法

- [app/routers/asset.py](app/routers/asset.py) 實作 `POST /api/assets`、`GET /api/assets`、`GET /api/assets/{aid}`、`PATCH /api/assets/{aid}`、`DELETE /api/assets/{aid}`；上傳也涉及 [storage.py](app/services/storage.py) 的 RustFS 物件儲存。(以前是透過 google drive api 儲存到使用者自己的雲端，但因為有資案漏洞，已改成使用 RustFS 儲存)
- [app/repositories/asset.py](app/repositories/asset.py) 處理資料查詢，`AssetResponse` 等 schema 限制回應欄位；修改及徹底刪除資產會檢查擁有者。
- 前端 [`assetsView.js`](../webui-lab/js/views/assetsView.js) 呼叫資產 API；團隊分享是另外的 `POST /api/team-assets/{tid}/{aid}`，不是把資產擁有權轉移給團隊。

### 驗證方式與實測紀錄

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

* **單元測試驗證**：於專案目錄執行上述指令，23 項測試全數通過。
* **實機 CRUD 與權限驗證**：考量單元測試採隔離環境，已另於本機確認 PostgreSQL 與 RustFS 就緒後，登入測試帳號透過 `/docs` 與前端介面完成測試資料的 CRUD 操作，並確認非擁有者請求皆正確遭到拒絕。
* **失敗回滾與清理驗證**：已完成上傳或資料庫寫入失敗時的交易回滾及已上傳物件清理測試，結果符合預期。

### 遇到的問題與排查紀錄

* **雙系統一致性考量（資料庫與物件儲存）**：資產上傳同時牽涉 PostgreSQL 與 RustFS 兩個系統，無法單靠資料庫 Transaction 確保原子性，因此需在應用層搭配失敗回滾與已上傳物件清理機制；後續若修改上傳或儲存流程，仍需同步檢視異常路徑的處理。
* **隔離測試與實機環境的差異**：`unittest` 的隔離測試主要用來驗證程式邏輯，無法單獨代表實際資料庫與物件儲存連線皆已就緒，因此本次以「單元測試＋實機端點操作」交叉確認完成驗證。

### 心得

這週我透過資產功能練習 CRUD，對路由、資料驗證和資料庫查詢各自負責的工作有了更清楚的認識。我也發現上傳資產不只是新增一筆資料，還要考慮檔案儲存、使用者權限和失敗時的清理。透過測試成功與失敗的情況，我更了解功能能運作和資料能被正確保護同樣重要。

## W05：關聯式設計：view {#DbView}

### 本週核心觀念

以主鍵、外鍵及中介表表達一對多、多對多；View 可以封裝可重用的 JOIN，但不自動代替授權，也不保證效能優於直接查詢。應留意 N+1 查詢。

### 我的專案實際做法

- `assets.owner_id` 指向 `users.id`；`user_team` 連接使用者與團隊，`team_assets` 連接團隊與資產，`asset_tags`、`user_tags` 連接標籤。實際欄位見 [app/models](app/models/)。
- 定義 `public.v_team_asset_details`（團隊、分享關係、資產、擁有者）及 `public.v_team_summary`（團隊與成員數）；[team_views.py](app/repositories/team_views.py) 讀取前者並批次取得標籤。
- 教材的旅遊景點查詢與教務範例不是 FORM 路由；我以團隊資產的需求作對照，不把它們當成已完成的功能。

### 資料表結構總覽

FORM 資料庫共 9 張核心資料表，欄位與 ORM 模型對齊，結構如下：


| 資料表        | 主鍵／重要約束與外鍵                                                      | 欄位                                                                                                                                                                                                                                      |
| :------------ | :------------------------------------------------------------------------ | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `users`       | PK`id`；UQ `email`（已移除 `display_name` 唯一約束 `users_username_key`） | `id`, `display_name`, `email`, `password`, `created_at`, `avatar_url`, `bio`, `avatar_object_key`                                                                                                                                         |
| `member`      | PK`id`；UQ `google_sub`, `user_id`；FK `user_id → users(id)` (`CASCADE`) | `id`, `google_sub`, `email`, `name`, `picture`, `email_verified`, `created_at`, `updated_at`, `user_id`                                                                                                                                   |
| `assets`      | PK`aid`；FK `owner_id → users(id)` (`SET NULL`)                          | `aid`, `asset_name`, `description`, `path`, `poly_count`, `vert_count`, `texture_resolution`, `is_pot`, `created_at`, `owner_id`, `object_key`, `file_name`, `file_size_bytes`, `tri_count`, `preview_object_key`, `thumbnail_object_key` |
| `teams`       | PK`tid`；UQ `invite_code`                                                 | `tid`, `team_name`, `description`, `invite_code`, `created_at`, `avatar_object_key`                                                                                                                                                       |
| `user_team`   | 複合 PK`(uid, tid)`；FK (`CASCADE`)                                       | `uid`, `tid`, `is_owner`, `joined_at`, `is_sub_admin`, `can_download`, `can_upload`, `can_delete`                                                                                                                                         |
| `team_assets` | 複合 PK`(tid, aid)`；FK (`CASCADE`)                                       | `tid`, `aid`, `shared_at`                                                                                                                                                                                                                 |
| `tags`        | PK`tgid`；UQ `tag_name`、`lower(tag_name)` 唯一索引                       | `tgid`, `tag_name`, `tag_type`                                                                                                                                                                                                            |
| `asset_tags`  | 複合 PK`(aid, tgid)`；FK (`CASCADE`)                                      | `aid`, `tgid`, `created_at`                                                                                                                                                                                                               |
| `user_tags`   | 複合 PK`(uid, tgid)`；FK (`CASCADE`)                                      | `uid`, `tgid`, `created_at`                                                                                                                                                                                                               |

### ORM 與資料庫一致性整理

整理前先在 pgAdmin 跑完 8 項資料完整性檢查（`member.user_id` 空值與重複、`member.email_verified`／`created_at`／`updated_at` 與 `asset_tags.created_at` 空值、`assets.owner_id` 空值、`users.display_name` 重複），結果**全為 0**。

接著透過 Alembic 與 ORM 調整完成對齊：


| 調整項目                    | 做法                                                                                                                                              |
| :-------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------ |
| `member`／`asset_tags` 約束 | `member.user_id`、`email_verified`、`created_at`、`updated_at` 及 `asset_tags.created_at` 補上 `NOT NULL`；`member.user_id` 補上 `UNIQUE`         |
| `assets.owner_id`           | ORM 改為`nullable=True`、`ondelete="SET NULL"`，與資料庫一致，並處理無擁有者資產的回應                                                            |
| `users` 欄位規則            | ORM 的`email`、`display_name` 改為 `nullable=False`；移除資料庫 `display_name` 的唯一約束 `users_username_key`，避免 Google 登入同名衝突          |
| 時間欄位時區                | `asset_tags.created_at`、`member.created_at`、`member.updated_at`、`user_team.joined_at` 由無時區 `timestamp` 依 `Asia/Taipei` 轉為 `TIMESTAMPTZ` |
| `v_team_asset_details` View | 以`CREATE OR REPLACE VIEW` 將擁有者關聯由 `INNER JOIN` 改為 `LEFT JOIN`，避免 `owner_id` 為 NULL 的已共享資產被漏掉                               |

### 心得

這週我透過 FORM 的資產、團隊與標籤，了解資料表如何用外鍵和中介表建立關聯，也學到可以用 View 整理重複的查詢。檢查資料庫時，我發現 ORM 的設定和實際資料表不一定一致，修改前還要先確認資料、時區與物件權限。這次調整 View 的連接方式也讓我明白，查詢寫法會影響哪些資料被保留下來。

## W06：身份驗證（JWT / OAuth2） {#OAuth}

### 本週核心觀念

區分 authentication（確認身分）與 authorization（判斷操作權限）；Google OAuth／OIDC 處理第三方身分，本系統 JWT 與團隊權限則保護 FORM 資源。

### 我的專案實際做法

- [app/routers/auth.py](app/routers/auth.py) 提供 `GET /api/auth/google/login`、`GET /api/auth/google/callback`、`GET /api/auth/me` 及 `POST /api/auth/logout`；[app/core/security.py](app/core/security.py) 驗證本系統身分。
- [app/models/user.py](app/models/user.py) 的 `users` 是系統使用者；[app/models/member.py](app/models/member.py) 的 `member` 保存 Google 身分連結。資產以 `users.id` 作擁有者關聯，不能把 Google 的識別值當成同一個 ID。
- 本次唯讀查證 `member.user_id` 外鍵存在，但資料庫尚未符合模型的非空及唯一約束，不能只依模型推論資料庫已強制一對一關係。(已進行修改，詳見 W05)
- [app/core/permissions.py](app/core/permissions.py) 與團隊權限欄位用於區分下載、上傳及移除；前端登入入口見 [`authView.js`](../webui-lab/js/views/authView.js)。

### 驗證方式與實測紀錄

於測試環境使用 Google 測試帳號實測登入流程與權限控管（測試過程不重複開啟舊 callback 網址，亦不保存一次性授權碼）：

1. **登入前驗證**：未登入時呼叫 `GET /api/users/me`，確認未通過驗證並拒絕存取（401）。
2. **登入後驗證**：完成 Google OIDC 登入後呼叫 `GET /api/users/me`，確認正確取得使用者資訊（200）。
3. **角色權限驗證**：以不同團隊成員角色及非成員帳號測試 `GET /api/assets/team-pool?tid={tid}` 與相關資產操作，確認越權請求被正確攔截（403）。
4. **登出驗證**：執行登出後確認 session／cookie 已失效，重新呼叫 `GET /api/users/me` 回到未登入狀態。

### 設計差異與驗證結果

- **改採 Google OIDC 取代傳統帳密登入**：教材以帳號密碼註冊／登入為例，本專案改用 Google OIDC 進行身分驗證，因此未提供帳密註冊與登入路由（資料表保留欄位僅為結構設計考量，不視為已提供帳密登入功能）。
- **登入與授權機制確認**：已完成 Google OAuth 往返流程、redirect URI、JWT 過期／session 與 cookie 行為，以及角色權限控管的實測，目前運作正常。

### 心得

這週我更清楚身分驗證和權限控管的差別：登入只能確認使用者是誰，還要根據團隊角色判斷可以操作哪些資產。透過 Google OIDC 登入和前後端的驗證流程，我也了解外部身分與系統使用者資料之間的關聯。實測未登入、非成員和登出後的情況，讓我知道除了確認登入成功，也要檢查沒有權限時是否能正確拒絕存取。

## W07：EER Model and AI Gen Data {#EER}

### 本週核心觀念

用 ER/EER 分析實體、鍵與關係，再用可控測資和自動化測試驗證；AI 產生的資料仍需檢查外鍵、唯一性與隱私。

### 我的專案實際做法

- FORM 的實際實體是 `users`、`member`、`assets`、`teams`、`tags` 與各關聯表，並非教材教務系統的繼承模型。[app/models](app/models/) 是畫圖時的依據；`user_team`、`team_assets` 使用複合鍵。
- [tests/test_asset_list_security.py](tests/test_asset_list_security.py) 使用 SQLite 隔離資料庫、FastAPI TestClient 和 migration 中的 View SQL 測試資產權限；[tests/test_teams_api.py](tests/test_teams_api.py) 測試團隊 API。
- 本次執行後端 unittest 23 項，以及前端 `node --test tests\team-workspace.test.mjs tests\assets-tags.test.mjs` 14 項，均通過。

## W08：Schema and Reuse Data Views {#ReuseView}

### 本週核心觀念

PostgreSQL schema 是物件命名空間，權限、`search_path` 和 View 的存取者／擁有者都要分開思考；重用 View 不等於把應用程式授權移交給資料庫。

### 我的專案實際做法

- 我目前在 View migration 和 repository 中使用 `public.v_team_asset_details` 與 `public.v_team_summary`，沒有在已檢查的 FORM 程式中建立教材的 `academic_eer`、`eer_subclass` 或 `eer_co`。
- 指定團隊查詢由 [app/routers/asset.py](app/routers/asset.py) 先檢查成員資格，再呼叫 [team_views.py](app/repositories/team_views.py) 查 View；View 本身不取代成員授權。
- 目前採用同步 SQLAlchemy Session，尚未導入 Async ORM（目前判斷改動成本高，所以應該不會修改）。

## W09：進階查詢：分頁、篩選、搜尋 {#paging}

### 本週核心觀念

區分篩選、搜尋、排序與分頁各自的位置；大量資料應考量參數驗證、索引、SQL 注入、穩定排序及 `EXPLAIN`，View 不是效能保證。

### 我的專案實際做法

- `GET /api/assets/team-pool` 支援 `tid` 和 `q`；[app/routers/asset.py](app/routers/asset.py) 對取得的項目在 Python 進行 `q` 比對，指定 `tid` 時檢查成員資格。它不是資料庫端全文搜尋。
- [`assetsView.js`](../webui-lab/js/views/assetsView.js) 在瀏覽器對已取得資產做搜尋及篩選；[`assetSort.js`](../webui-lab/js/components/assetSort.js) 對清單排序。這是目前實作位置，不是伺服器分頁。
- [team_views.py](app/repositories/team_views.py) 用 SQLAlchemy 條件查詢 View。

### 驗證方式與測試結果

1. **API 權限與功能驗證（Swagger `/docs` 與前端畫面）**

   - 以團隊成員帳號呼叫 `GET /api/assets/team-pool?tid={tid}`，確認回傳 `200 OK` 且資產清單、搜尋與排序功能運作正常。
   - 改以非該團隊成員帳號呼叫同一個 `tid`，確認後端正確阻擋並回傳 `403 Forbidden`，不會洩漏跨團隊資產資料。
2. **資料庫查詢計畫檢查（本機測試資料庫）**

   ```sql
   EXPLAIN SELECT tid, aid FROM public.v_team_asset_details WHERE tid = {tid};
   ```

   - 已於本機測試資料庫執行查詢計畫檢查，確認 `public.v_team_asset_details` 可正常解析並查詢預期欄位。

### 遇到的問題與排查紀錄

- **篩選與排序位置**：目前採整批讀取後交由 Python／前端進行篩選與排序，現有資料量下實測正常，但尚未做大量測資壓測，因此先不宣稱已完成查詢效能最佳化。
- **後續優化方向**：未來若資料量成長，規劃定義伺服器端分頁上限與穩定排序，並依查詢計畫比較 offset／cursor 分頁及索引效益；權限阻擋已手動驗證通過，後續再視需要補上空結果與邊界條件的自動化測試。

### 心得

這週我更了解搜尋、篩選和排序可以由後端或前端負責，但處理的位置會影響資料量增加時的效能。目前 FORM 先取得資產清單，再進行篩選與排序，雖然現有資料量下運作正常，但還不能代表大量資料時也適用。我也學到查詢功能不只要確認結果正確，還要先檢查使用者是否有權限；之後希望進一步練習分頁和查詢計畫分析。

## W10：錯誤處理、Logging、Middleware {#logging}

### 本週核心觀念

Exception handler 負責錯誤回應，request middleware 可追蹤請求；背景寫入可減少等待，但不保證 log 不遺失。敏感資料遮罩、存取權限及保留期限需先設計。

### 我的專案實際做法

- [app/routers/asset.py](app/routers/asset.py) 等路由使用 `HTTPException`，局部使用 logger 記錄失敗；[app/services/mesh_analyzer.py](app/services/mesh_analyzer.py) 和 [avatar.py](app/services/avatar.py) 也有局部日誌。
- [app/main.py](app/main.py) 有 session 及 proxy middleware；但它們不是教材要求的 request logging middleware。

### 心得

這週的教材實作我目前還沒有做。雖然專案已有部分錯誤處理和日誌，但還沒有依照本週教材實作統一錯誤回應與請求紀錄。透過閱讀教材，我了解到錯誤處理和日誌能幫助排查問題，同時也要注意不要記錄敏感資料；之後我會再規劃並實作這些功能。

## W11：Docker 化 {#Docker}

### 本週核心觀念

Dockerfile 是建立執行環境的配方，Image 是建好的唯讀映像，Container 則是映像的執行個體；Compose 用設定檔描述服務、網路、環境變數與掛載。Bind mount 將主機目錄掛進容器，Volume 則由 Docker 管理儲存空間；Restart Policy 控制 Docker daemon 重啟或容器退出時的重啟行為，但仍依賴 Docker Desktop／daemon 本身啟動。**映像檔不是資料庫備份**：我的 PostgreSQL 和 RustFS 資料不在 API 映像裡，仍須另行備份與驗證還原。

教材問「為何不直接在 Windows 建立 Windows container？」Windows container 需要相容的 Windows 基礎映像與套件；本專案依賴的 Python／Linux 套件與部署流程以 Linux 為主，選 Linux container 較容易相容。Windows 基礎映像一般也較大、下載與建置可能較慢；使用 Linux container 更接近預計的 Linux 伺服器環境，能減少環境差異。這不是說 Windows container 無法使用，而是本專案選擇 Linux 較合適。

### 我的專案實際做法


| 項目         | 老師 W11 範例                             | 我的 FORM 3D 資產平台                                                                                                    |
| ------------ | ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| 環境         | Ubuntu VM／`C:\code\psql\api`             | Windows 11、Docker Desktop／WSL 2，專案在`C:\Dbs`                                                                        |
| 容器配置     | 僅 FastAPI                                | Compose 管理`api`（`dbs-api-1`）；沿用既有 `form-rustfs` 並接到共用網路。PostgreSQL 仍在 Windows 本機，不由 Compose 管理 |
| 資料庫與遷移 | 原生`psycopg`、`api_sessions`／`api_logs` | SQLAlchemy 搭配 psycopg driver，資料庫版本由 Alembic 管理                                                                |
| 連線設定     | 使用區網 IP                               | 容器透過`host.docker.internal` 連 Windows PostgreSQL；RustFS 的容器內部 endpoint 與瀏覽器對外 endpoint 分開              |

這次對照的新增／修改檔案與設定：

- [Dockerfile](Dockerfile)：以 `python:3.10-slim` 安裝 [requirements.txt](requirements.txt)，複製應用與 Alembic，使用非 root 的 `app` 帳號執行 Uvicorn，並以 `/health` 做健康檢查。
- [compose.yaml](compose.yaml)：只定義 `api`，從 `.env.docker` 以 `format: raw` 載入環境變數；預設把 `127.0.0.1:7777` 對應到容器 `7777`，以唯讀 bind mount 將相鄰的 `../webui-lab` 掛到 `/srv/webui`，且不自動建立不存在的主機目錄。使用既有外部網路 `form-api-network`、`json-file` 日誌輪替（每檔 `10m`、最多 `3` 檔），並已寫入 `restart: unless-stopped`。
- [.dockerignore](.dockerignore)：排除 `.env*`、虛擬環境、Git、測試、備份與 SQL 等，避免把不需要的檔案或環境檔送進建置內容。
- [.env.docker.example](.env.docker.example)：示範 `DATABASE_URL` 使用 `host.docker.internal`、`PUBLIC_DIRECTORY=/srv/webui`、`ROOT_PATH=`，並區分 `S3_ENDPOINT_URL=http://rustfs:9000` 與 `S3_PUBLIC_ENDPOINT_URL=http://localhost:9000`。實際密碼與金鑰只填在本機 `.env.docker`，不提交或貼進筆記。
- [app/main.py](app/main.py) 使用 `ROOT_PATH` 和 `PUBLIC_DIRECTORY` 設定 FastAPI 與靜態檔案目錄，明確指定的目錄不存在時會報錯；[README.md](README.md) 記錄網路、連線與部署步驟。

原本 [run.bat](run.bat) 在主機執行 Uvicorn 並啟用 `--reload`；Docker 映像內的後端程式不會熱重載，修改後端或依賴後需 `docker compose up -d --build api`。前端使用 bind mount，修改檔案通常不需重建映像，但瀏覽器可能需清除快取；修改 `.env.docker` 後需 `docker compose up -d --force-recreate api`，單純 `restart` 不會重新載入環境變數。

### 驗證方式

在 `C:\Dbs` 執行以下 PowerShell 指令進行驗證（最後一行僅查詢重啟政策，避免輸出環境變數或密鑰；若改用其他 `API_PORT`，健康檢查網址需同步調整）：

```powershell
docker compose config --quiet
docker compose ps
docker ps --filter "name=rustfs"
curl.exe http://127.0.0.1:7777/health
docker compose exec -T api python -c "from sqlalchemy import text; from app.core.db import _get_engine; print(_get_engine().connect().scalar(text('SELECT 1')))"
docker compose exec -T api alembic current
docker compose exec -T api alembic heads
docker inspect --format '{{.Name}} restart={{.HostConfig.RestartPolicy.Name}}' dbs-api-1 form-rustfs
```

服務啟動後，可另外執行 `.\.venv\Scripts\python.exe .\scripts\smoke_test.py`，檢查健康端點、未登入保護及隱藏檔案存取；此檢查不會在一般測試收集時自動執行。

**實測紀錄（唯讀核對）**


| 檢查項目           | 結果                                                                                  | 備註                                            |
| :----------------- | :------------------------------------------------------------------------------------ | :---------------------------------------------- |
| Compose 設定與映像 | `config --quiet` 通過，映像 `dbs-api:latest` 存在                                     | 確認現有映像與設定可用（本次未重新 build）      |
| 容器狀態與網路     | `dbs-api-1` 為 `Up (healthy)`，綁定 `127.0.0.1:7777->7777/tcp`；`form-rustfs` 為 `Up` | 皆位於`form-api-network`，容器內可解析 `rustfs` |
| 容器權限與掛載     | 執行身分為`uid=999(app)`；`/srv/webui` 為唯讀 bind mount                              | 符合非 root 執行與前端唯讀原則                  |
| API 與外部連線     | `/health` 回傳 `{"status":"ok"}`；`SELECT 1` 回傳 `1`；RustFS `head_bucket` 成功      | 後端對本機 DB 與內部 RustFS 皆連通              |
| Alembic 遷移版本   | `current` 與 `heads` 皆為 `20261218_align_integrity (head)`                           | 遷移版本已對齊                                  |
| 重啟政策           | `dbs-api-1`、`form-rustfs` 皆為 `unless-stopped`                                      | API 已寫入`compose.yaml`；待實際重開機驗證      |

### 遇到的問題與排查紀錄

* **`7777` 連接埠衝突**

  * **現象**：啟動容器時 `7777` 無法綁定，因原本本機服務仍占用中。
  * **解法**：先以 `$env:API_PORT = "7778"` 暫時啟動驗證；關閉舊服務後執行 `Remove-Item Env:API_PORT` 清除環境變數，再重建容器切回預設 `7777`。
* **重開機後 `localhost:7777` 無法連線**

  * **現象**：`dbs-api-1` 與 `form-rustfs` 皆停在 `Exited (255)`，連線被拒。
  * **原因**：以 `docker inspect` 查出兩者的 `RestartPolicy.Name` 當時皆為 `no`。
  * **解法**：執行 `docker update --restart unless-stopped dbs-api-1 form-rustfs` 補上重啟策略，並於 API 的 [compose.yaml](compose.yaml) 持久化 `restart: unless-stopped`；`form-rustfs` 因非本份 Compose 管理，需另行確認其原始啟動設定。
* **`ROOT_PATH` 與 `PUBLIC_DIRECTORY` 設定**

  * **原因與處理**：本機直接由根路徑存取，`ROOT_PATH=` 需留空，前端目錄設為容器內掛載路徑 `/srv/webui`。由於 `env_file` 採用 `format: raw` 會保留引號，若寫成 `ROOT_PATH=""` 反而會被當成含雙引號的字串，因此**不要加引號**。未來若啟用非空子路徑，前端根相對路徑與反向代理需一併調整。
* **RustFS 預簽章網址解析差異**

  * **原因與處理**：容器內部透過共用網路使用 `rustfs:9000` 呼叫儲存服務，但瀏覽器無法解析 Docker 內部名稱，混用會出現 `ERR_NAME_NOT_RESOLVED`。解法是將「內部操作 endpoint」與「對外公開 endpoint」拆開設定，且不可在簽章完成後再改寫網址（若從遠端裝置瀏覽，也不可使用 `localhost`）。

### 心得

這週我透過將 FORM 的 API 容器化，更了解映像檔、容器和 Compose 之間的關係，也學到容器啟動成功不代表資料庫和物件儲存都能正常連線。排查連接埠、重啟政策與 RustFS 位址時，我發現主機、容器和瀏覽器看到的網路環境並不相同，需要分別確認。之後我還要實際測試重開機後的啟動狀況，也要記得映像檔不能取代資料備份。

---

## W12：部署與整合專題 {#deploy}

### 本週核心觀念

這週的重點不是繼續增加大型功能，而是將前端、API、資料庫與物件儲存整合，確認登入、權限和主要操作能否展示。HTTP 200 只能代表服務有回應，還需要檢查錯誤情境、瀏覽器操作、安全設定與資料備份。

自動化測試可以反覆檢查程式行為；Smoke Test 則是對已啟動的服務做少量基本檢查，兩者不能取代實際使用者流程驗收。正式對外部署還要另外確認 HTTPS、反向代理、CORS、秘密管理及防火牆。

### 我的專案實際做法

我的期末專案是 FORM 3D 資產管理平台，目前主要在本機整合：

```text
瀏覽器 → webui-lab 前端 → FastAPI API
                            ├─ Windows 本機 PostgreSQL
                            └─ 既有 RustFS 容器
```

- [compose.yaml](compose.yaml) 管理 API 容器，前端由相鄰的 [`webui-lab`](../webui-lab/) 唯讀掛載；PostgreSQL 和 RustFS 沿用既有服務。API 預設只綁定 `127.0.0.1:7777`，這是本機 Demo 配置，不代表已完成公開部署。
- [app/routers/auth.py](app/routers/auth.py) 使用 Google OIDC 登入；[app/core/security.py](app/core/security.py) 驗證 JWT，資產及團隊路由再依擁有者、成員與權限決定操作範圍。[asset.py](app/routers/asset.py) 的 `GET /api/assets/team-pool` 可依團隊查詢共享資產，指定 `tid` 時須先確認成員資格。
- [app/main.py](app/main.py) 提供健康檢查並限制靜態檔案，拒絕以 `.` 開頭的路徑元件；Cookie 驗證的變更請求需符合相同 Origin。`.env` 與 `.env.docker` 由 [.gitignore](.gitignore) 排除，本次確認兩個檔案均未被 Git 追蹤；範例設定不應填入真實密碼或金鑰。
- 目前前端與 API 由同一個服務提供，沒有在 API 加入寬鬆的跨來源 CORS 設定。RustFS 的瀏覽器存取另有儲存服務自己的 CORS，不能和 API CORS 混為一談；實際對外設定與存取政策仍需在部署環境確認。
- [scripts/smoke_test.py](scripts/smoke_test.py) 是獨立的本機服務檢查，搭配 [tests](tests/) 中的隔離測試使用；不需要為了 Smoke Test 在正式資料庫建立測資。

### 驗證方式與實測紀錄

在 `C:\Dbs` 執行：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
docker compose ps
docker ps --filter "name=rustfs"
.\.venv\Scripts\python.exe .\scripts\smoke_test.py
```


| 項目            | 實測結果                                                                     | 驗證範圍與限制                                                                                                                          |
| :-------------- | :--------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------- |
| 後端自動化測試  | 32 項`unittest` 通過                                                         | 涵蓋`/health`、未登入 `401`、權限不足 `403`、資源不存在 `404` 及靜態隱藏檔限制；使用隔離資料與 mock，非正式資料庫實測                   |
| 本機 Smoke Test | `/health` 為 `200`、未登入 `GET /api/assets` 為 `401`、`/.git/HEAD` 為 `403` | 針對重建後運行中的本機 API 進行驗證；隱藏路徑預期回傳`4xx`（若回 `5xx` 則視為失敗）。另以 `curl.exe` 手動確認 `/.git/config` 同為 `403` |
| 容器狀態        | API 為`Up (healthy)`，RustFS 為 `Up`；兩者重啟策略皆為 `unless-stopped`      | 已確認設定生效；尚未實際重開機驗證自動拉起                                                                                              |
| 資料庫與儲存    | W11 已核對容器內`SELECT 1`、Alembic 版本及 RustFS bucket 連線                | 已確認後端連線正常；瀏覽器讀取預簽網址與完整 schema 仍待實測                                                                            |

目前 `.venv` 未安裝 `pytest`，因此沿用專案既有的 `unittest`，並另外加上獨立的 `scripts/smoke_test.py`（不依賴測試框架收集，也不需要登入）。雖然 W04、W06 已有先前的實機 CRUD 與登入／權限測試紀錄，但在這次重建容器後尚未重新走完一次完整 Demo 流程。

### 遇到的問題與排查紀錄

- **靜態目錄暴露 Git 中繼資料**：資安審查時發現未登入就能存取 `/.git/HEAD`（回傳 `200`）。補上隱藏路徑元件限制並重建 API 容器後，`/.git/HEAD` 與 `/.git/config` 已改為回傳 `403`。未來若正式部署，仍應將前端發佈至不含 `.git` 與秘密檔案的獨立目錄，不能只靠副檔名過濾或唯讀掛載。
- **Cookie 變更請求的 CSRF 風險**：原本以 Cookie 驗證的表單操作缺少 `Origin` 檢查，若同站存在被控制的不同子網域，可能遭瀏覽器夾帶 Cookie 發起請求。目前針對 Cookie 驗證的變更請求已加上 `Origin` 比對（Bearer 驗證不受影響），並透過隔離測試確認邏輯正常。
- **反向代理與可信來源設定**：目前 API 的 proxy middleware 信任所有來源的 forwarded headers；Cookie 的 `Secure` 旗標也依請求 scheme 判斷。若要透過反向代理對外服務，需限制外部直連後端，並由代理覆寫不可信標頭、保留正確的 `Host` 與 HTTPS scheme。
- **預簽網址與敏感資訊保護**：資產 API 的 JSON 回應不包含獨立的 `object_key` 欄位，但 RustFS 預簽網址本身仍帶有物件路徑與簽章，在有效期間內取得連結者皆可讀取；因此日誌、筆記與對外分享紀錄都不應留存完整預簽網址、token、cookie 或其他憑證。

### 心得

這週把前面做完的前端、API、資料庫和物件儲存放在一起總體檢，才發現「容器能跑、`curl` 打 `/health` 有回應」離真正可安全展示還有一段距離。透過這次資安審查與測試，我更清楚登入驗證、權限控管、靜態目錄與部署環境各自會出什麼問題，也必須分開驗證。AI 確實能加快找出盲點、補齊測試，但測試有沒有貼合實際架構、會不會動到真實資料，以及哪些操作還是得靠自己在瀏覽器裡親手點一遍確認，這些判斷終究還是要自己把關。
