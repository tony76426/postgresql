from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".txt", ".csv", ".jpg", ".jpeg", ".png", ".webp", ".zip",
}


class StorageError(ValueError):
    pass


class LocalStorage:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def save(self, file: FileStorage) -> dict:
        original_name = file.filename or ""
        safe_original = secure_filename(original_name)
        if not safe_original:
            raise StorageError("檔案名稱無效。")

        extension = Path(safe_original).suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            raise StorageError(f"不支援的檔案格式：{extension or '未知'}。")

        stored_name = f"{uuid.uuid4().hex}{extension}"
        destination = (self.base_path / stored_name).resolve()
        if self.base_path not in destination.parents:
            raise StorageError("檔案路徑無效。")

        digest = hashlib.sha256()
        size = 0
        with destination.open("wb") as output:
            while True:
                chunk = file.stream.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                digest.update(chunk)
                size += len(chunk)

        if size == 0:
            destination.unlink(missing_ok=True)
            raise StorageError("不可上傳空白檔案。")

        return {
            "original_name": original_name,
            "stored_name": stored_name,
            "storage_path": str(destination),
            "extension": extension.lstrip("."),
            "size_bytes": size,
            "checksum_sha256": digest.hexdigest(),
        }

    def resolve(self, storage_path: str) -> Path:
        path = Path(storage_path).resolve()
        if self.base_path != path.parent and self.base_path not in path.parents:
            raise StorageError("檔案路徑不合法。")
        return path
