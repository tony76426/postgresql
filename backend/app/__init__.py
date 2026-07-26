from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from .config import Config
from .extensions import cors, db
from .routes import api_bp


def create_app(config_object=Config) -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config.from_object(config_object)

    Path(app.config["FILE_STORAGE_PATH"]).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=False,
    )
    app.register_blueprint(api_bp)

    @app.get("/")
    def index():
        return jsonify(
            {
                "ok": True,
                "service": "律師事務所文件庫 API",
                "health": "/api/v1/health",
            }
        )

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        max_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify(
            {
                "ok": False,
                "error": {
                    "code": "file_too_large",
                    "message": f"檔案超過 {max_mb} MB 上限。",
                },
            }
        ), 413

    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException):
        return jsonify(
            {
                "ok": False,
                "error": {
                    "code": exc.name.lower().replace(" ", "_"),
                    "message": exc.description,
                },
            }
        ), exc.code

    @app.errorhandler(Exception)
    def unhandled_error(exc: Exception):
        app.logger.exception("Unhandled error", exc_info=exc)
        return jsonify(
            {
                "ok": False,
                "error": {
                    "code": "internal_error",
                    "message": "伺服器發生未預期錯誤。",
                },
            }
        ), 500

    with app.app_context():
        if app.config.get("AUTO_CREATE_TABLES", False):
            db.create_all()
            _seed_categories()

    return app


def _seed_categories() -> None:
    from .models import Category

    if Category.query.count() > 0:
        return
    categories = [
        ("01", "當事人資料", "身分、聯絡方式及委任相關資料"),
        ("02", "法院文件", "法院、檢察署或行政機關文件"),
        ("03", "卷證與證據", "書證、照片、錄音、鑑定及其他證據"),
        ("04", "契約與協議", "契約、和解書、協議書及附件"),
        ("05", "律師書狀", "起訴、答辯、聲請及其他書狀版本"),
        ("06", "費用與帳務", "報價、收據、匯款及費用資料"),
        ("99", "其他", "尚待人工判斷的文件"),
    ]
    db.session.add_all(
        [Category(code=code, name=name, description=description) for code, name, description in categories]
    )
    db.session.commit()
