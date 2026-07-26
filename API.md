# REST API 使用摘要

Base URL：`/api/v1`

所有 JSON 回應格式：

```json
{
  "ok": true,
  "data": {}
}
```

錯誤格式：

```json
{
  "ok": false,
  "error": {
    "code": "validation_error",
    "message": "錯誤說明"
  }
}
```

## 上傳文件

`POST /documents`，Content-Type 為 `multipart/form-data`。

欄位：

- `file`：必要
- `title`：可選
- `case_code`：可選
- `category_id`：可選
- `tags`：可選，逗號分隔
- `description`：可選
- `created_by`：可選

## 查詢文件

`GET /documents`

Query：

- `page`
- `page_size`，最大 100
- `q`
- `category_id`
- `status`：`pending_review` 或 `classified`
- `sort`：`newest`、`oldest`、`name_asc`、`name_desc`、`size_desc`

## 編輯 Metadata

`PATCH /documents/{id}`

```json
{
  "title": "新標題",
  "case_code": "KZY001",
  "category_id": 2,
  "tags": "起訴狀,民事",
  "description": "補充說明"
}
```

## 操作人

可在請求 Header 傳送：

```text
X-Actor: 陳律師
```

稽核紀錄會保存此名稱。
