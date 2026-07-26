# 律師事務所文件庫（前端＋Flask API＋PostgreSQL）

這是一套可直接練習與部署的文件庫專案。前端採原始 `index.html` 的深藍律所工作臺視覺語言，後端提供 Flask REST API，文件 Metadata、分類、標籤與稽核紀錄存入 PostgreSQL；實體檔案預設存放於後端 `uploads` 目錄。

## 專案結構

```text
frontend/              純 HTML/CSS/JavaScript 前端
backend/               Flask REST API
backend/app/models.py  PostgreSQL 資料模型
backend/uploads/       開發環境實體檔案
.env.example           資料庫及後端環境變數範例
docker-compose.yml     PostgreSQL＋前後端一鍵啟動
```

## 最快啟動方式（Docker）

1. 安裝 Docker Desktop。
2. 在本專案根目錄執行：

```bash
docker compose up --build
```

3. 開啟：
   - 前端：http://localhost:8080
   - API：http://localhost:5000/api/v1/health

前端 `frontend/config.js` 在 Docker 本機環境已預設連至 `http://localhost:5000/api/v1`。

## 不使用 Docker 的啟動方式

### 1. 建立 PostgreSQL

取得雲端平台提供的連線網址，例如：

```text
postgresql://USER:PASSWORD@HOST:5432/DATABASE
```

### 2. 啟動後端

```bash
cd backend
python -m venv .venv
# Windows：.venv\Scripts\activate
# macOS/Linux：source .venv/bin/activate
pip install -r requirements.txt
copy ..\.env.example .env   # Windows
# cp ../.env.example .env   # macOS/Linux
python seed.py
python run.py
```

請在 `.env` 內置換：

```text
DATABASE_URL=你的 PostgreSQL 連線網址
```

### 3. 啟動前端

```bash
cd frontend
python -m http.server 8080
```

開啟 http://localhost:8080 。

## 部署時只需要置換的兩個位置

### PostgreSQL 連線

後端環境變數：

```text
DATABASE_URL=postgresql://...
```

### 前端 API 網址

`frontend/config.js`：

```javascript
API_BASE_URL: "https://你的後端網址/api/v1"
```

不要把資料庫密碼寫進前端或提交到 GitHub。

## 已完成 API

- `GET /api/v1/health`：健康檢查
- `GET /api/v1/stats`：文件統計
- `GET /api/v1/categories`：分類清單
- `GET /api/v1/documents`：搜尋、篩選、分頁
- `POST /api/v1/documents`：上傳文件與建立 Metadata
- `GET /api/v1/documents/{id}`：文件詳細資料
- `PATCH /api/v1/documents/{id}`：編輯文件 Metadata
- `DELETE /api/v1/documents/{id}`：軟刪除
- `GET /api/v1/documents/{id}/download`：下載文件
- `POST /api/v1/documents/{id}/confirm-classification`：確認分類
- `GET /api/v1/documents/{id}/audit-logs`：稽核紀錄

## 安全與後續串接

- 資料庫密碼只放後端環境變數。
- 檔案名稱會重新產生 UUID，避免路徑穿越及同名覆寫。
- 原始檔案不因 Metadata 編輯而覆寫。
- 重要操作會留下稽核紀錄。
- 未來可把 `backend/app/services/storage.py` 替換為 Google Drive、S3 或其他物件儲存服務，API 與前端不必重寫。
