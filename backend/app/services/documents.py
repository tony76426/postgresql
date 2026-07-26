from __future__ import annotations

from sqlalchemy import func

from .storage import LocalStorage
from ..extensions import db
from ..models import AuditLog, Tag


def normalize_tags(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else raw.split(",")
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        name = str(item).strip()[:80]
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            result.append(name)
    return result[:20]


def assign_tags(document, names: list[str]) -> None:
    document.tags.clear()
    for name in names:
        tag = Tag.query.filter(func.lower(Tag.name) == name.lower()).first()
        if tag is None:
            tag = Tag(name=name)
            db.session.add(tag)
        document.tags.append(tag)


def add_audit(document, action: str, actor: str, detail: dict | None = None) -> None:
    db.session.add(
        AuditLog(
            document=document,
            action=action,
            actor=actor or "練習使用者",
            detail=detail or {},
        )
    )


__all__ = ["LocalStorage", "normalize_tags", "assign_tags", "add_audit"]
