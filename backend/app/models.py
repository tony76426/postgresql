from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


document_tags = db.Table(
    "document_tags",
    db.Column("document_id", db.String(36), db.ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "is_active": self.is_active,
        }


class Tag(db.Model):
    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class Document(db.Model):
    __tablename__ = "documents"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    title = db.Column(db.String(255), nullable=False, index=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=False, default="")
    mime_type = db.Column(db.String(160), nullable=False, default="application/octet-stream")
    extension = db.Column(db.String(20), nullable=False, default="")
    size_bytes = db.Column(db.BigInteger, nullable=False, default=0)
    checksum_sha256 = db.Column(db.String(64), nullable=False, index=True)

    storage_provider = db.Column(db.String(30), nullable=False, default="local")
    storage_path = db.Column(db.String(800), nullable=False)
    external_url = db.Column(db.String(1200), nullable=True)

    case_code = db.Column(db.String(80), nullable=False, default="", index=True)
    status = db.Column(db.String(30), nullable=False, default="pending_review", index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True, index=True)
    ai_suggested_category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True)
    ai_confidence = db.Column(db.Float, nullable=True)
    classification_confirmed = db.Column(db.Boolean, nullable=False, default=False)

    created_by = db.Column(db.String(120), nullable=False, default="練習使用者")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)

    category = db.relationship("Category", foreign_keys=[category_id], lazy="joined")
    ai_suggested_category = db.relationship("Category", foreign_keys=[ai_suggested_category_id], lazy="joined")
    tags = db.relationship("Tag", secondary=document_tags, lazy="selectin")
    audit_logs = db.relationship("AuditLog", back_populates="document", cascade="all, delete-orphan", lazy="select")

    def to_dict(self, include_description: bool = False) -> dict:
        payload = {
            "id": self.id,
            "title": self.title,
            "original_name": self.original_name,
            "mime_type": self.mime_type,
            "extension": self.extension,
            "size_bytes": self.size_bytes,
            "storage_provider": self.storage_provider,
            "external_url": self.external_url,
            "case_code": self.case_code,
            "status": self.status,
            "category": self.category.to_dict() if self.category else None,
            "ai_suggested_category": self.ai_suggested_category.to_dict() if self.ai_suggested_category else None,
            "ai_confidence": self.ai_confidence,
            "classification_confirmed": self.classification_confirmed,
            "tags": [tag.name for tag in sorted(self.tags, key=lambda item: item.name)],
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "download_url": f"/api/v1/documents/{self.id}/download",
        }
        if include_description:
            payload["description"] = self.description
            payload["checksum_sha256"] = self.checksum_sha256
        return payload


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    document_id = db.Column(db.String(36), db.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    actor = db.Column(db.String(120), nullable=False, default="練習使用者")
    detail = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    document = db.relationship("Document", back_populates="audit_logs")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "actor": self.actor,
            "detail": self.detail,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
