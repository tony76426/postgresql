from __future__ import annotations

from datetime import datetime, time, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from sqlalchemy import asc, desc, func, or_, text
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import NotFound

from ..extensions import db
from ..models import AuditLog, Category, Document, utcnow
from ..services.documents import LocalStorage, add_audit, assign_tags, normalize_tags
from ..services.storage import StorageError

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def ok(data=None, **meta):
    payload = {"ok": True, "data": data}
    if meta:
        payload["meta"] = meta
    return jsonify(payload)


def error(message: str, status: int = 400, code: str = "bad_request", details=None):
    payload = {"ok": False, "error": {"code": code, "message": message}}
    if details is not None:
        payload["error"]["details"] = details
    return jsonify(payload), status


def get_document_or_404(document_id: str) -> Document:
    document = Document.query.filter_by(id=document_id, deleted_at=None).first()
    if document is None:
        raise NotFound("找不到指定文件。")
    return document


def get_actor() -> str:
    return (request.headers.get("X-Actor") or request.form.get("created_by") or "練習使用者").strip()[:120]


@api_bp.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        database = "connected"
    except Exception:
        current_app.logger.exception("Database health check failed")
        database = "unavailable"
    status = 200 if database == "connected" else 503
    return jsonify(
        {
            "ok": database == "connected",
            "data": {
                "service": "law-firm-document-library-api",
                "database": database,
                "time": utcnow().isoformat(),
            },
        }
    ), status


@api_bp.get("/categories")
def list_categories():
    categories = Category.query.filter_by(is_active=True).order_by(Category.code.asc()).all()
    return ok([item.to_dict() for item in categories])


@api_bp.get("/stats")
def stats():
    base = Document.query.filter(Document.deleted_at.is_(None))
    total = base.count()
    pending = base.filter(Document.status == "pending_review").count()
    confirmed = base.filter(Document.classification_confirmed.is_(True)).count()
    today_start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    added_today = base.filter(Document.created_at >= today_start).count()

    category_rows = (
        db.session.query(Category.name, func.count(Document.id))
        .outerjoin(Document, (Document.category_id == Category.id) & (Document.deleted_at.is_(None)))
        .filter(Category.is_active.is_(True))
        .group_by(Category.id, Category.name, Category.code)
        .order_by(Category.code.asc())
        .all()
    )
    return ok(
        {
            "total": total,
            "pending_review": pending,
            "confirmed": confirmed,
            "added_today": added_today,
            "classified_percent": round((confirmed / total * 100), 1) if total else 0,
            "categories": [{"name": name, "count": count} for name, count in category_rows],
        }
    )


@api_bp.get("/documents")
def list_documents():
    page = max(request.args.get("page", 1, type=int), 1)
    page_size = min(max(request.args.get("page_size", 12, type=int), 1), 100)
    query_text = (request.args.get("q") or "").strip()
    category_id = request.args.get("category_id", type=int)
    status = (request.args.get("status") or "").strip()
    sort = request.args.get("sort", "newest")

    query = Document.query.filter(Document.deleted_at.is_(None))
    if query_text:
        pattern = f"%{query_text}%"
        query = query.filter(
            or_(
                Document.title.ilike(pattern),
                Document.original_name.ilike(pattern),
                Document.case_code.ilike(pattern),
                Document.description.ilike(pattern),
            )
        )
    if category_id:
        query = query.filter(Document.category_id == category_id)
    if status:
        query = query.filter(Document.status == status)

    sort_map = {
        "newest": desc(Document.created_at),
        "oldest": asc(Document.created_at),
        "name_asc": asc(Document.title),
        "name_desc": desc(Document.title),
        "size_desc": desc(Document.size_bytes),
    }
    query = query.order_by(sort_map.get(sort, desc(Document.created_at)), Document.id.asc())
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)

    return ok(
        [item.to_dict() for item in pagination.items],
        page=pagination.page,
        page_size=pagination.per_page,
        total=pagination.total,
        pages=pagination.pages,
        has_next=pagination.has_next,
        has_prev=pagination.has_prev,
    )


@api_bp.post("/documents")
def create_document():
    upload = request.files.get("file")
    if upload is None:
        return error("請選擇要上傳的檔案。", 422, "validation_error")

    storage = LocalStorage(current_app.config["FILE_STORAGE_PATH"])
    saved = None
    try:
        saved = storage.save(upload)
        duplicate = Document.query.filter_by(
            checksum_sha256=saved["checksum_sha256"], deleted_at=None
        ).first()
        if duplicate:
            Path(saved["storage_path"]).unlink(missing_ok=True)
            return error(
                "相同內容的文件已存在。",
                409,
                "duplicate_document",
                {"document_id": duplicate.id, "title": duplicate.title},
            )

        category_id = request.form.get("category_id", type=int)
        category = Category.query.filter_by(id=category_id, is_active=True).first() if category_id else None
        title = (request.form.get("title") or Path(saved["original_name"]).stem).strip()[:255]
        if not title:
            raise StorageError("文件標題不可空白。")

        document = Document(
            title=title,
            original_name=saved["original_name"],
            stored_name=saved["stored_name"],
            description=(request.form.get("description") or "").strip(),
            mime_type=upload.mimetype or "application/octet-stream",
            extension=saved["extension"],
            size_bytes=saved["size_bytes"],
            checksum_sha256=saved["checksum_sha256"],
            storage_provider="local",
            storage_path=saved["storage_path"],
            case_code=(request.form.get("case_code") or "").strip()[:80],
            status="classified" if category else "pending_review",
            category=category,
            classification_confirmed=bool(category),
            created_by=get_actor(),
        )
        assign_tags(document, normalize_tags(request.form.get("tags")))
        db.session.add(document)
        add_audit(
            document,
            "document_uploaded",
            document.created_by,
            {
                "original_name": document.original_name,
                "size_bytes": document.size_bytes,
                "category_id": category.id if category else None,
            },
        )
        db.session.commit()
        return ok(document.to_dict(include_description=True)), 201
    except StorageError as exc:
        if saved:
            Path(saved["storage_path"]).unlink(missing_ok=True)
        db.session.rollback()
        return error(str(exc), 422, "validation_error")
    except IntegrityError:
        if saved:
            Path(saved["storage_path"]).unlink(missing_ok=True)
        db.session.rollback()
        return error("資料建立失敗，可能有重複值。", 409, "integrity_error")
    except Exception:
        if saved:
            Path(saved["storage_path"]).unlink(missing_ok=True)
        db.session.rollback()
        current_app.logger.exception("Create document failed")
        return error("文件建立失敗。", 500, "internal_error")


@api_bp.get("/documents/<document_id>")
def get_document(document_id: str):
    return ok(get_document_or_404(document_id).to_dict(include_description=True))


@api_bp.patch("/documents/<document_id>")
def update_document(document_id: str):
    document = get_document_or_404(document_id)
    payload = request.get_json(silent=True) or {}
    changes = {}

    if "title" in payload:
        title = str(payload["title"]).strip()[:255]
        if not title:
            return error("文件標題不可空白。", 422, "validation_error")
        changes["title"] = {"from": document.title, "to": title}
        document.title = title
    if "description" in payload:
        document.description = str(payload["description"] or "").strip()
        changes["description"] = "updated"
    if "case_code" in payload:
        case_code = str(payload["case_code"] or "").strip()[:80]
        changes["case_code"] = {"from": document.case_code, "to": case_code}
        document.case_code = case_code
    if "category_id" in payload:
        category_id = payload.get("category_id")
        category = Category.query.filter_by(id=category_id, is_active=True).first() if category_id else None
        if category_id and category is None:
            return error("指定分類不存在。", 422, "validation_error")
        changes["category_id"] = {"from": document.category_id, "to": category.id if category else None}
        document.category = category
        document.classification_confirmed = bool(category)
        document.status = "classified" if category else "pending_review"
    if "tags" in payload:
        assign_tags(document, normalize_tags(payload.get("tags")))
        changes["tags"] = [tag.name for tag in document.tags]

    actor = (request.headers.get("X-Actor") or "練習使用者").strip()[:120]
    add_audit(document, "document_metadata_updated", actor, changes)
    db.session.commit()
    return ok(document.to_dict(include_description=True))


@api_bp.delete("/documents/<document_id>")
def delete_document(document_id: str):
    document = get_document_or_404(document_id)
    document.deleted_at = utcnow()
    document.status = "deleted"
    actor = (request.headers.get("X-Actor") or "練習使用者").strip()[:120]
    add_audit(document, "document_soft_deleted", actor, {"original_name": document.original_name})
    db.session.commit()
    return ok({"id": document.id, "deleted": True})


@api_bp.get("/documents/<document_id>/download")
def download_document(document_id: str):
    document = get_document_or_404(document_id)
    if document.storage_provider == "local":
        storage = LocalStorage(current_app.config["FILE_STORAGE_PATH"])
        try:
            path = storage.resolve(document.storage_path)
        except StorageError as exc:
            return error(str(exc), 400, "invalid_storage_path")
        if not path.exists():
            return error("實體檔案不存在。", 404, "file_missing")
        return send_file(path, as_attachment=True, download_name=document.original_name, mimetype=document.mime_type)
    if document.external_url:
        return ok({"external_url": document.external_url})
    return error("此儲存提供者尚未實作下載。", 501, "storage_not_implemented")


@api_bp.post("/documents/<document_id>/confirm-classification")
def confirm_classification(document_id: str):
    document = get_document_or_404(document_id)
    payload = request.get_json(silent=True) or {}
    category_id = payload.get("category_id")
    category = Category.query.filter_by(id=category_id, is_active=True).first()
    if category is None:
        return error("請選擇有效分類。", 422, "validation_error")

    previous_category_id = document.category_id
    document.category = category
    document.status = "classified"
    document.classification_confirmed = True
    if "tags" in payload:
        assign_tags(document, normalize_tags(payload.get("tags")))
    actor = (request.headers.get("X-Actor") or "練習使用者").strip()[:120]
    add_audit(
        document,
        "classification_confirmed",
        actor,
        {
            "from_category_id": previous_category_id,
            "to_category_id": category.id,
            "tags": [tag.name for tag in document.tags],
        },
    )
    db.session.commit()
    return ok(document.to_dict(include_description=True))


@api_bp.get("/documents/<document_id>/audit-logs")
def audit_logs(document_id: str):
    document = get_document_or_404(document_id)
    logs = (
        AuditLog.query.filter_by(document_id=document.id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(100)
        .all()
    )
    return ok([item.to_dict() for item in logs])
