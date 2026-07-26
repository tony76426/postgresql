from __future__ import annotations

import hashlib
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import AuditLog, Category, Document, Tag
from app.services.documents import add_audit, assign_tags

app = create_app()

SAMPLES = [
    ("民事起訴狀（範例）", "民事起訴狀_範例.txt", "KZY001", "02", ["起訴狀", "民事"], True),
    ("委任契約書（範例）", "委任契約書_範例.txt", "WANG015", "04", ["契約", "委任"], True),
    ("鑑定報告（待確認）", "鑑定報告_範例.txt", "HSU009", None, ["鑑定"], False),
    ("當事人提供資料", "當事人資料_範例.txt", "LIN023", "01", ["當事人", "基本資料"], True),
]


def main() -> None:
    with app.app_context():
        db.create_all()
        if Document.query.filter(Document.deleted_at.is_(None)).count() > 0:
            print("已有文件資料，略過範例種子資料。")
            return

        upload_dir = Path(app.config["FILE_STORAGE_PATH"])
        upload_dir.mkdir(parents=True, exist_ok=True)
        categories = {item.code: item for item in Category.query.all()}

        for index, (title, filename, case_code, category_code, tags, confirmed) in enumerate(SAMPLES, start=1):
            content = (
                f"這是文件庫練習用範例文件。\n"
                f"標題：{title}\n案件代碼：{case_code}\n"
                "正式使用時請刪除範例資料並上傳真實文件。\n"
            ).encode("utf-8")
            stored_name = f"sample_{index}.txt"
            path = upload_dir / stored_name
            path.write_bytes(content)
            category = categories.get(category_code) if category_code else None
            document = Document(
                title=title,
                original_name=filename,
                stored_name=stored_name,
                description="系統初始化的練習文件。",
                mime_type="text/plain; charset=utf-8",
                extension="txt",
                size_bytes=len(content),
                checksum_sha256=hashlib.sha256(content).hexdigest(),
                storage_provider="local",
                storage_path=str(path.resolve()),
                case_code=case_code,
                status="classified" if confirmed else "pending_review",
                category=category,
                classification_confirmed=confirmed,
                ai_suggested_category=categories.get("03") if not confirmed else None,
                ai_confidence=0.93 if not confirmed else None,
                created_by="系統範例",
            )
            assign_tags(document, tags)
            db.session.add(document)
            add_audit(document, "sample_document_created", "系統範例", {"seed": True})

        db.session.commit()
        print("已建立 4 筆文件庫範例資料。")


if __name__ == "__main__":
    main()
